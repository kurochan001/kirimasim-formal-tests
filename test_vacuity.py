# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check the proof, antecedent and cover bindings without external solvers."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import induction
import run
import vacuity


class Vacuity(unittest.TestCase):
    def test_reset_and_capacity(self):
        self.assertEqual(len(vacuity.CASES), 10)
        for case, (top, flags) in vacuity.CASES.items():
            labels = vacuity.vacuous_labels(top, flags)
            if case.endswith("_locked"):
                self.assertEqual(set(run.ASSERTS[top]) - labels, {"ap_reset"})
            else:
                self.assertEqual(labels, {"ap_shift"} if case == "queue1_ok" else set())
            self.assertEqual(vacuity.triggers(top, flags, {"rst_n": 0}), {"ap_reset"})

    def test_two_pushes_enable_shift_only_in_the_larger_queue(self):
        for case in ("queue1_ok", "queue3_ok"):
            top, flags = vacuity.CASES[case]
            state = (0,) * len(run.OUTPUTS[top])
            for t in (1, 2):
                state = run.step(top, flags, t, (1, 1, 0, 1), state)
            row = dict(zip(run.FIELDS[top], (1, 0, 1, 0) + state, strict=True))
            active = vacuity.triggers(top, flags, row)
            self.assertIn("ap_data", active)
            self.assertEqual("ap_shift" in active, case == "queue3_ok")

    def test_false_antecedent_on_a_legal_trace(self):
        top, flags = vacuity.CASES["queue3_ok"]
        row = dict.fromkeys(run.FIELDS[top], 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "work").mkdir()
            (path / "work/fifo_data.ap_shift_precondition.vcd").write_text("x: 2 cycles $end\n")
            with patch("vacuity.vcd_rows", return_value=[row, row]):
                with self.assertRaisesRegex(ValueError, "false trigger"):
                    vacuity.check_waves(path, top, flags + ("HOLD_RESET",), {"ap_shift": None})

    def test_locked_proof_needs_evidence_for_every_antecedent(self):
        top, flags = vacuity.CASES["queue1_locked"]
        names = ["fifo_data." + key for key in ("as_initial_reset", "as_lock", *run.ASSERTS[top],
                                                *run.COVERS[top])]
        log = ["KF_ALL " + " ".join(names), "KF_LEGAL 11"]
        properties = []
        invariant = ".cert.aig (invariant, for certifaiger)"
        for i, name in enumerate(names[2:], 2):
            prop = dict(name=name, engine=induction.IC3)
            if i < 10:
                prop.update(kind="assert", status="proven", vacuity="nonvacuous" if i == 2 else "vacuous")
                suffix = ".trace (trace, for aigsim)" if i == 2 else invariant
                log.append(f"informal: {name}:precondition: certificate: prop_{i}.precondition.btor2{suffix}")
            else:
                prop.update(kind="cover", status="unreachable")
            log.append(f"informal: {name}: certificate: prop_{i}.btor2{invariant}")
            properties.append(prop)
        raw = dict(schema="informal.shell/1", top=top, properties=properties,
                   summary=dict(total=14, proven=8, unreachable=6, covered=0))
        required, traces = vacuity.inspect_report(top, flags, raw, log)
        self.assertEqual((len(required), sum(required.values()), traces), (22, 21, {"ap_reset": None}))
        self.assertFalse(required["prop_2.precondition.btor2"])
        for bad in (log[:2] + log[3:], log + [log[2]],
                    [line.replace("prop_2.", "prop_3.") for line in log]):
            with self.assertRaisesRegex(ValueError, "certificate binding"):
                vacuity.inspect_report(top, flags, raw, bad)
        for i, key, value in ((0, "vacuity", "vacuous"), (1, "vacuity", "nonvacuous"),
                              (2, "status", "undetermined"), (8, "status", "covered"),
                              (8, "depth", 1), (3, "engine", "informal-bmc")):
            broken = copy.deepcopy(raw)
            broken["properties"][i][key] = value
            with self.subTest(i=i, key=key), self.assertRaises(ValueError):
                vacuity.inspect_report(top, flags, broken, log)
