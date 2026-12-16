# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Small hand-derived boundaries and adversarial vector evidence."""
import copy
import itertools
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import oracle
import run


class VectorOracle(unittest.TestCase):
    def test_inventory(self):
        plan = run.matrix(False, vectors=True)
        self.assertEqual(len(plan), 100)
        self.assertEqual(len(set(plan)), 100)
        outcomes = [oracle.reference(top, flags, d) for _, d, top, flags in plan]
        self.assertEqual(Counter(status for status, _ in outcomes),
                         {"BOUNDED_SAFE": 35, "FAILED": 33, "INCONCLUSIVE": 32})
        self.assertEqual(sum(len(hits) for _, hits in outcomes), 269)
        self.assertEqual(sum(k.startswith("ap_") for _, hits in outcomes for k in hits), 34)

    def test_fault_boundaries(self):
        for case, prop, first in [
            ("sign_zero", "ap_sign", 2), ("asc_reverse", "ap_copy", 2),
            ("patch_clear", "ap_low", 3), ("wide_truncate", "ap_inc", 3),
            ("add_xor", "ap_add", 2), ("count_sat", "ap_count", 5),
            ("count_hold", "ap_hold", 3), ("count_both", "ap_count", 5),
            ("count_both", "ap_hold", 3), ("fifo1_over", "ap_full", 3),
            ("fifo1_swap", "ap_both", 3), ("fifo3_over", "ap_full", 5),
            ("fifo3_swap", "ap_both", 5),
        ]:
            design = oracle.VECTOR_CASES[case]
            with self.subTest(case=case, prop=prop):
                self.assertNotIn(prop, oracle.reference(*design, first)[1])
                status, hits = oracle.reference(*design, first + 1)
                self.assertEqual((status, hits[prop]), ("FAILED", first))

    def test_wide_boundary_and_arbitrary_initial_state(self):
        low = 0xffff_ffff_ffff_ffff
        for initial in (0, 1, low, low + 1, (1 << 65) - 1):
            for load, inc in itertools.product((0, 1), repeat=2):
                inputs = (0, load, inc)
                self.assertEqual(oracle.step("wide65", (), 0, inputs, (initial,)), (0,))
                self.assertFalse(list(oracle.covers("wide65", 0, inputs, (initial,))))
        self.assertEqual(oracle.step("wide65", (), 1, (1, 1, 1), (0,)), (low,))
        self.assertEqual(oracle.step("wide65", (), 2, (1, 0, 1), (low,)), (1 << 64,))
        self.assertEqual(oracle.reference("wide65", (), 4),
                         ("BOUNDED_SAFE", {"cp_low": 2, "cp_carry": 3}))

    def test_sign_and_packed_direction(self):
        for value, extended in enumerate((0, 1, 6, 7)):
            self.assertEqual(oracle.step("sign_extend", (), 1, (1, value), (0,)), (extended,))
        self.assertNotIn("cp_negative", oracle.reference("sign_extend", ("ZERO_EXTEND",), 5)[1])
        self.assertEqual(oracle.port_type("asc2", "d"), (0, 1, False))
        self.assertEqual(oracle.step("asc2", ("REVERSE",), 1, (1, 2), (0,)), (1,))

    def test_half_writes_preserve_other_half(self):
        for old, value, high in itertools.product(range(16), range(4), range(2)):
            new, = oracle.step("patch4", (), 1, (1, high, value), (old,))
            self.assertEqual((new >> (2 * high)) & 3, value)
            self.assertEqual((new >> (2 * (1-high))) & 3, (old >> (2 * (1-high))) & 3)

    def test_counter_wrap_and_flush(self):
        self.assertEqual(oracle.reference("counter2", (), 4),
                         ("INCONCLUSIVE", {"cp_hold": 3, "cp_flush": 2}))
        self.assertEqual(oracle.reference("counter2", (), 5),
                         ("BOUNDED_SAFE", {"cp_hold": 3, "cp_flush": 2, "cp_wrap": 4}))
        for count in range(4):
            self.assertEqual(oracle.step("counter2", (), 5, (0, 1), (count,)), (0,))
            self.assertEqual(oracle.step("counter2", (), 5, (1, 0), (count,)), (count,))
            self.assertEqual(oracle.step("counter2", (), 5, (1, 1), (count,)), ((1, 2, 3, 0)[count],))

    def test_add_truth_table(self):
        table = ((0, 1, 2, 3), (1, 2, 3, 0), (2, 3, 0, 1), (3, 0, 1, 2))
        for a, b in itertools.product(range(4), repeat=2):
            self.assertEqual(oracle.step("add2", (), 1, (1, a, b), (3,)), (table[a][b],))
            self.assertEqual(oracle.step("add2", (), 1, (0, a, b), (3,)), (0,))

    def test_fifo_as_a_queue(self):
        for limit in (1, 3):
            flags = oracle.control_flags(oracle.VECTOR_CASES[f"fifo{limit}_over"][1])
            self.assertEqual(flags, ("ONE_SLOT",) if limit == 1 else ())
            for used in range(limit + 1):
                for inputs in itertools.product((0, 1), repeat=3):
                    rst_n, push, pop = inputs
                    queue = [0] * used
                    if pop and queue:
                        queue.pop(0)
                    if push and len(queue) < limit:
                        queue.append(1)
                    if not rst_n:
                        queue.clear()
                    observed = oracle.step("occupancy", flags, 5, inputs, (used,))
                    self.assertEqual(observed, (len(queue),))
                    self.assertFalse(oracle.violations("occupancy", inputs, (used,), observed, flags))
                    for bad in set(range(4)) - {len(queue)}:
                        self.assertTrue(oracle.violations("occupancy", inputs, (used,), (bad,), flags))


VCD = """$comment informal trace of add2.cp_order: 2 cycles $end
$timescale 1ns $end
$scope module add2 $end
$var wire 1 ! clk $end
$var reg 1 " rst_n $end
$var reg 2 # a [1:0] $end
$var reg 2 $ b [1:0] $end
$var reg 2 % sum [1:0] $end
$upscope $end
$enddefinitions $end
#0
$dumpvars
1!
0"
b00 #
b00 $
b11 %
$end
#5
0!
#10
1!
1"
b01 #
b10 $
b00 %
#15
0!
#20
"""


class VectorEvidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        path = "work/add2.cp_order.vcd"
        self.vcd = self.folder / path
        self.vcd.parent.mkdir()
        self.prop = dict(id="cp_order", kind="cover", sample=1, vcd=path)

    def read(self, data):
        self.vcd.write_text(data)
        return run.witness(self.folder, "informal", self.prop, "add2", ())

    def test_asymmetric_words_and_corruption(self):
        self.assertEqual(self.read(VCD), [(0, 0, 0, 3), (1, 1, 2, 0)])
        for before, after in [
            ("[1:0]", "[0:1]"), ("[1:0]", "[2:1]"), ("2 # a", "3 # a"),
            ("b01 #", "b1 #"), ("b01 #", "b001 #"), ("b01 #", "b10 #"),
            ("b01 #", "b0x #"), ("b01 #", "bz1 #"), ("b01 #", "1#"),
            ("b00 %", "b01 %"), ("b11 %", ""), ("b01 #", "b00 #\nb01 #"),
            ("cp_order", "cp_wrap"), ("#5\n0!", "#5"), ("#10\n1!", "#10\n0!"),
            ("#15", "#15\nb11 %"), ("#20", "#20\nb11 %"), ("$enddefinitions $end", ""),
        ]:
            with self.subTest(change=(before, after)), self.assertRaises(ValueError):
                self.read(VCD.replace(before, after))

    def test_native_types_and_wide_bit_preservation(self):
        def table(top):
            result = {}
            for field in run.FIELDS[top]:
                left, right, signed = oracle.port_type(top, field)
                result[field] = dict(width=oracle.width(top, field), left=left, right=right, signed=signed)
            return result

        for top in ("sign_extend", "asc2"):
            meta = table(top)
            run.native_signals(top, meta)
            meta["d"].update(left=1, right=0, signed=False)
            with self.assertRaises(ValueError):
                run.native_signals(top, meta)
        frame = dict(rst_n=1, load=0, inc=0, q="1" + "0" * 64)
        rows = run.native_rows("wide65", [frame], table("wide65"))
        self.assertEqual(rows[0]["q"], 2**64)
        for q in (frame["q"][1:], 2**64, "x" + "0"*64):
            with self.assertRaises(ValueError):
                run.native_rows("wide65", [dict(frame, q=q)], table("wide65"))

    def test_native_contract_example_and_corruption(self):
        doc = (run.ROOT / "docs/spec-0.3.ja.md").read_text()
        example = json.loads(doc.split("```json")[1].split("```")[0])
        prop = example["properties"][0]
        signals = example["signals"]
        self.assertEqual(run.witness(None, "native", prop, "counter2", (), signals),
                         [(0, 0, 3), (1, 1, 0), (1, 1, 1), (1, 0, 2)])
        for value in (2, "2", "0", "010", "01", "x0", "0Z", None, True):
            bad = copy.deepcopy(prop)
            bad["trace"][-1]["count"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                run.witness(None, "native", bad, "counter2", (), signals)
        for key, value in (("left", 0), ("right", 1), ("width", 2.0), ("signed", 0), ("signed", True)):
            bad = copy.deepcopy(signals)
            bad["count"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                run.witness(None, "native", prop, "counter2", (), bad)
        for table in (None, {}, dict(signals, at_start=signals["en"])):
            with self.assertRaises(ValueError):
                run.witness(None, "native", prop, "counter2", (), table)

    def test_rejection_is_not_a_bounded_verdict(self):
        log = self.folder / "native.log"
        expected = "invalid or unsupported: expected scalar: count\n"
        log.write_text(expected)
        run.check_rejection("counter2", self.folder, log, 2)
        for code, message in [(0, expected), (3, expected), (2, "INCONSISTENT"),
                              (2, "parse error"), (2, expected.replace("count", "rst_n"))]:
            log.write_text(message)
            with self.assertRaises(ValueError):
                run.check_rejection("counter2", self.folder, log, code)
        log.write_text(expected)
        (self.folder / "report.json").write_text("{}")
        with self.assertRaises(ValueError):
            run.check_rejection("counter2", self.folder, log, 2)
