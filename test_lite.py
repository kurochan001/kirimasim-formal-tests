# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Hand-timed transactions for the reduced independent-channel bus."""
import unittest

import lite_model as lite
import run


def request(**signals):
    assert signals.keys() <= set(lite.INPUTS)
    values = {"rst_n": 1, **signals}
    return tuple(values.get(port, 0) for port in lite.INPUTS)


class Transactions(unittest.TestCase):
    def drive(self, state, flags=(), **signals):
        inputs = request(**signals)
        new = lite.step(flags, inputs, state)
        self.assertFalse(lite.violations(flags, inputs, state, new))
        return new

    def test_write_order_and_blocking(self):
        for delay in (0, 2):
            flags = ("DELAY2",) if delay else ()
            address = dict(aw=1)
            data = dict(w=1, wd=1, strobe=1)
            for sequence in ((address, data), (data, address), (data | address,)):
                with self.subTest(delay=delay, sequence=sequence):
                    state = lite.RESET
                    for part in sequence:
                        state = self.drive(state, flags, **part)
                        self.assertEqual((state.stored, state.bvalid), (0, 0))
                    for _ in range(delay):
                        state = self.drive(state, flags, bready=1)
                        self.assertEqual((state.stored, state.bvalid), (0, 0))
                    state = self.drive(state, flags, bready=1)
                    self.assertEqual((state.stored, state.bvalid), (1, 1))
                    for _ in range(3):
                        state = self.drive(state, flags, aw=1, w=1)
                        self.assertEqual((state.have_a, state.have_w, state.bvalid), (0, 0, 1))
                    state = self.drive(state, flags, aw=1, w=1, bready=1)
                    self.assertEqual((state.have_a, state.have_w, state.bvalid), (0, 0, 0))

    def test_simultaneous_read_captures_old_value(self):
        for delay in (0, 2):
            flags = ("DELAY2",) if delay else ()
            state = self.drive(lite.RESET, flags, aw=1, w=1, wd=1, strobe=1)
            for _ in range(delay):
                state = self.drive(state, flags)
            state = self.drive(state, flags, ar=1)
            self.assertEqual((state.stored, state.rdata, state.pending), (1, 0, 1))
            for _ in range(delay):
                state = self.drive(state, flags)
                self.assertFalse(state.rvalid)
            state = self.drive(state, flags, bready=1)
            self.assertEqual((state.rvalid, state.rdata, state.bvalid), (1, 0, 0))
            # Issue another write while the read is stalled. Its strobe is zero.
            state = self.drive(state, flags, aw=1, w=1, ar=1)
            for _ in range(delay + 1):
                state = self.drive(state, flags, ar=1)
                self.assertEqual((state.rvalid, state.rdata, state.stored), (1, 0, 1))
            self.assertTrue(state.bvalid)
            self.assertEqual(self.drive(state, flags, rst_n=0), lite.RESET)

    def test_half_write_reset_discards_payload(self):
        state = self.drive(lite.RESET, w=1, wd=1, strobe=1)
        state = self.drive(state, rst_n=0, aw=1)
        self.assertEqual(state, lite.RESET)
        state = self.drive(state, aw=1)
        self.assertEqual(self.drive(state), lite.RESET._replace(have_a=1))

    def test_first_possible_fault_and_delay_configuration(self):
        expected = run.expectations(run.matrix("bus"))
        for delay in (0, 2):
            prefix = f"lite{delay}_"
            self.assertEqual(expected[prefix + "locked", 12], ("INCONCLUSIVE", {}))
            status, hits = expected[prefix + "ok", 12]
            self.assertEqual(status, "BOUNDED_SAFE")
            self.assertEqual(set(hits), set(lite.COVERS))
            self.assertEqual(hits["cp_b_wait"], 3 + delay)
            self.assertEqual(hits["cp_conflict"], 2 + delay)
            for suffix, label, sample in [("live", "ap_write", 3), ("mask", "ap_keep", 3),
                                          ("bypass", "ap_snapshot", 3), ("drop", "ap_bvalid", 4),
                                          ("unstable", "ap_stable", 4)]:
                case, t = prefix + suffix, sample + delay
                self.assertNotIn(label, expected[case, t][1])
                self.assertEqual(expected[case, t + 1][1][label], t)
                self.assertEqual(run.control_flags(lite.CASES[case][1]), lite.CASES[prefix + "ok"][1])
