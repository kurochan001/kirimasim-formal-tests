# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The IC3 report, bit-level trace and RTL VCD have distinct responsibilities."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import audit_proofs
import induction
import machines
import proof_sweep
import run
import sweep


class CoverResults(unittest.TestCase):
    def setUp(self):
        top = proof_sweep.TOP
        names = ("as_initial_reset", *run.ASSERTS[top], *machines.GOALS)
        self.log = ["KF_ALL " + " ".join(f"{top}.{name}" for name in names), "KF_LEGAL 5"]
        props = [dict(name=f"{top}.{key}", kind="assert", status="unprocessed")
                 for key in run.ASSERTS[top]]
        for i, key in enumerate(machines.GOALS, 3):
            prop = dict(name=f"{top}.{key}", kind="cover", engine="informal-ic3", status="unreachable")
            suffix = ".cert.aig (invariant, for certifaiger)"
            if i == 3:
                prop.update(status="covered", depth=1)
                suffix = ".trace (trace, for aigsim)"
            self.log.append(f"informal: {top}.{key}: certificate: prop_{i}.btor2{suffix}")
            props.append(prop)
        self.raw = dict(schema="informal.shell/1", top=top, properties=props,
                        summary=dict(covered=1, unreachable=3, unprocessed=2, total=6))

    def test_model_numbers_and_inventory(self):
        shortest = {"cp_q0": 1}
        depths, required = proof_sweep.check_cover_report(self.raw, self.log, shortest)
        self.assertEqual(depths, shortest)
        self.assertEqual(required, {f"prop_{i}.btor2": i != 3 for i in range(3, 7)})
        for log in [self.log[:-1], self.log + [self.log[-1]],
                    [s.replace("prop_3", "prop_4") for s in self.log]]:
            with self.assertRaises(ValueError):
                proof_sweep.check_cover_report(self.raw, log, shortest)
        for index, key, value in [(0, "status", "proven"), (2, "depth", 0),
                                  (2, "depth", True), (2, "engine", "informal-bmc"),
                                  (3, "depth", 1), (4, "status", "undetermined")]:
            raw = copy.deepcopy(self.raw)
            raw["properties"][index][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                proof_sweep.check_cover_report(raw, self.log, shortest)

    def test_ic3_can_use_a_longer_bit_level_trace(self):
        spec = sweep.designs(1)[0]
        shortest = sweep.shortest_paths(spec)[1]
        self.assertEqual(shortest["cp_q3"], 2)
        with tempfile.TemporaryDirectory() as tmp, patch("run.witness") as witness:
            path = Path(tmp)
            (path / "cert").mkdir()
            (path / "work").mkdir()
            trace = path / "cert/prop_6.btor2.trace"
            trace.write_text("1\nb0\n0010000000\n000\n000\n010\n010\n.\n")
            wave = path / "work/split_fsm.cp_q3.vcd"
            comment = "$comment informal trace of split_fsm.cp_q3: 3 cycles $end"
            wave.write_text(comment)
            args = (path, spec, shortest, {"cp_q3": 3})
            self.assertEqual(proof_sweep.check_traces(*args), {"cp_q3": 2})
            self.assertEqual(witness.call_args.args[2]["sample"], 2)
            for bad in ("2 cycles", "5 cycles"):
                wave.write_text(comment.replace("3 cycles", bad))
                with self.assertRaisesRegex(ValueError, "RTL depth"):
                    proof_sweep.check_traces(*args)
            wave.write_text(comment)
            trace.write_text(trace.read_text().replace("000\n000\n", "000\n"))
            with self.assertRaisesRegex(ValueError, "bit-level"):
                proof_sweep.check_traces(*args)


class Archive(unittest.TestCase):
    def test_hash_coverage_and_settled_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            hashes = dict.fromkeys(("informal", "shell", *induction.TOOLS), "f" * 64)
            counts = dict(tables=1, covered=1, unreachable=3, longer_than_shortest=0, different_lengths=0)
            summary = dict(schema="kirimasim-formal-tests/ic3-covers/1", start=0, stop=1, next_index=1,
                           status="complete", engine="informal-ic3", counts=counts,
                           sources=dict.fromkeys(proof_sweep.SOURCES, "a" * 64),
                           programs_sha256=hashes | {"driver": induction.DRIVER_SHA256})
            meta = path / "summary.json"
            meta.write_text(json.dumps(summary))
            (path / "certificates").mkdir()
            archive = path / "certificates/00000.zip"
            with ZipFile(archive, "w") as bundle:
                bundle.writestr("design.sv", "stale source")
            row = dict(index=0, sha256=sweep.digest(archive))
            (path / "results.jsonl").write_text(json.dumps(row) + "\n")
            with self.assertRaisesRegex(ValueError, "wrong RTL"):
                audit_proofs.audit([path], 0, 1)
            with patch("audit_proofs.verify_bundle", return_value=counts):
                self.assertEqual(audit_proofs.audit([path], 0, 1)["counts"], counts)
                for driver in (induction.LEGACY_DRIVER_SHA256, "0" * 64):
                    meta.write_text(json.dumps(summary | {"programs_sha256": hashes | {"driver": driver}}))
                    if driver == induction.LEGACY_DRIVER_SHA256:
                        self.assertEqual(audit_proofs.audit([path], 0, 1)["counts"], counts)
                    else:
                        with self.assertRaisesRegex(ValueError, "fingerprint"):
                            audit_proofs.audit([path], 0, 1)
                before_burst = summary["sources"].copy()
                del before_burst["burst_model.py"]
                meta.write_text(json.dumps(summary | {"sources": before_burst}))
                self.assertEqual(audit_proofs.audit([path], 0, 1)["counts"], counts)
                del before_burst["lite_model.py"]
                meta.write_text(json.dumps(summary | {"sources": before_burst}))
                with self.assertRaisesRegex(ValueError, "fingerprint"):
                    audit_proofs.audit([path], 0, 1)
                meta.write_text(json.dumps(summary))
                for shards, stop in [([path], 2), ([path, path], 1)]:
                    with self.assertRaises(ValueError):
                        audit_proofs.audit(shards, 0, stop)
            archive.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "wrong archive"):
                audit_proofs.audit([path], 0, 1)
            meta.write_text(json.dumps(summary | {"status": "running"}))
            with self.assertRaisesRegex(ValueError, "unsettled"):
                audit_proofs.audit([path], 0, 1)
