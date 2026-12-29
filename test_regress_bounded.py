# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check the handoff of audited results to the kirimasim-regress formal manifest."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import regress_bounded as adapter


class BoundedManifest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.row = dict(case="irq_bug", depth=3, backend="native", hits={"ap_set": 2, "cp_both": 1})

    def export(self, props, hits):
        folder = self.root / "irq_bug-d3" / self.row["backend"]
        folder.mkdir(exist_ok=True, parents=True)
        (folder / "report.json").write_text(json.dumps(dict(properties=props)))
        return list(adapter.observations(self.root, self.row, "irq", ("CLEAR_FIRST",), hits))

    def test_bounded_never_becomes_proven_and_unknown_stays_unknown(self):
        props = [dict(id="ap_reset", kind="assert", status="BOUNDED_SAFE"),
                 dict(id="cp_a", kind="cover", status="NOT_REACHED"),
                 dict(id="cp_b", kind="cover", status="INCONCLUSIVE")]
        checked = self.export(props, {})
        self.assertEqual([p["status"] for p in checked], ["bounded", "unreached", "unknown"])
        self.assertTrue(all(p["depth"] == 3 for p in checked))
        self.assertEqual(checked[0]["name"], "irq_bug-d3/native/ap_reset")

    def test_missing_or_late_fork_result_cannot_satisfy_a_rule(self):
        self.row["backend"] = "informal"
        props = [dict(id="ap_set", kind="assert", status="BOUNDED_SAFE"),
                 dict(id="cp_both", kind="cover", sample=2, status="COVERED")]
        self.assertEqual([p["status"] for p in self.export(props, self.row["hits"])], ["unknown", "unknown"])

    def test_traces_are_required_and_relative(self):
        props = [dict(id="ap_set", kind="assert", status="FAILED", sample=2),
                 dict(id="cp_both", kind="cover", status="COVERED", sample=1)]
        with self.assertRaisesRegex(ValueError, "missing trace"):
            self.export(props, self.row["hits"])
        wave = self.root / "irq_bug-d3/native/mutant/trace.vcd"
        wave.parent.mkdir()
        wave.touch()
        failed, covered = self.export(props, self.row["hits"])
        self.assertEqual((failed["status"], failed["trace"]), ("violated", "irq_bug-d3/native/mutant/trace.vcd"))
        self.assertEqual((covered["status"], covered["trace"]), ("reached", "irq_bug-d3/native/report.json"))

    def test_evidence_gate_precedes_export(self):
        with patch("audit_results.audit", side_effect=ValueError("bad trace")), self.assertRaisesRegex(
                ValueError, "bad trace"):
            adapter.manifest("initial", self.root, {})
