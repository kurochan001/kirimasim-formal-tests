# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Exercise the generate guard without a solver."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import generate_check as guard


class GenerateCondition(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        self.codes = root / "exit_codes.json"
        self.codes.write_text('{"inside": 2, "explicit": 1}')
        for name, source in guard.designs().items():
            (root / name).mkdir()
            (root / f"{name}.sv").write_text(source)
            (root / name / "design.sv").write_text(source)
        for log in (root / "inside.log", root / "inside/stderr.log"):
            log.write_text(guard.DIAGNOSTIC + "\n")
        self.report = root / "explicit/report.json"
        self.report.write_text(json.dumps(dict(
            schema="kirimasim-formal/1", backend="informal", top="dut", depth=5, assumption_depth_raw=4,
            assumptions=[], status="FAILED",
            properties=[dict(id="ap_low", kind="assert", status="FAILED", sample=1, vcd="work/dut.ap_low.vcd")])))
        self.wave = root / "explicit/work/dut.ap_low.vcd"
        self.wave.parent.mkdir()
        self.wave.write_text("""$comment informal trace of dut.ap_low: 2 cycles $end
$timescale 1ns $end
$scope module dut $end
$var wire 1 ! clk $end
$var reg 1 # q $end
$upscope $end
$enddefinitions $end
#0
1!
0#
#5
0!
#10
1!
1#
#15
0!
#20
""")

    def test_audit_requires_no_tools_and_only_the_condition_differs(self):
        with patch("generate_check.subprocess.run") as launch:
            guard.audit(self.root)
            launch.assert_not_called()
        inside = (self.root / "inside.sv").read_text()
        self.assertIn("if (N inside {2, 3})", inside)
        self.assertEqual(inside.replace("N inside {2, 3}", "N == 2 || N == 3"),
                         (self.root / "explicit.sv").read_text())

    def test_reject_safe_verdict_even_with_expected_exit_and_diagnostic(self):
        (self.root / "inside/report.json").write_text('{"status":"BOUNDED_SAFE"}')
        with self.assertRaisesRegex(ValueError, "produced a verdict"):
            guard.audit(self.root)

    def test_no_false_pass_on_other_errors_or_forged_codes(self):
        for codes in ('{"inside":0,"explicit":1}', '{"inside":3,"explicit":1}',
                      '{"inside":2,"explicit":true}', '{"inside":0,"inside":2,"explicit":1}'):
            self.codes.write_text(codes)
            with self.subTest(codes=codes), self.assertRaises(ValueError):
                guard.audit(self.root)
        self.codes.write_text('{"inside":2,"explicit":1}')
        (self.root / "inside/stderr.log").write_text("unrelated syntax error")
        with self.assertRaisesRegex(ValueError, "missing generate rejection"):
            guard.audit(self.root)

    def test_require_exact_control_failure_and_source(self):
        original = self.report.read_text()
        for field, bad in (("sample", True), ("sample", 2), ("status", "BOUNDED_SAFE"),
                           ("vcd", "../other.vcd"), ("id", "other")):
            report = json.loads(original)
            report["properties"][0][field] = bad
            self.report.write_text(json.dumps(report))
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                guard.audit(self.root)
        self.report.write_text(original)
        (self.root / "explicit/design.sv").write_text((self.root / "inside.sv").read_text())
        with self.assertRaisesRegex(ValueError, "wrong design"):
            guard.audit(self.root)

    def test_control_needs_real_transition(self):
        original = self.wave.read_text()
        for old, new in (("1#", "0#"), ("0#", "1#"), ("1#", "x#"), ("dut.ap_low", "dut.other")):
            self.wave.write_text(original.replace(old, new))
            with self.subTest(change=new), self.assertRaises(ValueError):
                guard.audit(self.root)


if __name__ == "__main__":
    unittest.main()
