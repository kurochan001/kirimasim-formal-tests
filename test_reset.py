# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Power-up states, simultaneous failures and concrete four-state replay."""
import itertools
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run


class PowerUp(unittest.TestCase):
    def test_reset_at_start_and_again_after_load(self):
        power_up = dict(cp_00=0, cp_01=0, cp_10=0, cp_11=0)
        self.assertEqual(len(run.matrix("reset")), 20)
        self.assertEqual(run.reference("boot", (), 2), ("INCONCLUSIVE", power_up))
        for flags, violations in [
            (("KEEP_Q",), dict(ap_q=1)),
            (("KEEP_VALID",), dict(ap_valid=1)),
            (("KEEP_FULL",), dict(ap_q=1, ap_valid=1, cp_rereset=1)),
        ]:
            self.assertEqual(run.reference("boot", flags, 2), ("FAILED", power_up | violations))
        reached = power_up | dict(cp_rereset=2)
        self.assertEqual(run.reference("boot", (), 5), ("BOUNDED_SAFE", reached))
        self.assertEqual(run.reference("boot", ("FIRST_ONLY",), 3), ("BOUNDED_SAFE", reached))
        self.assertEqual(run.reference("boot", ("FIRST_ONLY",), 4),
                         ("FAILED", reached | dict(ap_q=3, ap_valid=3)))

    def test_initial_covers_distinguish_all_four_values(self):
        for q, valid in itertools.product(range(2), repeat=2):
            row = dict(at_start=1, rst_n=0, en=0, d=0, q=q, valid=valid)
            goal = dict(id=f"cp_{q}{valid}", kind="cover", sample=0, trace=[row])
            self.assertEqual(run.witness(None, "native", goal, "boot", ()), [(0, 0, 0, q, valid)])
            row["valid"] ^= 1
            with self.assertRaisesRegex(ValueError, "false cover"):
                run.witness(None, "native", goal, "boot", ())

    def test_replay_releases_both_values_before_the_first_edge(self):
        flags = ("KEEP_Q",)
        source = run.source_for("boot", flags)
        line = next(i for i, s in enumerate(source.splitlines(), 1) if "ap_q:" in s)
        message = f"kirimasim: info: kirimasim 0.7.4\ndut.sv:{line}: error: Assertion failed [tb.dut @ 15000ps]"
        with tempfile.TemporaryDirectory() as tmp, patch("run.subprocess.run") as sim, \
                patch("run.check_sim_wave"):
            sim.side_effect = [subprocess.CompletedProcess([], 1, "", message),
                               subprocess.CompletedProcess([], 0, "", "")]
            root = Path(tmp)
            frames = [(0, 0, 0, 1, 0), (1, 1, 0, 1, 0)]
            run.replay("sim", root, source, "boot", frames, "ap_q", flags)
            self.assertEqual((root / "mutant/dut.sv").read_text(), source)
            tb = (root / "mutant/tb.sv").read_text()
            self.assertEqual(tb, (root / "control/tb.sv").read_text())
            before, after = tb.split("#5;", 1)
            self.assertIn("force dut.q = 1'd1;\nforce dut.valid = 1'd0;\n"
                          "release dut.q;\nrelease dut.valid;", before)
            self.assertNotIn("dut.", after)

    def test_both_waveforms_must_start_from_the_witness(self):
        prefix = """$timescale 1 ps $end
$scope module tb $end
$scope module dut $end
$var wire 1 C clk $end
$var wire 1 R rst_n $end
$var wire 1 E en $end
$var wire 1 D d $end
$var reg 1 Q q $end
$var reg 1 V valid $end
$upscope $end
$upscope $end
$enddefinitions $end
#0
0C
0R
0E
0D
1Q
0V
#5000
1C
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.vcd"
            frames = [(0, 0, 0, 1, 0), (0, 0, 0, 1, 0)]
            for mutant, flags, update in [(True, ("KEEP_Q",), ""), (False, (), "0Q\n")]:
                data = prefix + update + "#10000\n0C\n#15000\n1C\n#20000\n"
                path.write_text(data)
                run.check_sim_wave(path, "boot", flags, frames, mutant=mutant)
                for bad in ("xQ", "0Q", "1V", ""):
                    path.write_text(data.replace("1Q", bad))
                    with self.subTest(mutant=mutant, bad=bad), self.assertRaises(ValueError):
                        run.check_sim_wave(path, "boot", flags, frames, mutant=mutant)
