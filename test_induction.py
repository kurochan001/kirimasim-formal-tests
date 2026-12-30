# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check the induction experiment's classification and evidence gate without proof tools."""
import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import induction
import run


class Induction(unittest.TestCase):
    def test_legacy_driver_only_identifies_archives(self):
        parser = argparse.ArgumentParser()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            options = argparse.Namespace(informal=root / "kirimasim-formal", proof_tools=root,
                                         driver=root / "certificate_check.py", out=root / "new")
            options.driver.touch()
            for name in ("informal", "kirimasim-formal", *induction.TOOLS.values()):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch(mode=0o755)
            with patch("induction.digest", return_value=induction.LEGACY_DRIVER_SHA256), \
                    patch.object(parser, "error", side_effect=SystemExit) as error:
                with self.assertRaises(SystemExit):
                    induction.prepare(parser, options)
                self.assertIn("pinned fork", error.call_args.args[0])
            with patch("induction.digest", return_value=induction.DRIVER_SHA256):
                _, hashes = induction.prepare(parser, options)
                self.assertEqual(hashes["driver"], induction.DRIVER_SHA256)

    def test_one_step_failure_is_unreachable(self):
        graph = induction.graph(False)
        self.assertEqual(graph["base"], [[0], [0, 1]])
        self.assertEqual(graph["reachable"], [0, 1])
        self.assertIsNone(graph["first_bad"])
        self.assertEqual(graph["step1_failures"], [[2, 3]])
        self.assertEqual(graph["unreachable_step1_starts"], [2])
        self.assertEqual(graph["step2_failures"], [])
        self.assertTrue(graph["high_bit_stays_clear"])
        self.assertEqual(run.reference("guard", (), 6), ("BOUNDED_SAFE", {}))

    def test_real_violation_needs_a_reset_prefix(self):
        graph = induction.graph(True)
        self.assertEqual(graph["reachable"], [0, 1, 3])
        self.assertEqual(graph["first_bad"], 3)
        self.assertEqual(graph["step2_failures"], [[0, 1, 3]])
        self.assertFalse(graph["high_bit_stays_clear"])
        flags = ("ESCAPE",)
        self.assertEqual(run.reference("guard", flags, 3), ("BOUNDED_SAFE", {}))
        self.assertEqual(run.reference("guard", flags, 4), ("FAILED", {"ap_safe": 3}))


class Certificates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve()
        self.cert = self.path / "cert"
        self.cert.mkdir()
        (self.path / "work").mkdir()
        for stem, proof in [("prop_1.btor2", True), ("prop_1.precondition.btor2", False)]:
            model = self.path / "work" / stem
            model.write_text("model")
            row = dict(informal_certificate=1, engine="informal-kind", model=str(model),
                       bit_level_model=stem + ".model.aig")
            if proof:
                row.update(verdict="safe", evidence="k-induction", k=2,
                           file=stem + ".cert.aig", checker="certifaiger")
            else:
                row.update(verdict="unsafe", evidence="trace", file=stem + ".trace", checker="aigsim")
            for key in ("file", "bit_level_model"):
                (self.cert / row[key]).write_text("fixture")
            (self.cert / (stem + ".cert.json")).write_text(json.dumps(row))

    def test_wrong_model_engine_depth_and_missing_precondition(self):
        main = self.cert / "prop_1.btor2.cert.json"
        data = induction.load(main)
        for key, value in [("engine", "informal-bmc"), ("model", str(main)), ("k", 1),
                           ("k", 2.0), ("checker", "aigsim"), ("verdict", "unsafe"),
                           ("bit_level_model", "prop_1.precondition.btor2.model.aig"),
                           ("file", "../file")]:
            main.write_text(json.dumps(data | {key: value}))
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                induction.certificates(self.path, False, induction.KIND)
        main.write_text(json.dumps(data))
        (self.cert / "prop_1.precondition.btor2.cert.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            induction.certificates(self.path, False, induction.KIND)

    def test_ic3_requires_an_invariant_without_k(self):
        for path in self.cert.glob("*.cert.json"):
            data = induction.load(path)
            data["engine"] = induction.IC3
            if data["verdict"] == "safe":
                data["evidence"] = "invariant"
            path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "unexpected k"):
            induction.certificates(self.path, False, induction.IC3)
        main = self.cert / "prop_1.btor2.cert.json"
        data = induction.load(main)
        del data["k"]
        main.write_text(json.dumps(data))
        rows = induction.certificates(self.path, False, induction.IC3)
        self.assertEqual([r["evidence"] for r in rows], ["invariant", "trace"])
        with self.assertRaises(ValueError):
            induction.certificates(self.path, False, induction.KIND)

    def test_success_exit_alone_is_insufficient(self):
        expected = induction.certificates(self.path, False, induction.KIND)
        self.assertEqual([e["evidence"] for e in expected], ["k-induction", "trace"])
        report = self.path / "checked.json"
        with patch("induction.subprocess.run") as check:
            report.write_text(json.dumps(expected))
            induction.external_check(self.path, expected, "driver", {})
            self.assertIn("--strict", check.call_args.args[0])
            for rows in ([], expected[:1], [expected[0], expected[0]],
                         [expected[0] | {"result": "timeout"}, expected[1]]):
                report.write_text(json.dumps(rows))
                with self.assertRaisesRegex(ValueError, "unconfirmed"):
                    induction.external_check(self.path, expected, "driver", {})
