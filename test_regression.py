# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Hand-derived milestones, saved P1 rows, and the complete planned inventory."""
import collections
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import oracle
import run


class Regression(unittest.TestCase):
    def test_skipping_repeated_states_matches_full_time_expansion(self):
        for case, bounds in [("lite2_unstable", range(2, 13)), ("queue3_order", range(2, 13)),
                             ("burst_loss", range(2, 13)), ("timer_skip", (254, 255, 256))]:
            top, flags = next(cases[case] for cases, _ in run.MATRICES.values() if case in cases)
            self.assertIn(top, oracle.STATIONARY_AFTER_RESET)
            fast = run.reference_depths(top, flags, bounds)
            with patch.object(oracle, "STATIONARY_AFTER_RESET", set()):
                self.assertEqual(fast, run.reference_depths(top, flags, bounds))

    def test_shared_prefixes_match_individual_searches(self):
        for name in run.MATRICES:
            plan = run.matrix(name)
            grouped = run.expectations(plan[::-1])
            self.assertEqual(len(grouped), len(plan))
            for case, depth, top, flags in plan:
                with self.subTest(case=case, depth=depth):
                    self.assertEqual(grouped[case, depth], run.reference(top, flags, depth))

    def test_earlier_snapshots_do_not_change_on_later_failure_or_conflict(self):
        top, flags = run.PREFIX_CASES["prefix_stop3"]
        depths = run.reference_depths(top, flags, (5, 2, 3, 4))
        self.assertEqual(depths[2], ("INCONCLUSIVE", dict(cp_initial=0, cp_start=1)))
        self.assertEqual(depths[3][0], "FAILED")
        self.assertEqual(depths[4][0], "INCONSISTENT")
        self.assertEqual(depths[4][1]["ap_data"], 2)
        del depths[4][1]["ap_data"]
        self.assertEqual(depths[3][1]["ap_data"], 2)
        self.assertEqual(depths[5][1]["ap_data"], 2)

    def test_initial_baseline(self):
        saved = json.loads((run.ROOT / "docs/baseline.json").read_text())
        plan = run.matrix()
        run.check_inventory(plan, saved["results"])
        self.assertEqual(len(saved["results"]), 42)
        for row in saved["results"]:
            with self.subTest(case=row["case"], depth=row["depth"], backend=row["backend"]):
                self.assertEqual(run.reference(*run.CASES[row["case"]], row["depth"]),
                                 (row["expected"], row["hits"]))
                self.assertEqual(len(row["hits"]), row["witnesses"])

    def test_extended_inventory(self):
        plan = run.matrix("extended")
        self.assertLessEqual(set(run.matrix()), set(plan))
        self.assertEqual(len(set(plan)), 60)
        outcomes = [run.reference(top, flags, depth)
                    for _, depth, top, flags in plan for _ in run.BACKENDS]
        self.assertEqual(collections.Counter(status for status, _ in outcomes),
                         {"BOUNDED_SAFE": 36, "FAILED": 36, "INCONCLUSIVE": 34,
                          "INCONSISTENT": 8, "COVERED": 6})
        self.assertEqual(sum(len(hits) for _, hits in outcomes), 164)

    def test_duplicate_cannot_replace_missing_run(self):
        plan = run.matrix()
        results = [dict(case=case, depth=depth, backend=backend)
                   for case, depth, _, _ in plan for backend in run.BACKENDS]
        run.check_inventory(plan, results)
        results[-1] = results[0]
        with self.assertRaises(ValueError):
            run.check_inventory(plan, results)
        with self.assertRaises(ValueError):
            run.check_inventory([], [])

    def test_boundaries(self):
        # Each assertion is first observable one sample AFTER its trigger.
        cases = {
            "irq_bug": ("ap_set", 2),
            "buffer_drop": ("ap_stall", 3),
            "reg_priority": ("ap_reset", 1),
            "reg_hold": ("ap_hold", 3),
            "edge_repeat": ("ap_quiet", 3),
            "edge_miss": ("ap_rise", 2),
            "edge_reset": ("ap_reset", 3),
        }
        for name, (goal, t) in cases.items():
            top, flags = (run.CASES | run.EXTRA_CASES)[name]
            with self.subTest(case=name):
                if t >= 2:
                    self.assertNotIn(goal, run.reference(top, flags, t)[1])
                status, hits = run.reference(top, flags, t + 1)
                self.assertEqual(status, "FAILED")
                self.assertEqual(hits[goal], t)

    def test_cover_only_needs_both_goals(self):
        reg = run.EXTRA_CASES["reg_cover"]
        self.assertEqual(run.reference(*reg, 2), ("INCONCLUSIVE", {"cp_collision": 0}))
        self.assertEqual(run.reference(*reg, 3), ("COVERED", {"cp_collision": 0, "cp_rereset": 2}))
        self.assertEqual(run.reference("write_reg", (), 3)[0], "BOUNDED_SAFE")

    def test_reset_priority(self):
        self.assertEqual(run.reference(*run.EXTRA_CASES["reg_priority"], 2),
                         ("FAILED", {"cp_collision": 0, "cp_rereset": 1, "ap_reset": 1}))
        self.assertEqual(oracle.step("write_reg", (), 0, (0, 1, 1), (1,)), (0,))

    def test_rise_uses_old_state(self):
        for level, state, expected in [(1, (0, 0), (1, 1)), (1, (1, 1), (1, 0)),
                                       (0, (1, 0), (0, 0))]:
            self.assertEqual(oracle.step("rise_detector", (), 1, (1, level), state), expected)
        self.assertEqual(run.reference(*run.EXTRA_CASES["edge_miss"], 3),
                         ("FAILED", {"ap_rise": 2, "cp_high": 2}))

    def test_edge_witness(self):
        # High for two successive samples. Incorrectly retained pulse at sample 3.
        frames = [(0, 0, 1, 0), (1, 1, 0, 0), (1, 1, 1, 1), (1, 0, 1, 1)]
        top, flags = run.EXTRA_CASES["edge_repeat"]
        prop = dict(id="ap_quiet", kind="assert", sample=3,
                    trace=[dict(zip(run.FIELDS[top], frame)) for frame in frames])
        self.assertEqual(run.witness(None, "native", prop, top, flags), frames)
        prop["trace"][3]["pulse"] = 0
        with self.assertRaisesRegex(ValueError, "transition"):
            run.witness(None, "native", prop, top, flags)

    def test_control_and_mutant_benches(self):
        # Capture the generated simulator inputs without claiming a real SVA replay.
        top, flags = run.EXTRA_CASES["edge_reset"]
        frames = [(0, 0, 1, 1), (1, 1, 0, 0), (0, 0, 1, 1), (0, 0, 0, 1)]
        with tempfile.TemporaryDirectory() as tmp, patch("run.subprocess.run") as sim, \
                patch("run.check_sim_wave") as check_wave:
            parent = Path(tmp)
            source = run.source_for(top, flags)
            line = next(i for i, s in enumerate(source.splitlines(), 1) if "ap_reset:" in s)
            diagnostic = f"kirimasim: info: kirimasim 0.7.4\ndut.sv:{line}: error: Assertion failed [tb.dut @ 35000ps]"
            sim.side_effect = [subprocess.CompletedProcess([], 1, "", diagnostic),
                               subprocess.CompletedProcess([], 0, "", "")]
            run.replay("sim", parent, source, top, frames, "ap_reset")
            self.assertEqual([c.kwargs["mutant"] for c in check_wave.call_args_list], [True, False])
            mutant, control = parent / "mutant", parent / "control"
            tb = (mutant / "tb.sv").read_text()
            self.assertEqual(tb, (control / "tb.sv").read_text())
            self.assertIn("logic clk, rst_n, level;", tb)
            self.assertIn("wire prev, pulse;", tb)
            self.assertNotIn("pulse =", tb)
            self.assertEqual(tb.count("#5; clk = 1;"), 4)
            self.assertIn("`define MISS_RERESET", (mutant / "dut.sv").read_text())
            self.assertNotIn("`define MISS_RERESET", (control / "dut.sv").read_text())

    def test_replay_must_match_assertion_label_and_time_together(self):
        source = "ap_set: assert property (p);\nap_clear: assert property (q);"
        frames = [(0, 0, 0, 0), (1, 1, 1, 0), (1, 0, 0, 0)]
        good = "kirimasim: info: kirimasim 0.7.4\ndut.sv:1: error: Assertion failed [tb.dut @ 25000ps]"
        run.check_failures(good, source, "irq", frames, "ap_set")
        for bad in ("", good.replace(":1:", ":2:"), good.replace("dut.sv", "tb.sv"),
                    good.replace("25000", "15000") + "\ninfo @ 25000ps", good + "\n" + good):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                run.check_failures(bad, source, "irq", frames, "ap_set")

    def test_replay_checks_every_violation_in_trace(self):
        source = "ap_set: assert property (p);\nap_hold: assert property (q);"
        frames = [(0, 0, 0, 0), (1, 1, 1, 0), (1, 0, 0, 0), (1, 0, 0, 1)]
        first = "kirimasim: info: kirimasim 0.7.4\ndut.sv:1: error: Assertion failed [tb.dut @ 25000ps]"
        last = "dut.sv:2: error: Assertion failed [tb.dut @ 35000ps]"
        run.check_failures(first + "\n" + last, source, "irq", frames, "ap_hold")
        with self.assertRaises(ValueError):
            run.check_failures(last, source, "irq", frames, "ap_hold")
