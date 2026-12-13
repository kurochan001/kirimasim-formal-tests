# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check the oracle against hand-derived boundaries and reject corrupted results."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import run


class Oracle(unittest.TestCase):
    def test_irq_priority(self):
        self.assertEqual(run.reference(*run.CASES["irq_bug"], 2), ("BOUNDED_SAFE", {"cp_both": 1}))
        self.assertEqual(run.reference(*run.CASES["irq_bug"], 3),
                         ("FAILED", {"cp_both": 1, "ap_set": 2}))

    def test_buffer(self):
        self.assertEqual(run.reference(*run.CASES["buffer_drop"], 3),
                         ("BOUNDED_SAFE", {"cp_stall": 2}))
        self.assertEqual(run.reference(*run.CASES["buffer_drop"], 5),
                         ("FAILED", {"cp_stall": 2, "ap_stall": 3}))

    def test_overconstraint(self):
        for key in ("irq_masked", "irq_locked"):
            self.assertEqual(run.reference(*run.CASES[key], 5), ("INCONCLUSIVE", {}))
        self.assertEqual(run.reference(*run.CASES["irq_conflict"], 5), ("INCONSISTENT", {}))


class Integrity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        reports = [{"id": key, "kind": "assert", "status": "BOUNDED_SAFE"} for key in run.ASSERTS["irq"]]
        reports.append({"id": "cp_both", "kind": "cover", "status": "COVERED", "sample": 1,
                        "trace": [{"rst_n": 0, "event_i": 0, "w1c": 0, "pending": 0},
                                  {"rst_n": 1, "event_i": 1, "w1c": 1, "pending": 0}]})
        self.good = {"schema": "kirimasim-formal/1", "backend": "native", "top": "irq", "depth": 2,
                     "status": "BOUNDED_SAFE", "assumptions": ["as_initial_reset"], "properties": reports}
        self.inspect(self.good)

    def inspect(self, result):
        (self.path/"report.json").write_text(json.dumps(result))
        return run.inspect(self.path, "native", "irq", (), 2, "BOUNDED_SAFE", {"cp_both": 1})

    def test_inventory(self):
        for key in ("properties", "assumptions"):
            bad = copy.deepcopy(self.good)
            bad[key].pop()
            with self.assertRaises(ValueError):
                self.inspect(bad)

    def test_duplicate(self):
        self.good["properties"][1]["id"] = "ap_reset"
        with self.assertRaises(ValueError):
            self.inspect(self.good)

    def test_witness(self):
        for name in ("event_i", "w1c", "pending", "rst_n"):
            bad = copy.deepcopy(self.good)
            bad["properties"][-1]["trace"][1][name] ^= 1
            with self.assertRaises(ValueError):
                self.inspect(bad)

    def test_sample(self):
        self.good["properties"][-1]["sample"] = 0
        with self.assertRaises(ValueError):
            self.inspect(self.good)

    def test_no_evidence_outside_run(self):
        with self.assertRaises(ValueError):
            run.witness(self.path, "informal", {"sample": 1, "id": "cp_both", "vcd": "../a.vcd"}, "irq", ())

    def test_unsupported_status(self):
        self.good["properties"][0]["status"] = "UNKNOWN"
        with self.assertRaises(ValueError):
            self.inspect(self.good)


if __name__ == "__main__":
    unittest.main()
