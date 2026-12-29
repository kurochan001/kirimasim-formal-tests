# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The unbounded guard experiment must not promote an unverified native result."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import guard_proof as proof
import run
from induction import graph


def frame(start, reset_n, sel, hi, lo):
    return dict(at_start=start, rst_n=reset_n, sel=sel, hi=hi, lo=lo)


def report():
    signals = {key: dict(width=1, signed=False, left=0, right=0,
                         kind="input" if key in ("sel", "rst_n") else "state")
               for key in ("at_start", "rst_n", "sel", "hi", "lo")}
    return dict(schema="kirimasim-formal/k-induction/1", backend="native", top="guard", target="ap_safe",
                assumptions=["as_initial_reset"], first_sample=1, simple_path=True, k=2, signals=signals,
                status="ALL_UNSAT", checks=dict(base=dict(status="UNSAT", checked_samples=3),
                                               step=dict(status="UNSAT")),
                legal_paths=dict(status="ENDLESS", formula="continuation.smt2"))


class GuardProof(unittest.TestCase):
    def test_step_is_separate_from_reachability(self):
        self.assertEqual([proof.step_failure((), k) for k in range(1, 4)], [True, False, False])
        self.assertTrue(all(proof.step_failure(("ESCAPE",), k) for k in range(1, 4)))
        path = [frame(0, 1, 0, 1, 0), frame(0, 0, 0, 1, 1)]
        proof.check_path(path, 1, (), base=False)
        with self.assertRaisesRegex(ValueError, "reset"):
            proof.check_path(path, 1, (), base=True)
        self.assertEqual(proof.invariant()["states"], [0, 1])

    def test_mutated_transition_breaks_the_invariant(self):
        original = run.step
        for q, inputs, error in [((1, 1), (0, 1), "reset"), ((0, 1), (1, 1), "closed")]:
            def changed(top, flags, t, x, state):
                return (1, 1) if (state, x) == (q, inputs) else original(top, flags, t, x, state)
            with self.subTest(q=q), patch("run.step", changed), self.assertRaisesRegex(ValueError, error):
                proof.invariant()

    def test_target_and_both_obligations_are_required(self):
        good = report()
        analysis = graph(False)
        self.assertIsNone(proof.inspect(good, (), 2, analysis))
        for keys, value in [("target", "another"), ("k", 2.0), ("first_sample", True), ("assumptions", []),
                            ("simple_path", False), ("legal_paths.status", "INCONCLUSIVE"),
                            ("checks.base.checked_samples", 2), ("checks.base.status", "UNKNOWN"),
                            ("checks.step.status", "TIMEOUT"), ("checks.step.frames", []),
                            ("signals.at_start.kind", "input")]:
            bad = copy.deepcopy(good)
            obj = bad
            *prefix, last = keys.split(".")
            for part in prefix:
                obj = obj[part]
            obj[last] = value
            with self.subTest(change=keys), self.assertRaises(ValueError):
                proof.inspect(bad, (), 2, analysis)
        with self.assertRaisesRegex(ValueError, "STEP_SAT"):
            proof.inspect(good, ("ESCAPE",), 2, graph(True))

    def test_reachable_counterexample_needs_a_valid_base(self):
        rows = [frame(1, 0, 0, 0, 0), frame(0, 1, 1, 0, 0), frame(0, 1, 1, 0, 1), frame(0, 0, 0, 1, 1)]
        data = report()
        del data["legal_paths"]
        data.update(status="BASE_FAILED", k=3, checks=dict(
            base=dict(checked_samples=4, status="SAT", sample=3, frames=rows),
            step=dict(status="SAT", frames=copy.deepcopy(rows))))
        args = (("ESCAPE",), 3, graph(True))
        self.assertEqual(proof.inspect(data, *args)[-1][-2:], (1, 1))
        for i, key, value in [(0, "rst_n", 1), (1, "at_start", 1), (2, "lo", 0), (3, "hi", True)]:
            bad = copy.deepcopy(data)
            bad["checks"]["base"]["frames"][i][key] = value
            with self.subTest(frame=i), self.assertRaises(ValueError):
                proof.inspect(bad, *args)
        data["checks"]["step"]["frames"][1]["lo"] = 1
        with self.assertRaisesRegex(ValueError, "transition"):
            proof.inspect(data, *args)

    def test_no_proof_for_unreviewed_rtl_or_missing_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(proof, "RTL_SHA256", "wrong"), self.assertRaisesRegex(ValueError, "review"):
                proof.verify(root)
            (root / "control").mkdir()
            (root / "control/design.sv").write_text(run.source_for("guard", ()))
            with self.assertRaises(FileNotFoundError):
                proof.verify(root)
            self.assertFalse((root / "formal.json").exists())

    def test_audit_refuses_changed_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = dict(checker={"guard_proof.py": "abc"}, versions={"native": "0.1"},
                        results=dict(control=dict(status="PROVEN"), escape=dict(status="FAILED", trace="wave.vcd")))
            (root / "report.json").write_text(json.dumps(data))
            manifest = proof.manifest(data)
            (root / "formal.json").write_text(json.dumps(manifest))
            with patch("sys.argv", ["guard_proof.py", "--audit", tmp]), patch.object(proof, "verify", return_value=data), \
                    patch("builtins.print"):
                self.assertEqual(proof.main(), 0)
                manifest["checks"][1]["status"] = "proven"
                (root / "formal.json").write_text(json.dumps(manifest))
                self.assertEqual(proof.main(), 1)
