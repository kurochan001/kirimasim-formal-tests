# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""A future contradiction must not erase an earlier legal counterexample."""
import json
import subprocess
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import run


class LegalPrefix(unittest.TestCase):
    def test_conflict_can_precede_coincide_with_or_follow_observation(self):
        initial = {"cp_initial": 0}
        start = initial | {"cp_start": 1}
        failure = start | {"cp_data": 2, "ap_data": 2}
        for case, depth, status, hits in (
                ("prefix_stop1", 2, "INCONSISTENT", initial),
                ("prefix_stop2", 2, "INCONCLUSIVE", start),
                ("prefix_stop2", 3, "INCONSISTENT", start),
                ("prefix_stop3", 3, "FAILED", failure),
                ("prefix_stop3", 4, "INCONSISTENT", failure),
                ("prefix_stop3", 5, "INCONSISTENT", failure),
                ("prefix_clean3", 5, "INCONSISTENT", start | {"cp_data": 2}),
                ("prefix_ok", 4, "BOUNDED_SAFE", start | {"cp_data": 2, "cp_end": 3})):
            with self.subTest(case=case, depth=depth):
                self.assertEqual(run.reference(*run.PREFIX_CASES[case], depth), (status, hits))

    def test_reject_evidence_at_first_illegal_sample(self):
        rows = [(0, 0, 0, 0, 0, 0), (1, 0, 1, 0, 0, 0), (1, 0, 1, 1, 0, 1)]
        prop = dict(id="ap_data", kind="assert", sample=2,
                    trace=[dict(zip(run.FIELDS["prefix"], row)) for row in rows])
        self.assertEqual(run.witness(None, "native", prop, *run.PREFIX_CASES["prefix_stop3"]), rows)
        with self.assertRaisesRegex(ValueError, "illegal inputs at sample 2"):
            run.witness(None, "native", prop, *run.PREFIX_CASES["prefix_stop2"])

    def test_consistency_fields_are_backend_specific(self):
        top, flags = run.PREFIX_CASES["prefix_stop3"]
        status, first = run.reference(top, flags, 4)
        props = []
        for key in (*run.ASSERTS[top], *run.COVERS[top]):
            cover = key in run.COVERS[top]
            row = dict(id=key, kind="cover" if cover else "assert", status="INCONCLUSIVE")
            if key in first:
                row.update(sample=first[key], status="COVERED" if cover else "FAILED")
            props.append(row)
        with tempfile.TemporaryDirectory() as tmp, patch("run.witness"):
            path = Path(tmp)
            for backend, field, value in [("informal", "assumption_depth_raw", 2),
                                          ("native", "first_illegal", 3)]:
                args = (path, backend, top, flags, 4, status, first)
                data = dict(schema="kirimasim-formal/1", backend=backend, depth=4, top=top,
                            properties=props, status=status, assumptions=["as_initial_reset", "as_limit"])
                report = path / "report.json"
                report.write_text(json.dumps(data | {field: value}))
                self.assertEqual(run.inspect(*args).keys(), first.keys())
                for bad in (0, value - 1, value + 1, float(value)):
                    report.write_text(json.dumps(data | {field: bad}))
                    with self.assertRaises(ValueError):
                        run.inspect(*args)

    def test_replay_earlier_failure_even_on_exit_two(self):
        top, flags = run.PREFIX_CASES["prefix_stop3"]
        self.assertEqual(run.control_flags(flags), ("STOP_3",))
        status, first = run.reference(top, flags, 4)
        row = dict(backend="native", depth=4, expected=status, hits=first, replay=0)
        with tempfile.TemporaryDirectory() as tmp, patch("run.replay") as replay, \
                patch("run.inspect", return_value=dict.fromkeys(first)), \
                patch("run.subprocess.run", return_value=subprocess.CompletedProcess([], 2)):
            path = Path(tmp)
            (path / "design.sv").write_text(run.source_for(top, flags))
            run.execute(Namespace(native=path, sim=path), path, top, flags, row)
            self.assertEqual((row["passed"], row["replay"], row["exit_code"]), (True, 1, 2))
            self.assertEqual(replay.call_args.args[-2:], ("ap_data", flags))
