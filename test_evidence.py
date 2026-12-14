# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Small synthetic reports and a delta-encoded scalar VCD for corruption tests."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import run


VCD = """$timescale 1ns $end
$scope module irq $end
$var wire 1 ! clk $end
$var reg 1 " rst_n $end
$var reg 1 # event_i $end
$var reg 1 $ w1c $end
$var reg 1 % pending $end
$upscope $end
$enddefinitions $end
#0
$dumpvars
1!
0"
0#
0$
0%
$end
#5
0!
#10
1!
1"
1#
1$
#15
0!
#20
"""


def irq_report(backend):
    props = [dict(id=name, kind="assert", status="BOUNDED_SAFE") for name in run.ASSERTS["irq"]]
    cover = dict(id="cp_both", kind="cover", status="COVERED", sample=1)
    props.append(cover)
    report = dict(schema="kirimasim-formal/1", top="irq", backend=backend, depth=2,
                  status="BOUNDED_SAFE", assumptions=["as_initial_reset"], properties=props)
    if backend == "native":
        cover["trace"] = [dict(rst_n=0, event_i=0, w1c=0, pending=0, at_start=1),
                          dict(rst_n=1, event_i=1, w1c=1, pending=0, at_start=0)]
    else:
        report["assumption_depth_raw"] = 1
        cover["vcd"] = "work/irq.cp_both.vcd"
    return report


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.vcd = self.folder / "work/irq.cp_both.vcd"
        self.vcd.parent.mkdir()
        self.vcd.write_text(VCD)

    def inspect(self, report):
        (self.folder / "report.json").write_text(json.dumps(report))
        return run.inspect(self.folder, report["backend"], "irq", (), 2, "BOUNDED_SAFE", {"cp_both": 1})

    def test_delta_vcd_and_native(self):
        expected = {"cp_both": [(0, 0, 0, 0), (1, 1, 1, 0)]}
        for backend in run.BACKENDS:
            self.assertEqual(self.inspect(irq_report(backend)), expected)

    def test_vcd_corruption(self):
        for before, after in [
            ("1 # event_i", "2 # event_i [1:0]"), ("1 # event_i", "1 $ event_i"),
            ("event_i", "unknown"), ("0%", ""), ("1#", "x#"), ("1$", "z$"),
            ("1#", "b1 #"), ("1#", "0#"), ("#10", "#11"), ("#20", "#10"),
            ("#20", ""), ("#15", "1%\n#15"), ("#15", "#15\n1%"),
        ]:
            with self.subTest(change=(before, after)), self.assertRaises(ValueError):
                self.vcd.write_text(VCD.replace(before, after))
                self.inspect(irq_report("informal"))

    def test_missing_and_escaped_link(self):
        self.vcd.unlink()
        with self.assertRaises(FileNotFoundError):
            self.inspect(irq_report("informal"))
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "other.vcd"
            outside.write_text(VCD)
            self.vcd.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "outside"):
                self.inspect(irq_report("informal"))

    def test_native_signal_types(self):
        for value in [True, 1.0, 2, "1", "X", None]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                report = irq_report("native")
                report["properties"][-1]["trace"][1]["event_i"] = value
                self.inspect(report)
        report = irq_report("native")
        del report["properties"][-1]["trace"][0]["pending"]
        with self.assertRaisesRegex(ValueError, "missing signal"):
            self.inspect(report)

    def test_sample_and_property_metadata(self):
        base = irq_report("native")
        for key, value in [("sample", True), ("sample", 1.0), ("kind", "assert"),
                           ("id", "cp_other"), ("vcd", "stale.vcd")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                report = copy.deepcopy(base)
                report["properties"][-1][key] = value
                self.inspect(report)
        base["properties"][-1]["trace"][1]["at_start"] = 1
        with self.assertRaisesRegex(ValueError, "at_start"):
            self.inspect(base)

    def test_unexpected_evidence(self):
        for key, value in [("trace", []), ("sample", 0), ("vcd", "work/x.vcd")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                report = irq_report("native")
                report["properties"][0][key] = value
                self.inspect(report)

    def test_wrong_horizon(self):
        for key, value in [("depth", 3), ("depth", 2.0), ("assumption_depth_raw", 0)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                report = irq_report("informal")
                report[key] = value
                self.inspect(report)
        with self.assertRaises(ValueError):
            self.inspect(dict(irq_report("native"), first_illegal=0))

    def test_duplicate_json_keys(self):
        data = json.dumps(irq_report("native")).replace('"depth": 2', '"depth": 5, "depth": 2')
        (self.folder / "report.json").write_text(data)
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            run.inspect(self.folder, "native", "irq", (), 2, "BOUNDED_SAFE", {"cp_both": 1})
