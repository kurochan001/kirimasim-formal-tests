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
