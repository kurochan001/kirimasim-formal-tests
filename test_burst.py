# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Hand-timed read bursts with distinct IDs, stalls and synchronous reset."""
import unittest

import burst_model as burst
import run


class Burst(unittest.TestCase):
    def drive(self, old, *, ar=0, tag=0, pair=0, ready=0, rst_n=1):
        inputs = (rst_n, ar, tag, pair, ready)
        new = burst.step((), inputs, old)
        self.assertFalse(burst.violations((), inputs, old, new))
        return new

    def test_two_long_reads_and_stalls(self):
        first = self.drive(burst.RESET, ar=1, tag=1, pair=1)
        self.assertEqual(first, (1, 1, 0, 0, 0, 0))
        both = self.drive(first, ar=1, pair=1)
        self.assertEqual(both, (1, 1, 0, 1, 0, 0))
        self.assertEqual(self.drive(both, ar=1, tag=1), both)
        last = self.drive(both, ready=1)
        self.assertEqual(last, (1, 1, 1, 1, 0, 0))
        self.assertEqual(self.drive(last), last)
        # A full queue cannot accept a third request on the retirement edge.
        second = self.drive(last, ready=1, ar=1, tag=1)
        self.assertEqual(second, (1, 0, 0, 0, 0, 0))
        end = self.drive(second, ready=1)
        self.assertEqual(end, (1, 0, 1, 0, 0, 0))
        self.assertEqual(self.drive(end, ready=1), burst.RESET)
        self.assertEqual(self.drive(both, rst_n=0, ar=1, ready=1), burst.RESET)

    def test_request_arrives_on_each_beat(self):
        for pair in (0, 1):
            first = self.drive(burst.RESET, ar=1, pair=pair)
            after = self.drive(first, ar=1, tag=1, pair=1, ready=1)
            if pair:
                self.assertEqual(after, (1, 0, 1, 1, 1, 0))
                after = self.drive(after, ready=1)
            self.assertEqual(after, (1, 1, 0, 0, 0, 0))

    def test_property_boundaries(self):
        expected = run.expectations(run.matrix("burst"))
        self.assertEqual(expected["burst_ok", 4], ("BOUNDED_SAFE", dict(
            cp_first=2, cp_wait_last=2, cp_two=3, cp_full=3, cp_turn=2,
            cp_promote=3, cp_overlap=2, cp_reset_two=3)))
        self.assertEqual(expected["burst_ok", 3][0], "INCONCLUSIVE")
        self.assertEqual(expected["burst_locked", 12], ("INCONCLUSIVE", {}))
        for case, sample, labels in [
            ("burst_last", 2, {"ap_accept"}), ("burst_wait", 3, {"ap_wait"}),
            ("burst_order", 4, {"ap_promote"}), ("burst_overwrite", 4, {"ap_retain"}),
            ("burst_loss", 3, {"ap_count", "ap_enqueue"}),
        ]:
            with self.subTest(case=case):
                self.assertNotEqual(expected[case, sample][0], "FAILED")
                status, hits = expected[case, sample + 1]
                self.assertEqual(status, "FAILED")
                self.assertEqual({k: v for k, v in hits.items() if k in burst.ASSERTS},
                                 dict.fromkeys(labels, sample))

    def test_first_edge_cannot_cover_uninitialized_entries(self):
        arbitrary = (1, 1, 1, 1, 1, 1)
        reset = (0, 1, 1, 1, 1)
        for _, flags in burst.CASES.values():
            self.assertEqual(burst.step(flags, reset, arbitrary), burst.RESET)
            self.assertFalse(list(burst.covers(flags, 0, reset, arbitrary)))
            self.assertEqual(list(burst.covers(flags, 1, reset, arbitrary)), ["cp_reset_two"])
