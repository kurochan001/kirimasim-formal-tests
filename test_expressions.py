# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Values worked out by hand from the size and sign rules, and the shape of the operator suite."""
import hashlib
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import expressions as ex
import oracle
import run
from expressions import Expr, const, leaf

A, B, SA, SB = map(leaf, ex.LEAVES)


def add(x, y):
    return Expr("binary", "+", (x, y))


def cast(op, x):
    return Expr("cast", op, (x,))


class Evaluation(unittest.TestCase):
    def expect(self, rows):
        for e, a, b, bits in rows:
            with self.subTest(expression=str(e), a=a, b=b):
                self.assertEqual(format(ex.assigned(e, a, b), "04b"), bits)

    def test_width_comes_from_the_context(self):
        total = add(A, B)
        self.expect([(total, 7, 3, "1010"), (Expr("concat", "{}", (total,)), 7, 3, "0010"),
                     (cast("3'", total), 7, 3, "0010"), (cast("5'", total), 7, 3, "1010"),
                     # The limit widens the sum on the left of the comparison.
                     (Expr("compare", ">", (total, const(3, 6))), 7, 3, "0000"),
                     (Expr("compare", ">", (total, const(4, 6))), 7, 3, "0001"),
                     (Expr("unary", "~", (B,)), 0, 1, "1110"), (Expr("unary", "-", (B,)), 0, 1, "1111")])

    def test_one_unsigned_operand_makes_the_expression_unsigned(self):
        some = Expr("reduce", "|", (B,))
        self.expect([(SA, 4, 0, "1100"), (A, 4, 0, "0100"),
                     (add(SA, SB), 4, 3, "1011"), (add(SA, B), 4, 3, "0111"), (add(A, SB), 4, 3, "0111"),
                     (Expr("compare", "<", (SA, SB)), 4, 3, "0001"), (Expr("compare", "<", (SA, B)), 4, 3, "0000"),
                     # The branch that is not taken still decides the sign.
                     (Expr("cond", "?:", (some, SA, SB)), 4, 1, "1100"),
                     (Expr("cond", "?:", (some, SA, B)), 4, 1, "0100"),
                     (Expr("concat", "{}", (SA,)), 4, 0, "0100"), (cast("$unsigned", SA), 4, 0, "0100"),
                     (cast("$signed", A), 4, 0, "1100"), (cast("byte'", A), 4, 0, "0100"),
                     (cast("byte'", SA), 4, 0, "1100")])

    def test_shifts(self):
        one = const(2, 1)
        self.expect([(Expr("shift", ">>>", (SA, one)), 4, 0, "1110"), (Expr("shift", ">>", (SA, one)), 4, 0, "0110"),
                     (Expr("shift", ">>>", (A, one)), 4, 0, "0010"),
                     (add(Expr("shift", ">>>", (SA, one)), B), 4, 0, "0010"),
                     (add(Expr("shift", ">>>", (SA, one)), SB), 4, 0, "1110"),
                     # A signed amount of -1 is read as 3.
                     (Expr("shift", "<<", (A, SB)), 1, 3, "1000"), (Expr("shift", "<<<", (SA, one)), 4, 0, "1000")])

    def test_division_truncates_toward_zero(self):
        two = const(3, 2, True)
        self.expect([(Expr("binary", "/", (SA, two)), 5, 0, "1111"), (Expr("binary", "%", (SA, two)), 5, 0, "1111"),
                     (Expr("binary", "/", (SA, const(3, 2))), 5, 0, "0010"),
                     (ex.divide("/", A, B), 7, 2, "0010"), (ex.divide("%", A, B), 7, 2, "0001")])
        with self.assertRaises(ZeroDivisionError):
            ex.assigned(Expr("binary", "/", (A, B)), 1, 0)

    def test_reductions_and_logic(self):
        for op, bits in (("&", "00000001"), ("|", "01111111"), ("^", "01101001"), ("~&", "11111110"),
                         ("~|", "10000000"), ("~^", "10010110"), ("!", "10000000")):
            for a, bit in enumerate(bits):
                self.expect([(Expr("reduce", op, (A,)), a, 0, "000" + bit)])
        # 2 is true even though its lowest bit is 0.
        self.expect([(Expr("logic", "&&", (A, B)), 2, 2, "0001"), (Expr("binary", "&", (A, B)), 5, 2, "0000"),
                     (Expr("logic", "&&", (A, B)), 5, 2, "0001"), (Expr("logic", "||", (A, B)), 0, 2, "0001")])
        self.expect([(Expr("concat", "{}", (B, A)), 2, 3, "1010"), (Expr("repeat", "2", (B,)), 0, 1, "0101"),
                     (Expr("binary", "~^", (A, B)), 5, 1, "1011")])


class OperatorSuite(unittest.TestCase):
    def setUp(self):
        self.plan = run.matrix("operators")
        self.controls = {name: flags for name, (_, flags) in ex.CASES.items() if flags.fault is None}

    def test_inventory(self):
        expected = run.expectations(self.plan)
        self.assertEqual(len(self.plan), 148)
        self.assertEqual(Counter(status for status, _ in expected.values()), {"BOUNDED_SAFE": 74, "FAILED": 74})
        refused = [name for name, _, top, flags in self.plan if run.rejects("operators", "native", top, flags)]
        pairs = ["div", "mod", *(f"mixx{i:02}" for i in (0, 1, 2, 3, 4, 7, 8, 9, 10))]
        self.assertCountEqual(refused, [name + suffix for name in pairs for suffix in ("_ok", "_bug")])
        self.assertEqual(sum(run.rejects("operators", "native", top, flags, legacy_native=True)
                             for *_, top, flags in self.plan), 40)
        self.assertFalse(any(run.rejects("operators", "informal", top, flags) for *_, top, flags in self.plan))

    def test_divisor_must_be_a_constant_expression(self):
        for op in ("/", "%"):
            constant = ex.divide(op, A, const(3, 2))
            variable = ex.divide(op, const(3, 2), A)
            self.assertFalse(ex.variable_divisor(add(B, constant)))
            self.assertTrue(ex.variable_divisor(add(B, variable)))

    def test_random_designs_do_not_depend_on_the_python_version(self):
        text = "".join(ex.source(flags) for _, flags in ex.CASES.values())
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest()[:16], "cfbe0d9d9d8d33f0")

    def test_controls_use_every_operator(self):
        used = {op for flags in self.controls.values() for e in flags.specs for op in ex.operators(e)}
        listed = {*ex.LEAVES, *ex.ARITHMETIC, *ex.COMPARE, *ex.SHIFTS, *ex.REDUCE, "/", "%", "~", "&&", "||",
                  "?:", "{}", "2", "$signed", "$unsigned", "2'", "3'", "5'", "byte'"}
        self.assertLessEqual(listed, used)

    def test_each_mistake_breaks_only_its_own_lane(self):
        for name, (_, flags) in ex.CASES.items():
            status, first = oracle.reference("expr", flags, 3)
            broken = {key for key in first if key.startswith("ap_")}
            with self.subTest(case=name):
                self.assertEqual(set(first.values()), {2})
                if flags.fault is None:
                    self.assertFalse(broken)
                    self.assertEqual(first, dict.fromkeys(ex.COVERS, 2))
                else:
                    self.assertEqual(broken, {f"ap_{ex.LANES[flags.fault[0]]}"})
                    self.assertEqual(oracle.control_flags(flags), self.controls[name.replace("_bug", "_ok")])

    def test_checks_use_only_equality_and_logic(self):
        for flags in self.controls.values():
            checks = ex.source(flags).split("as_initial_reset", 1)[1]
            for text in re.findall(r"@\(posedge clk\)(.*?)\);", checks, re.S):
                plain = re.sub(r"\|=>|==|&&|\|\||\$past|![a-z_]+|\d'd\d+|\w+|[()\s]", "", text)
                self.assertEqual(plain, "")

    def test_rejection_needs_one_diagnostic_and_no_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, log = Path(tmp), Path(tmp) / "native.log"
            diagnostic = "invalid or unsupported: expected a constant divisor other than 0 (a b/design.sv:17:19)\n"
            log.write_text(diagnostic)
            run.check_rejection("expr", folder, log, 2)
            with self.assertRaises(ValueError):
                run.check_rejection("expr", folder, log, 0)
            for text in ("", "segmentation fault\n", "invalid or unsupported: unsupported binary operation\n",
                         diagnostic.replace("design.sv", "other.sv"), diagnostic * 2):
                log.write_text(text)
                with self.subTest(text=text), self.assertRaises(ValueError):
                    run.check_rejection("expr", folder, log, 2)
            log.write_text(diagnostic)
            (folder / "report.json").write_text("{}")
            with self.assertRaises(ValueError):
                run.check_rejection("expr", folder, log, 2)


if __name__ == "__main__":
    unittest.main()
