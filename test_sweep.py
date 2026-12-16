# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Exhaustive generator coverage and boundary tests without external tools."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audit_sweep import audit, fault_effect, mutation_result
import machines
import oracle
import run
import sweep


class GeneratedMachines(unittest.TestCase):
    def test_table_permutation(self):
        seen = {sweep.designs(i)[0].table for i in range(sweep.COUNT)}
        self.assertEqual(len(seen), 65536)
        self.assertEqual((min(seen), max(seen)), (0, 65535))
        self.assertEqual({sweep.designs(i)[1].flip for i in range(16)}, set(range(16)))

    def test_longest_shortest_path_and_unreachable_mutant(self):
        # Both inputs advance 0 -> 1 -> 2 -> 3 -> 0. Corrupt the last state's low bit.
        chain = machines.Machine(0x0FA5, 12)
        expected = {"cp_q0": 1, "cp_q1": 2, "cp_q2": 3, "cp_q3": 4}
        self.assertEqual(sweep.shortest_paths(chain), ("FAILED", dict(expected, ap_next=5)))
        for top in machines.TOPS:
            self.assertEqual(oracle.reference(top, chain, 5), ("BOUNDED_SAFE", expected))
            self.assertEqual(oracle.reference(top, chain, 6), sweep.shortest_paths(chain))
            self.assertEqual(oracle.reference(top, machines.Machine(0, 15), 6),
                             ("INCONCLUSIVE", {"cp_q0": 1}))

    def test_graph_and_time_expansion(self):
        for i in (0, 1, 9, 1234, 32768, 65535):
            a, b = sweep.designs(i)
            self.assertEqual(oracle.control_flags(b), a)
            for top in machines.TOPS:
                for spec in (a, b):
                    self.assertEqual(oracle.reference(top, spec, 6), sweep.shortest_paths(spec))
                control = run.source_for(top, a).split("  as_initial_reset:")
                mutant = run.source_for(top, b).split("  as_initial_reset:")
                self.assertNotEqual(control[0], mutant[0])
                self.assertEqual(control[1], mutant[1])

    def test_every_destination_bit(self):
        for index in (0, 1, 1234, 65535):
            normal, *faults = sweep.designs(index, all_flips=True)
            self.assertEqual([m.flip for m in faults], list(range(16)))
            control = sweep.shortest_paths(normal)[1]
            for machine in faults:
                self.assertEqual(machine.table, normal.table)
                expected = mutation_result(normal.table, machine.flip, control)
                self.assertEqual(sweep.shortest_paths(machine), expected)
                for top in machines.TOPS:
                    self.assertEqual(oracle.reference(top, machine, 6), expected)

    def test_wrong_transition_with_identical_cover_samples(self):
        normal, fault = sweep.designs(4)
        self.assertEqual((normal.table, fault.flip), (0x78DC, 4))
        for spec, final in ((normal, 1), (fault, 0)):
            q = 0
            for sel in (1, 1, 0):
                q = spec.next_state(q, sel)
            self.assertEqual(q, final)
        clean = {"cp_q0": 1, "cp_q3": 2, "cp_q1": 3}
        failed = dict(clean, ap_next=4)
        self.assertEqual(sweep.shortest_paths(normal), ("INCONCLUSIVE", clean))
        self.assertEqual(sweep.shortest_paths(fault), ("FAILED", failed))
        self.assertEqual(fault_effect(clean, failed), "unchanged_covers")
        with self.assertRaisesRegex(ValueError, "unreachable fault"):
            fault_effect(clean, {"cp_q0": 1})

    def test_output_and_failure_retention(self):
        def checker(options, parent, top, spec, row):
            row["passed"] = True
            row["witnesses"] = len(row["hits"])
            row["replay"] = int(row["expected"] == "FAILED")
            if spec.table and spec.flip is not None and row["backend"] == "native":
                raise ValueError("incorrect simulated result")

        with tempfile.TemporaryDirectory() as temp, patch("run.execute", side_effect=checker), \
                patch("sweep.digest", return_value="test"), contextlib.redirect_stdout(io.StringIO()):
            root = Path(temp) / "sweep"
            args = ["sweep.py", "--out", str(root), "--stop", "3", "--informal", sys.executable,
                    "--sim", sys.executable, "--native", sys.executable]
            with patch("sys.argv", args):
                self.assertEqual(sweep.main(), 1)
            summary = json.loads((root / "summary.json").read_text())
            self.assertEqual(summary["next_index"], 2)
            self.assertEqual(summary["status"], "failed")
            self.assertEqual(summary["counts"]["tests"], 12)
            self.assertEqual(summary["counts"]["failures"], 1)
            self.assertTrue((root / "failure-1/split_fsm-flip/design.sv").is_file())
            self.assertFalse((root / "failure-0").exists())
            self.assertEqual(len((root / "results.jsonl").read_text().splitlines()), 2)

    def test_time_budget_preserves_progress(self):
        def checker(options, parent, top, spec, row):
            row["passed"] = True

        with tempfile.TemporaryDirectory() as temp, patch("run.execute", side_effect=checker), \
                patch("sweep.digest", return_value="test"), \
                patch("time.monotonic", side_effect=[0, 0, 0, 2, 2, 2]):
            root = Path(temp) / "sweep"
            args = ["sweep.py", "--out", str(root), "--start", "4", "--stop", "8",
                    "--seconds", "1", "--informal", sys.executable, "--sim", sys.executable,
                    "--native", sys.executable]
            with patch("sys.argv", args):
                self.assertEqual(sweep.main(), 2)
            summary = json.loads((root / "summary.json").read_text())
            self.assertEqual((summary["status"], summary["next_index"]), ("partial", 5))
            self.assertEqual(summary["counts"]["tests"], 6)


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = self.make("a", 0, 2)
        self.b = self.make("b", 2, 4)

    def make(self, name, start, stop, *, all_flips=False):
        def mock_run(options, parent, top, flags, row):
            row.update(passed=True, witnesses=len(row["hits"]), replay=int("ap_next" in row["hits"]))

        path = self.root / name
        args = ["sweep.py", "--out", str(path), "--start", str(start), "--stop", str(stop),
                "--informal", sys.executable, "--sim", sys.executable, "--native", sys.executable]
        if all_flips:
            args.append("--all-flips")
        with patch("sys.argv", args), patch("run.execute", side_effect=mock_run), \
                patch("sweep.digest", return_value="a" * 64), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sweep.main(), 0)
        return path

    def test_all_flips_require_one_control_and_each_position_once(self):
        group = self.make("group", 0, 2, all_flips=True)
        result = audit([group], 0, 2, all_flips=True)
        self.assertEqual(result["counts"], dict(tests=102, failures=0, witnesses=321,
                         replay_pairs=60, INCONCLUSIVE=39, FAILED=60, BOUNDED_SAFE=3))
        self.assertEqual(result["fault_effects"], dict(unreachable_source=12, changed_states=6,
                         changed_samples_only=4, unchanged_covers=10))
        with self.assertRaisesRegex(ValueError, "fault selection"):
            audit([group], 0, 2)
        with self.assertRaisesRegex(ValueError, "fault selection"):
            audit([group, self.b], 0, 4, all_flips=True)
        path = group / "results.jsonl"
        first, second = path.read_text().splitlines()
        record = json.loads(first)
        changes = record["mutations"]
        for bad in [changes[1:], changes + changes[:1], changes[:1] + changes[:-1], changes[::-1]]:
            path.write_text(json.dumps(record | {"mutations": bad}) + "\n" + second + "\n")
            with self.assertRaisesRegex(ValueError, "inconsistent table"):
                audit([group], 0, 2, all_flips=True)

    def test_ranges(self):
        result = audit([self.b, self.a], 0, 4)
        self.assertEqual((result["tables"], result["counts"]["tests"]), (4, 24))
        for paths in ([], [self.a], [self.b], [self.a, self.a], [self.a, self.b, self.b]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                audit(paths, 0, 4)
        self.assertEqual(audit([self.b], 2, 4)["tables"], 2)

    def test_prior_source_inventories_cannot_be_mixed(self):
        path = self.a / "summary.json"
        summary = json.loads(path.read_text())
        for module in ("burst_model.py", "lite_model.py", "fifo_model.py"):
            del summary["sources"][module]
            path.write_text(json.dumps(summary))
            self.assertEqual(audit([self.a], 0, 2)["tables"], 2)
            with self.assertRaisesRegex(ValueError, "mismatched"):
                audit([self.a, self.b], 0, 4)

    def test_corrupt_or_duplicate_table(self):
        log = self.a / "results.jsonl"
        first, second = log.read_text().splitlines()
        for bad in (first, second, first + "\n" + first, first + "\n" + second + "\n" + second,
                    first.replace('"failures": 0', '"failures": false') + "\n" + second,
                    first.replace('"table": "0000"', '"table": "0001"') + "\n" + second):
            log.write_text(bad)
            with self.assertRaises(ValueError):
                audit([self.a, self.b], 0, 4)

    def test_resume_and_build_identity(self):
        path = self.a / "summary.json"
        summary = json.loads(path.read_text())
        for key, value in (("status", "running"), ("status", "failed"), ("sources", {}),
                           ("counts", dict(summary["counts"], tests=11)),
                           ("sha256", dict(summary["sha256"], native="b"*64))):
            path.write_text(json.dumps(dict(summary, **{key: value})))
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit([self.a, self.b], 0, 4)
        path.write_text(json.dumps(dict(summary, status="partial", stop=4)))
        self.assertEqual(audit([self.a, self.b], 0, 4)["counts"]["tests"], 24)
        with self.assertRaises(ValueError):
            audit([self.a], 0, 4)
