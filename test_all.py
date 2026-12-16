# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check the aggregate CI gate independently of external binaries."""
import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import regression


class Aggregate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.args = ["regression.py", "--out", str(self.path / "all"), "--informal",
                     sys.executable, "--native", sys.executable, "--sim", sys.executable]

    def test_reconcile_junit_and_replay(self):
        data = dict(tests=2, failures=0, witnesses=4, replay_pairs=2, results=[
            dict(case="irq_bug", backend=backend, depth=3, passed=True, expected="FAILED",
                 witnesses=2, replay=1, exit_code=1, hits=dict(cp_both=1, ap_set=2))
            for backend in ("informal", "native")])
        plan = [("irq_bug", 3, "irq", ("CLEAR_FIRST",))]
        junit = self.path / "junit.xml"
        good = ('<testsuite tests="2" failures="0">'
                '<testcase classname="irq_bug" name="informal.d3"/>'
                '<testcase classname="irq_bug" name="native.d3"/></testsuite>')
        junit.write_text(good)
        with patch("run.matrix", return_value=plan):
            self.assertEqual(regression.verify_matrix("extended", self.path, data)["replay_pairs"], 2)
            for key, value in [("replay", 0), ("exit_code", 0), ("hits", {}), ("passed", False),
                               ("replay", True), ("hits", dict(cp_both=True, ap_set=2)),
                               ("witnesses", 2.0), ("exit_code", True)]:
                bad = copy.deepcopy(data)
                bad["results"][0][key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    regression.verify_matrix("extended", self.path, bad)
            for bad in (good.replace("native", "informal"), good.replace('tests="2"', 'tests="3"'),
                        good.replace('/>', '><skipped/></testcase>')):
                junit.write_text(bad)
                with self.assertRaises(ValueError):
                    regression.verify_matrix("extended", self.path, data)

    def test_each_failure_is_retained_and_later_suites_run(self):
        commands = []

        def runner(cmd):
            commands.append(cmd)
            return subprocess.CompletedProcess(cmd, 2 if "--fifo" in cmd else 0)

        def verify(name, path):
            if name == "vectors":
                raise ValueError("wrong totals")
            return {}

        with patch("sys.argv", self.args), patch("regression.os.access", return_value=True), \
                patch("pathlib.Path.is_file", return_value=True), patch("sweep.digest", return_value="test"), \
                patch("regression.subprocess.run", side_effect=runner), \
                patch("regression.verify", side_effect=verify), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(regression.main(), 1)
        self.assertEqual(len(commands), len(regression.SUITES))
        self.assertTrue(all("--sim" in cmd for cmd in commands))
        report = json.loads((self.path / "all/summary.json").read_text())
        self.assertFalse(report["passed"])
        self.assertEqual(report["suites"]["fifo"]["error"], "exit 2")
        self.assertEqual(report["suites"]["vectors"]["error"], "wrong totals")
        self.assertTrue(report["suites"]["hierarchy"]["passed"])

    def test_simulator_required_for_all(self):
        with patch("sys.argv", self.args[:-2]), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit) as ex:
            regression.main()
        self.assertEqual(ex.exception.code, 2)
        self.assertFalse((self.path / "all").exists())
