# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Exercise the runner's reporting and failure paths on one synthetic input."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import audit_results
import run
from test_evidence import VCD, irq_report


class CommandLine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "run"
        self.stderr = io.StringIO()
        # Only the executable preflight is real. subprocess.run is mocked below.
        self.args = ["run.py", "--out", str(self.out),
                     "--informal", sys.executable, "--native", sys.executable]

    @staticmethod
    def checker(cmd, *, stdout, **kwargs):
        _, top, depth, source, folder = cmd
        if (top, depth) != ("irq", "2") or source.read_text() != run.source_for("irq", ()):
            raise ValueError("unexpected checker input")
        folder.mkdir()
        (folder / "report.json").write_text(json.dumps(irq_report(folder.name)))
        if folder.name == "informal":
            (folder / "work").mkdir()
            (folder / "work/irq.cp_both.vcd").write_text(VCD)
        stdout.write("checked\n")
        return subprocess.CompletedProcess(cmd, 0)

    def invoke(self, checker):
        with patch("sys.argv", self.args), patch("run.matrix", return_value=[("irq_ok", 2, "irq", ())]), \
                patch("run.subprocess.run", side_effect=checker), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(self.stderr):
            return run.main()

    def test_summary_and_junit(self):
        self.assertEqual(self.invoke(self.checker), 0)
        summary = json.loads((self.out / "summary.json").read_text())
        self.assertEqual((summary["tests"], summary["failures"], summary["witnesses"]), (2, 0, 2))
        self.assertEqual(summary["replay_pairs"], 0)
        suite = ET.parse(self.out / "junit.xml").getroot()
        self.assertEqual(suite.get("failures"), "0")
        self.assertEqual(len(suite.findall("testcase")), 2)

    def test_offline_audit_reopens_both_kinds_of_evidence(self):
        self.assertEqual(self.invoke(self.checker), 0)
        parent = self.out / "irq_ok-d2"
        with patch("run.matrix", return_value=[("irq_ok", 2, "irq", ())]), \
                patch("subprocess.run", side_effect=AssertionError("tools must not run")):
            self.assertEqual(audit_results.audit("initial", self.out)["witnesses"], 2)
            for name, old, new in [
                ("design.sv", "module irq", "module other"),
                ("informal/work/irq.cp_both.vcd", "#10", "#11"),
                ("native/report.json", '"pending": 0', '"pending": 1'),
            ]:
                path = parent / name
                saved = path.read_text()
                path.write_text(saved.replace(old, new))
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "irq_ok-d2"):
                    audit_results.audit("initial", self.out)
                self.assertEqual(audit_results.audit("initial", self.out, summary_only=True)["bounded"], 2)
                path.write_text(saved)

    def test_timeout_keeps_log_and_runs_second_checker(self):
        def timeout(cmd, **kwargs):
            if cmd[-1].name == "informal":
                kwargs["stdout"].write("before timeout\n")
                raise subprocess.TimeoutExpired(cmd, 45)
            return self.checker(cmd, **kwargs)
        self.assertEqual(self.invoke(timeout), 1)
        rows = json.loads((self.out / "summary.json").read_text())["results"]
        self.assertEqual([r["passed"] for r in rows], [False, True])
        self.assertIn("timed out", rows[0]["error"])
        self.assertEqual((self.out / "irq_ok-d2/informal.log").read_text(), "before timeout\n")
        self.assertEqual(len(ET.parse(self.out / "junit.xml").findall("testcase/failure")), 1)

    def test_exit_code_cannot_be_overridden_by_valid_report(self):
        def wrong_exit(cmd, **kwargs):
            proc = self.checker(cmd, **kwargs)
            proc.returncode = 3
            return proc
        self.assertEqual(self.invoke(wrong_exit), 1)
        self.assertEqual(json.loads((self.out / "summary.json").read_text())["failures"], 2)

    def test_refuses_existing_output(self):
        self.out.mkdir()
        with self.assertRaises(SystemExit) as ex:
            self.invoke(self.checker)
        self.assertEqual(ex.exception.code, 2)
        self.assertIn(f"output already exists: {self.out}", self.stderr.getvalue())
        self.assertFalse(list(self.out.iterdir()))

    def test_missing_checker_does_not_create_output(self):
        self.args[-1] = str(self.out.parent / "missing")
        with self.assertRaises(SystemExit) as ex:
            self.invoke(self.checker)
        self.assertEqual(ex.exception.code, 2)
        self.assertIn("--native requires an executable", self.stderr.getvalue())
        self.assertFalse(self.out.exists())
