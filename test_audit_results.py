# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The offline audit must detect tampering independently on each side of a replay."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import audit_results
import run
from test_evidence import SIM_VCD


class ReplayArchive(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        frames = [(0, 0, 3), (1, 1, 0), (1, 0, 1), (1, 0, 0)]
        self.args = (self.path, "counter2", ("LOSE_HOLD",), "ap_hold", frames)
        for name, flags in (("mutant", ("LOSE_HOLD",)), ("control", ())):
            where = self.path / name
            where.mkdir()
            src = run.source_for("counter2", flags)
            (where / "dut.sv").write_text(src)
            (where / "tb.sv").write_text(run.testbench("counter2", frames))
            wave = SIM_VCD
            log = "kirimasim: info: finish at 40 ns\n"
            if flags:
                line = next(i for i, s in enumerate(src.splitlines(), 1) if "ap_hold:" in s)
                log = f"kirimasim: info: kirimasim 0.7.4\ndut.sv:{line}: error: Assertion failed [tb.dut @ 35000ps]\n" + log
            else:
                wave = wave.replace("#25000\n1!\n1%\nb0 (", "#25000\n1!\n1%")
            (where / "sim.log").write_text(log)
            (where / "trace.vcd").write_text(wave)

    def test_tampered_inputs_diagnostics_and_waves(self):
        run.audit_replay(*self.args)
        for file, old, new in [
            ("mutant/dut.sv", "LOSE_HOLD", "OTHER"),
            ("control/dut.sv", "module counter2", "module other"),
            ("control/tb.sv", "en = 1;", "en = 0;"),
            ("mutant/tb.sv", "clk = 1;", "clk = 0;"),
            ("mutant/sim.log", "35000ps", "25000ps"),
            ("control/sim.log", "40 ns", "30 ns"),
            ("control/sim.log", "40 ns", "40 ns\nAssertion failed"),
            ("mutant/trace.vcd", "b1 (", "b0 ("),
            ("control/trace.vcd", "b1 (", "b0 ("),
        ]:
            path = self.path / file
            saved = path.read_text()
            path.write_text(saved.replace(old, new))
            with self.subTest(file=file, new=new), self.assertRaises(ValueError):
                run.audit_replay(*self.args)
            path.write_text(saved)

    def test_recheck_labelled_replay(self):
        path = self.path / "mutant/sim.log"
        log = path.read_text().replace("0.7.4", "0.7.5").replace("tb.dut ", "tb.dut.ap_hold ")
        path.write_text(log)
        run.audit_replay(*self.args)
        path.write_text(log.replace(".ap_hold", ".ap_reset"))
        with self.assertRaisesRegex(ValueError, "scope"):
            run.audit_replay(*self.args)

    def test_missing_files_return_nonzero(self):
        stderr = io.StringIO()
        with patch("sys.argv", ["audit_results.py", "initial", str(self.path)]), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(audit_results.main(), 1)
        self.assertIn("summary.json", stderr.getvalue())
