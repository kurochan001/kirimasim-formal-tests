# Compare operators, widths and signedness

[日本語](operators.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

In SystemVerilog the value of a subexpression depends on the width and signedness of what surrounds it. A checker that gets one of these rules wrong can report a violation in a correct design or miss a real one. This suite tries small expressions for each operator, plus random combinations, on all 32 input values.

```bash
export INFORMAL=/path/to/kirimasim-formal NATIVE=/path/to/kirimasim-formal-native KIRIMASIM=/path/to/kirimasim
python3 run.py --operators --plan
./check.sh --operators runs/operators-01
python3 audit_results.py operators runs/operators-01
```

Keep upstream `informal` beside `INFORMAL`. `./check.sh --all` includes this suite.

## A neighbor's signedness changes the result

`sa` has three bits, `sb` has two, and both are signed. `b` reads the same bits as `sb` without a sign. The arithmetic shift `>>>` copies the sign bit, but a single unsigned operand makes the whole expression unsigned, and the shift then fills with 0.

[![With sa equal to 100 and both b and sb equal to 0, (sa >>> 1) + sb is signed throughout and gives −2. (sa >>> 1) + b is unsigned because of b and gives 2.](diagrams/operator-context.svg)](diagrams/operator-context.svg)

## Expressions in the suite

Each design stores four expressions in the 4-bit registers `q0` to `q3`. A correct version is paired with one that has a single coding mistake. The mistake is either a similar operator, such as `<` for `<=`, or the wrong signedness, such as `a` for `sa`.

| Kind | Pairs | Contents |
|---|---:|---|
| Binary operators | 21 | Arithmetic, remainder, bitwise, comparison, logical and shift operators with operands of different signedness |
| Unary operators | 9 | Negation, inversion, logical not and six reductions |
| Width and sign rules | 8 | Carries, comparison width, the conditional operator, concatenation and replication, `$signed`, `$unsigned`, `byte'` and the sign used by `>>>` |
| Random expressions | 36 | Two or three levels of the operators above. Seeds are fixed, and a unit test confirms that every Python version generates the same designs. |

The 74 pairs run at depth 3. Every mistake is visible at sample 2, where the first computed result appears.

## Where expected values come from

[expressions.py](../expressions.py) computes them. It writes the width and sign rules of IEEE 1800 clause 11 in Python integer arithmetic and uses no checker or simulator output. [Unit tests](../test_expressions.py) compare the evaluator with values worked out by hand from the rules.

The assertions list which inputs may produce each result. They use only `==`, `&&` and `||`, so an error in any other operator cannot appear in both the design and its assertion and cancel out. For every operator, including these three, the evaluator recomputes the waves of counterexamples and cover hits.

## Operators the native checker rejects

The pinned native checker does not support shifts, multiplication, division or remainder. For the 20 pairs that contain them it must exit with 2, print a one-line diagnostic and write no report. These tests will fail once native adds support. Then remove the operator from `NATIVE_UNSUPPORTED` in [expressions.py](../expressions.py) to require verdicts instead.

| Checker | Verdicts compared | Rejections checked |
|---|---:|---:|
| Fork | 148 | 0 |
| Native | 108 | 40 |

## Faults that the other suites miss

On December 23, 2026, we planted each of these faults in a copy of the pinned native checker and compared the suites. The existing tests are the 434 conditions that native can decide, plus hierarchical labels.

| Planted fault | Existing tests | This suite |
|---|---|---|
| Take the sign from the operand instead of the surrounding expression | Missed | Detected |
| Widen a type cast with the sign of the target instead of the operand | Missed | Detected |
| Leave a multi-bit `~^` uninverted | Missed | Detected |
| Treat `~&` as `&` | Missed | Detected |
| Treat unary `-` as `~` | Missed | Detected |
| Treat `>=` as `>` | Missed | Detected |
| Unary `&` accepts a value with only its lowest bit set | Missed | Detected |
| Unary `^` ignores the highest bit | Missed | Detected |
| Truth tests look only at the lowest bit | Missed | Detected |
| Compare signed `<` as unsigned | Detected | Detected |
| Compare unsigned `<` as signed | Detected | Detected |
| Reverse the order of a concatenation | Detected | Detected |

## What was checked

With the pinned native revision (2d85e59) built on macOS arm64, all 296 checks met expectations. Native `main` at [b84a941](https://github.com/kurochan001/kirimasim-formal-native/commit/b84a941) gave the same results. The CI record is in [Results](results.md#standard-regression).

Inputs have three and two bits, and intermediate values have at most 16. The suite leaves out division by zero, whose result is X, other X or Z values, powers, `===`, `case` and functions. It also does not vary how assertions are written, such as `|->`, `disable iff` or `##` delays.
