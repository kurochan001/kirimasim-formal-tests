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

import hierarchy
import regression
import run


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
            if name == "vectors-both":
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
        self.assertEqual(report["suites"]["vectors-both"]["error"], "wrong totals")
        self.assertTrue(report["suites"]["hierarchy-both"]["passed"])

    def test_suite_names_match_the_audit(self):
        """CI passes each directory name with a JUnit report to audit_results.py."""
        for name, (script, *flags) in regression.SUITES.items():
            if script == "run.py":
                self.assertEqual(flags, ["--" + name])
                self.assertTrue(run.matrix(name))
        self.assertNotIn("vectors", regression.SUITES)

    def test_default_and_explicit_hierarchy_modes_use_matching_audits(self):
        suite = regression.SUITES["hierarchy-both"]
        for index, option in enumerate(([], ["--hierarchy-both"], ["--hierarchy-shell"])):
            both = option != ["--hierarchy-shell"]
            name = "hierarchy-both" if both else "hierarchy"
            out = self.path / str(index)
            args = [*self.args, *option]
            args[2] = str(out)
            with self.subTest(option=option), patch("sys.argv", args), \
                    patch("regression.os.access", return_value=True), patch("pathlib.Path.is_file", return_value=True), \
                    patch("regression.subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as launch, \
                    patch("hierarchy.audit", return_value={"bounded": 24 if both else 12}) as audit, \
                    patch.dict(regression.SUITES, {"hierarchy-both": suite}, clear=True), \
                    patch("sweep.digest", return_value="test"), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(regression.main(), 0)
                self.assertEqual("--both" in launch.call_args.args[0], both)
                audit.assert_called_once_with(out / name, both=both)
                self.assertEqual("rejects hierarchical labels" in (out / "summary.md").read_text(), not both)

    def test_hierarchy_requires_native_verdicts_and_shell_evidence(self):
        rows = []
        for case, flags in hierarchy.CASES.items():
            for depth in hierarchy.DEPTHS:
                status, hits = run.reference(hierarchy.TOP, flags, depth)
                counts = dict(witnesses=len(hits), replay_pairs=sum(".ap_" in key for key in hits))
                rows.append(dict(case=case, depth=depth, shell=dict(cli_exit_code=3, hits=hits, **counts),
                                 native=dict(cli_exit_code=run.RC[status], status=status, hits=hits, **counts)))
        totals = dict(witnesses=32, replay_pairs=8)
        data = dict(scope=hierarchy.SCOPE, probes=12, errors=0, shell=totals, native=totals, results=rows)
        data = json.loads(json.dumps(data))
        self.assertEqual(regression.verify_hierarchy(data),
                         dict(bounded=12, shell_probes=12, witnesses=64, replay_pairs=16))
        left = next(i for i, row in enumerate(rows) if (row["case"], row["depth"]) == ("left", 3))
        moved = {key.replace("left.ap", "right.ap"): t for key, t in rows[left]["native"]["hits"].items()}
        for part, key, value in [("native", "cli_exit_code", 2), ("native", "cli_exit_code", True),
                                 ("native", "status", "UNSUPPORTED"), ("native", "hits", moved),
                                 ("native", "witnesses", 0), ("native", "replay_pairs", 0),
                                 ("shell", "cli_exit_code", 1), ("shell", "hits", {})]:
            bad = copy.deepcopy(data)
            bad["results"][left][part][key] = value
            with self.subTest(part=part, key=key), self.assertRaises(ValueError):
                regression.verify_hierarchy(bad)
        for change in (dict(errors=1), dict(scope="informal.shell/1 only"), dict(results=data["results"][:-1]),
                       dict(native=dict(totals, witnesses=0))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                regression.verify_hierarchy(data | change)

    def test_hierarchy_both_requires_two_verdicts_per_case_without_counting_the_shell_twice(self):
        rows = []
        for case, flags in hierarchy.CASES.items():
            for depth in hierarchy.DEPTHS:
                status, hits = run.reference(hierarchy.TOP, flags, depth)
                cli = dict(cli_exit_code=run.RC[status], status=status, hits=hits, witnesses=len(hits),
                           replay_pairs=sum(k in run.ASSERTS[hierarchy.TOP] for k in hits))
                rows.append(dict(case=case, depth=depth, informal=cli, native=cli))
        totals = dict(witnesses=32, replay_pairs=8)
        data = dict(scope=hierarchy.BOTH_SCOPE, probes=12, errors=0, informal=totals, native=totals, results=rows)
        self.assertEqual(hierarchy.verify_summary(data, both=True),
                         dict(bounded=24, witnesses=64, replay_pairs=16))
        with self.assertRaises(ValueError):
            hierarchy.verify_summary(data)
        for change in (dict(shell=totals), dict(probes=12.0), dict(errors=False),
                       dict(results=rows[:-1] + [rows[0]]), dict(informal=dict(totals, replay_pairs=0))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                hierarchy.verify_summary(data | change, both=True)
        for field, value in (("cli_exit_code", 3), ("cli_exit_code", True), ("status", "BOUNDED_SAFE"),
                             ("hits", {"ap_sample": 2}), ("replay_pairs", 1)):
            bad = json.loads(json.dumps(data))
            bad["results"][-1]["informal"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                hierarchy.verify_summary(bad, both=True)

    def test_simulator_required_for_all(self):
        with patch("sys.argv", self.args[:-2]), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit) as ex:
            regression.main()
        self.assertEqual(ex.exception.code, 2)
        self.assertFalse((self.path / "all").exists())
