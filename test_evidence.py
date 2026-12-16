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


# The testbench and DUT have separate clock symbols. The final falling edge
# may reach only tb before $finish. count loses its value on the third edge.
SIM_VCD = """$timescale
 1 ps
$end
$scope module tb $end
$var reg 1 ! clk $end
$scope module dut $end
$var wire 1 % clk $end
$var wire 1 & rst_n $end
$var wire 1 ' en $end
$var reg 2 ( count [1:0] $end
$var reg 1 ) at_start $end
$upscope $end
$upscope $end
$enddefinitions $end
#0
$dumpvars
0!
0%
0&
0'
bx (
1)
$end
#5000
1!
1%
b0 (
0)
#10000
0!
0%
1&
1'
#15000
1!
1%
b1 (
#20000
0!
0%
0'
#25000
1!
1%
b0 (
#30000
0!
0%
#35000
1!
1%
#40000
0!
"""


class SimulationWave(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "trace.vcd"
        self.frames = [(0, 0, 3), (1, 1, 0), (1, 0, 1), (1, 0, 0)]

    def verify(self, data, mutant=True):
        self.path.write_text(data)
        flags = ("LOSE_HOLD",) if mutant else ()
        run.check_sim_wave(self.path, "counter2", flags, self.frames, mutant=mutant)

    def test_uninitialized_sample_and_control(self):
        self.verify(SIM_VCD)
        self.verify(SIM_VCD + "0%\n")
        self.verify(SIM_VCD.replace("b1 (", "b01 ("))
        control = SIM_VCD.replace("#25000\n1!\n1%\nb0 (", "#25000\n1!\n1%")
        self.verify(control, mutant=False)
        with self.assertRaisesRegex(ValueError, "state"):
            self.verify(control)
        with self.assertRaisesRegex(ValueError, "state"):
            self.verify(SIM_VCD, mutant=False)

    def test_corrupted_replay(self):
        for old, new in [
            ("1 ps", "1 ns"), ("#5000", "#4999"), ("1%", "0%"), ("#40000", "#45000"),
            ("#40000\n0!", ""), ("#40000", "#40000\n1&"), ("0'", "1'"),
            ("bx (", "b0 ("), ("bx (", ""), ("b1 (", "bx ("), ("b1 (", "b001 ("),
            ("b1 (", "b10 ("), ("#20000", "#20000\nb0 ("), ("#15000", "#15000\n0'"),
            ("0)", "1)"), ("[1:0]", "[0:1]"), ("module dut", "module other"),
        ]:
            with self.subTest(change=(old, new)), self.assertRaises(ValueError):
                self.verify(SIM_VCD.replace(old, new))
        with self.assertRaises(ValueError):
            self.verify(SIM_VCD + "#45000\n1%\n")
        self.frames[-1] = (1, 0, 1)
        with self.assertRaisesRegex(ValueError, "witness"):
            self.verify(SIM_VCD)
