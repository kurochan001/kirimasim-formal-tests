# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Acceptance, order, flush and overconstraint boundaries for the data FIFO."""
import itertools
import unittest
from collections import Counter

import fifo_model as fifo
import oracle
import run


class DataQueue(unittest.TestCase):
    def setUp(self):
        self.empty = fifo.State(*([0] * 12))

    def test_empty_and_full_simultaneous_requests(self):
        both = (1, 1, 1, 1)
        one = ("ONE_SLOT",)
        single = fifo.step(one, 1, both, self.empty)
        self.assertEqual((single.items, single.valid, single.data), ((1,), 0, 0))
        out = fifo.step(one, 2, (1, 1, 1, 0), single)
        self.assertEqual((out.items, out.valid, out.data), ((), 1, 1))
        replaced = fifo.step(one + ("ACCEPT_REPLACE",), 2, (1, 1, 1, 0), single)
        self.assertEqual(replaced.items, (0,))
        self.assertEqual(fifo.violations(one, (1, 1, 1, 0), single, replaced), {"ap_count"})

    def test_order_hold_and_flush(self):
        state = self.empty
        for t, bit in enumerate((1, 0, 0), 1):
            state = fifo.step((), t, (1, 1, 0, bit), state)
        self.assertEqual(state.items, (1, 0, 0))
        for t, (push, pop, d, items, valid, data) in enumerate([
            (1, 1, 1, (0, 0), 1, 1),  # Full rejects the write.
            (0, 0, 0, (0, 0), 0, 1),  # Retain the previous output.
            (1, 1, 1, (0, 1), 1, 0),  # Space for both.
        ], 4):
            inputs = (1, push, pop, d)
            new = fifo.step((), t, inputs, state)
            self.assertEqual((new.items, new.valid, new.data), (items, valid, data))
            self.assertFalse(fifo.violations((), inputs, state, new))
            state = new
        flushed = fifo.step((), 7, (0, 1, 1, 1), state)
        self.assertEqual(flushed, self.empty._replace(flushed=1))

    def test_first_reset_erases_every_possible_initial_state(self):
        for state in itertools.product((0, 1), repeat=len(self.empty)):
            inputs = (0, 1, 1, 1)
            self.assertEqual(fifo.step(("IGNORE_FLUSH",), 0, inputs, state), self.empty)
            self.assertFalse(list(fifo.covers((), 0, inputs, state)))

    def test_storage_corruption(self):
        state = fifo.step((), 1, (1, 1, 0, 1), self.empty)
        two = fifo.step((), 2, (1, 1, 0, 0), state)
        read = fifo.step((), 3, (1, 0, 1, 0), two)
        for inputs, old, new, label in [
            ((1, 1, 0, 0), state, two._replace(d1=1), "ap_write"),
            ((1, 1, 0, 0), state, two._replace(d0=0), "ap_keep"),
            ((1, 0, 1, 0), two, read._replace(d0=1), "ap_shift"),
            ((1, 0, 1, 0), two, read._replace(valid=0), "ap_valid"),
            ((1, 0, 1, 0), two, read._replace(data=0), "ap_data"),
            ((1, 0, 0, 0), state, state._replace(data=1), "ap_hold"),
        ]:
            with self.subTest(label=label):
                self.assertEqual(fifo.violations((), inputs, old, new), {label})

    def test_first_failure_samples(self):
        for case, prop, sample in [
            ("queue1_full", "ap_count", 3), ("queue3_full", "ap_count", 5),
            ("queue1_flip", "ap_data", 3), ("queue3_flip", "ap_data", 3),
            ("queue1_reset", "ap_reset", 3), ("queue3_reset", "ap_reset", 3),
            ("queue3_order", "ap_data", 4),
        ]:
            design = fifo.CASES[case]
            with self.subTest(case=case):
                self.assertNotIn(prop, oracle.reference(*design, sample)[1])
                self.assertEqual(oracle.reference(*design, sample + 1)[1][prop], sample)

    def test_fourth_read_and_locked_reset(self):
        for slots, sample in [(1, 8), (3, 5)]:
            normal = fifo.CASES[f"queue{slots}_ok"]
            self.assertEqual(oracle.reference(*normal, sample)[0], "INCONCLUSIVE")
            verdict, hits = oracle.reference(*normal, sample + 1)
            self.assertEqual(verdict, "BOUNDED_SAFE")
            self.assertEqual(hits["cp_repeat"], sample)
            self.assertEqual(hits["cp_after"], 4)
            self.assertEqual(oracle.reference(*fifo.CASES[f"queue{slots}_locked"], 10),
                             ("INCONCLUSIVE", {}))

    def test_inventory(self):
        plan = run.matrix(False, fifo=True)
        self.assertEqual(len(set(plan)), 88)
        results = [oracle.reference(top, flags, d) for _, d, top, flags in plan]
        self.assertEqual(Counter(s for s, _ in results),
                         {"INCONCLUSIVE": 43, "FAILED": 39, "BOUNDED_SAFE": 6})
        self.assertEqual(sum(len(hits) for _, hits in results), 376)
