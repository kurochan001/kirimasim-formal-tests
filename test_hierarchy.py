# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""A leaf label alone must never identify a property in a repeated module."""
import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import hierarchy
import run
from oracle import reference


class Instances(unittest.TestCase):
    def test_instance_boundaries(self):
        for case, flags in hierarchy.CASES.items():
            with self.subTest(case=case):
                self.assertEqual(reference("branches", flags, 2), ("INCONCLUSIVE", {}))
                verdict, hits = reference("branches", flags, 3)
                self.assertEqual(verdict, "FAILED" if flags else "BOUNDED_SAFE")
                expected = {"cp_both": 2, "left.cp_high": 2, "right.cp_high": 2}
                if case in ("left", "both"):
                    expected["left.ap_sample"] = 2
                if case in ("right", "both"):
                    expected["right.ap_sample"] = 2
                self.assertEqual(hits, expected)

    def test_inventory(self):
        log = """KF_ASSERT branches.ap_reset branches.left.ap_sample branches.right.ap_sample
KF_ASSUME branches.as_initial_reset
KF_COVER branches.cp_both branches.left.cp_high branches.right.cp_high
KF_ALL branches.as_initial_reset branches.ap_reset branches.cp_both branches.left.ap_sample branches.left.cp_high branches.right.ap_sample branches.right.cp_high
KF_LEGAL 2"""
        hierarchy.check_inventory(log, (), 3)
        for bad in (log.replace("left.", "right."), log.replace("left.", ""), log + "\nKF_LEGAL 2",
                    log.replace("KF_LEGAL 2", "KF_LEGAL 1"), log.replace("branches.", "")):
            with self.assertRaises(ValueError):
                hierarchy.check_inventory(bad, (), 3)

    def test_same_source_location_requires_instance(self):
        source = "ap_sample: assert property (p);"
        frames = [(0, 0, 0, 0, 0), (1, 0, 0, 0, 0), (1, 1, 1, 0, 1)]
        diagnostic = "kirimasim: info: kirimasim 0.7.4\ndut.sv:1: error: Assertion failed [tb.dut.right @ 25000ps]"
        run.check_failures(diagnostic, source, "branches", frames, "right.ap_sample")
        for suffix in ("", ".left", ".other.right"):
            with self.assertRaises(ValueError):
                run.check_failures(diagnostic.replace(".right", suffix), source, "branches",
                                   frames, "right.ap_sample")

    def test_labelled_scope_requires_the_right_instance_line_and_release(self):
        source = "ap_sample: assert property (p);\nap_other: assert property (q);"
        frames = [(0, 0, 0, 0, 0), (1, 0, 0, 0, 0), (1, 1, 1, 0, 1)]
        banner = "kirimasim: info: kirimasim 0.7.5 (commit 632a8c0b9fe9)\n"
        line = "dut.sv:1: error: Assertion failed [tb.dut.right.ap_sample @ 25000ps]"
        args = (source, "branches", frames, "right.ap_sample")
        for version in ("0.7.5", "0.7.10-dev", "1.0.0"):
            run.check_failures(banner.replace("0.7.5", version) + line, *args)
        for bad in (line, banner + banner + line, banner.replace("0.7.5", "unknown") + line,
                    banner.replace("0.7.5", "0.7.4") + line, banner + line.replace(":1:", ":2:"),
                    banner + line.replace(".right", ".left"), banner + line.replace(".ap_sample", ""),
                    banner + line.replace(".right", ""), banner + line.replace("right", "right.ap_sample")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                run.check_failures(bad, *args)

    def test_raw_does_not_accept_swapped_or_duplicated_paths(self):
        hits = dict.fromkeys(("cp_both", "left.cp_high", "right.cp_high", "right.ap_sample"), 2)
        props = []
        for kind, keys in [("assert", ("ap_reset", "left.ap_sample", "right.ap_sample")),
                           ("cover", ("cp_both", "left.cp_high", "right.cp_high"))]:
            for key in keys:
                status = "covered" if kind == "cover" else ("cex" if key in hits else "bounded_proven")
                props.append(dict(name="branches." + key, kind=kind, engine="informal-bmc",
                                  depth=hits.get(key, 4), status=status))
        raw = dict(top="branches", schema="informal.shell/1", properties=props,
                   summary=dict(total=6, covered=3, cex=1, bounded_proven=2))
        hierarchy.check_raw(raw, 5, hits)
        for field, value in (("name", "branches.left.ap_sample"), ("name", "branches.ap_sample"),
                             ("depth", 3), ("engine", "other"), ("status", "bounded_proven")):
            bad = copy.deepcopy(raw)
            bad["properties"][2][field] = value
            with self.assertRaises(ValueError):
                hierarchy.check_raw(bad, 5, hits)
        props[1]["name"], props[2]["name"] = props[2]["name"], props[1]["name"]
        with self.assertRaises(ValueError):
            hierarchy.check_raw(raw, 5, hits)

    def test_native_report_must_name_the_failing_instance(self):
        flags = hierarchy.CASES["left"]
        status, hits = reference("branches", flags, 3)
        # a=0 and b=1 after reset. The inverted left output and the correct right output are both 1.
        rows = [dict(zip(run.FIELDS["branches"], row))
                for row in ((0, 0, 0, 0, 0), (1, 0, 1, 0, 0), (1, 0, 0, 1, 1))]
        props = []
        for kind, keys in (("assert", run.ASSERTS["branches"]), ("cover", run.COVERS["branches"])):
            for key in keys:
                prop = dict(id=key, kind=kind, status="BOUNDED_SAFE")
                if key in hits:
                    prop.update(status="FAILED" if kind == "assert" else "COVERED", sample=2, trace=rows)
                props.append(prop)
        report = dict(schema="kirimasim-formal/1", backend="native", top="branches", depth=3,
                      status=status, assumptions=["as_initial_reset"], properties=props)
        with TemporaryDirectory() as tmp:
            def inspect(names=None):
                data = copy.deepcopy(report)
                for prop in data["properties"]:
                    prop["id"] = (names or {}).get(prop["id"], prop["id"])
                (Path(tmp) / "report.json").write_text(json.dumps(data))
                return run.inspect(Path(tmp), "native", "branches", flags, 3, status, hits)

            self.assertEqual(set(inspect()), set(hits))
            left, right = "left.ap_sample", "right.ap_sample"
            for names in ({left: right, right: left}, {left: "ap_sample"}, {left: right},
                          {left: "branches." + left}):
                with self.subTest(names=names), self.assertRaises(ValueError):
                    inspect(names)

    def test_wrong_waveform_label(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "witness.vcd"
            path.write_text("$comment informal trace of branches.left.ap_sample: 3 cycles $end\n"
                            "$timescale 1ns $end\n$enddefinitions $end\n")
            with self.assertRaisesRegex(ValueError, "identity"):
                run.vcd_rows(path, "branches", 3, "right.ap_sample")
