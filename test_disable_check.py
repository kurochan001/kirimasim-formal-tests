# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check fixed-length rewrites independently of the fork and the chosen waveforms."""
import unittest
from collections import Counter
from itertools import product
from unittest.mock import patch

import disable_check as dc
import properties as pr
from property_model import decisions, span

FORMS = {"seq", "seq_gap2", "then_seq", "then_three", "if_else", "if_range", "first_match"}


def event(form, wave, hit):
    """Only the attempt starting at sample zero. All suffixes are tested independently."""
    return next((t for start, t, value in decisions(form, wave, pr.CANCEL) if not start and value == hit), None)


class DisableCheck(unittest.TestCase):
    def test_classification(self):
        cases = pr.catalog()
        changes = [dict(case=case, **item) for case, (_, flags) in cases.items() for item in dc.differences(flags)]
        self.assertEqual(len({item["case"] for item in changes}), 42)
        self.assertEqual(Counter(f"{it['reason']}_{it['kind']}" for it in changes),
                         dict(late_assert=43, late_cover=50, horizon_assert=27, horizon_cover=3,
                              disable_assert=7, disable_cover=3))
        lost = [item for item in changes if item["reason"] == "disable"]
        self.assertEqual({cases[it["case"]][1].form for it in lost}, FORMS)
        for it in lost:
            reset = cases[it["case"]][1].reset
            self.assertLess(it["end"], pr.DEPTH)
            self.assertNotIn("0", reset[it["start"]:it["sample"] + 1])
            self.assertIn("0", reset[it["sample"] + 1:it["end"] + 1])

    def test_equivalence_on_every_binary_attempt_and_prefix(self):
        samples = [dict(zip(("a", "b", "c", "rst_n"), values)) for values in product(range(2), repeat=4)]
        for name in sorted(FORMS):
            pieces = dc.split(name)
            for hit, original in enumerate((pr.FORMS[name], pr.goal(name))):
                parts = {pair[hit] for pair in pieces}
                if parts == {original}:
                    continue
                self.assertEqual(max(map(span, parts)), span(original))
                for size in range(1, span(original) + 2):
                    for wave in product(samples, repeat=size):
                        expected = event(original, wave, hit)
                        actual = min((t for form in parts if (t := event(form, wave, hit)) is not None), default=None)
                        if expected != actual:
                            self.fail(f"{original}, {wave}: expected {expected}, got {actual}")

    def test_rewritten_stimulus_and_first_observations(self):
        count = 0
        for _, flags in pr.catalog().values():
            if flags.form not in FORMS or not flags.disable:
                continue
            hits = {}
            for parts in dc.split(flags.form):
                count += 1
                probe = flags._replace(replacement=parts)
                self.assertEqual(pr.source(probe).split("  ap_0:")[0], pr.source(flags).split("  ap_0:")[0])
                self.assertEqual(pr.source(probe).count("disable iff (!rst_n)"), 8)
                self.assertEqual(pr.reference(probe, 7), pr.reference(probe._replace(late=True), 7))
                for key, t in pr.reference(probe, 7)[1].items():
                    hits[key] = min(t, hits.get(key, t))
            self.assertEqual(hits, pr.reference(flags, 7)[1])
        self.assertEqual(count, 30)

    def test_bad_original_evidence_stops_probes(self):
        with patch("audit_results.audit", side_effect=ValueError("bad original")), patch("disable_check.probe") as probe:
            with self.assertRaisesRegex(ValueError, "bad original"):
                dc.verify(None, None)
            probe.assert_not_called()
