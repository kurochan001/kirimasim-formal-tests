# Vector checks and counterexample replay

[日本語](vectors.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

## Running and interpreting the suite

```bash
python3 run.py --vectors-both --plan
# Set the three executable paths as shown in the README.
./check.sh --vectors-both runs/vectors-01
```

`--plan` only enumerates cases in the [reference model](../oracle.py). Both [pinned checkers](../versions.json) perform bounded checks on the same designs. The suite requires a verdict and evidence from each and fails on rejection. For the native checker it also compares the [signal table and trace](spec-0.3.md) with the declared width, index direction and signedness.

**`--vectors` is for native builds before vector support.** It requires a native diagnostic naming a rejected vector port, exit code 2 and no report, so it fails with the current pin. Its summary separates `bounded_tests` from `rejection_tests`, and rejection test names in JUnit contain `native.reject`. The [December 16 sweep over depths 2–256](results.md#all-depths) used this suite and counts 5,100 bounded fork checks apart from 5,100 native rejections.

## Expectations computed before reading checker output

Every design requires synchronous reset at sample 0 and allows later resets. Small circuits try all initial values allowed by their register widths. See below for the 65-bit case. Depth N ends at sample N−1. The last column identifies the first observable failure.

| Case | Target | First violation |
|---|---|---|
| add_ok | Low two sum bits of the [adder](../rtl/add2.sv) | None |
| add_xor | Drop the carry | ap_add at 2 |
| count_ok | [Counter](../rtl/counter2.sv) increment, hold and reset | None |
| count_sat | Saturate at 3 | ap_count at 5 |
| count_hold | Clear when stopped | ap_hold at 3 |
| count_both | Both saturation and lost hold | ap_hold at 3, ap_count at 5 |
| fifo1_ok, fifo3_ok | [FIFO occupancy](../rtl/occupancy.sv) with 1 and 3 entries | None |
| fifo1_over, fifo3_over | Accept a lone write when full | ap_full at 3 and 5 respectively |
| fifo1_swap, fifo3_swap | Lose the write on simultaneous requests when full | ap_both at 3 and 5 respectively |

- **Adder.** Both inputs range from 0 to 3. Separate covers check wraparound for 3 + 1 and bit order for 1 + 2. In the second VCD, a and b are `b01` and `b10`, exposing swapped inputs. Check the sum at the next sample.
- **Counter.** After initial reset the value at sample 1 is 0. Continuous increments show 1, 2 and 3 at samples 2, 3 and 4, then 0 at sample 5. Required covers first reach a repeated reset at 2, a hold at value 2 at sample 3 and an increment from 3 at sample 4. All covers can hit by depth 5 before the saturation bug is visible.
- **FIFO.** This design has no data array. A read when empty does nothing. Simultaneous requests when empty accept only the write. When full, simultaneous requests replace one entry, leaving occupancy unchanged. The [FIFO data test](fifo.md) accepts only the read in that situation. Separate covers exercise a lone write, read, simultaneous requests and another reset when full. Preserve `ONE_SLOT` in control replays to keep capacity at one.

## Signedness, ranges, partial writes and width limits

| Cases | Test and fault | First violation in mutant |
|---|---|---|
| sign_ok, sign_zero | [Extend two signed bits to three](../rtl/sign_extend.sv). Mutant zero-extends. | ap_sign at 2 |
| asc_ok, asc_reverse | [Copy an ascending input](../rtl/asc2.sv). Mutant swaps the ends. | ap_copy at 2 |
| patch_ok, patch_clear | [Update either half of four bits](../rtl/patch4.sv). Mutant clears the high half on a low write. | ap_low at 3 |
| wide_ok, wide_truncate | [65-bit increment](../rtl/wide65.sv). Mutant truncates at 64 bits. | ap_inc at 3 |

[![Correct and faulty bit patterns for sign extension, ascending indices, a partial update and a 65-bit carry.](diagrams/vector-faults.svg)](diagrams/vector-faults.svg)

- Signed `10` (−2) extends to `110`. Zero extension gives positive `010` and misses `cp_negative`.
- In `asc2` the left end of `d[0:1]` is most significant. The fork emits normalized `[1:0]` in VCD and kirimasim emits the original `[0:1]`. `cp_left` requires `10` and `cp_right` requires `01`, testing both mappings.
- In `patch4`, writing the low half first can still reach `1001` even if a low write clears the high half. `cp_mixed` alone cannot check retention.
- In `wide65` sample 0 requires reset. Every cover and every assertion except reset requires `rst_n`. No check reads the initial value, and every initial state advances to zero. The model merges these equivalent starts while accepting any 65-bit initial witness value. It enumerates subsequent inputs. Loading 2⁶⁴−1 and adding 1 first sets bit 64 at sample 3.

## Results from both checkers

On December 23, 2026, [Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) ran depths 2–6 with the native checker at [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c). All 200 bounded checks matched.

| Checker | Bounded checks | BOUNDED_SAFE | FAILED | INCONCLUSIVE | Witnesses | Replay pairs |
|---|---:|---:|---:|---:|---:|---:|
| Fork | 100 | 35 | 33 | 32 | 269 | 34 |
| Native | 100 | 35 | 33 | 32 | 269 | 34 |
| Total | 200 | 70 | 66 | 64 | 538 | 68 |

## Results on December 16

On December 16, 2026, macOS arm64 builds of the revisions pinned at the time exercised depths 2–6. The 100 fork checks gave 35 BOUNDED_SAFE, 33 FAILED and 32 INCONCLUSIVE. All 100 native rejections matched. The initial [baseline.json](baseline.json) is unchanged.

- Fork `raw.json` and Tcl records `KF_ASSERT`, `KF_ASSUME`, `KF_COVER` and `KF_ALL` contain top and property names. VCDs hold widths and values. We checked declared width and direction, leading zeros, clocks, transitions and violation or cover times.
- We checked 235 cover witnesses and 34 counterexamples. At depth 6 `count_both` returns two counterexamples, so there is one more counterexample than failed runs.
- With `KIRIMASIM` set, four-state replay ran both designs for each counterexample, 68 simulations in total. `count_both-d6/informal/ap_hold/mutant/sim.log` fails at 35 ns and `ap_count/mutant/sim.log` at 55 ns. Both controls exit 0. Without replay, `replay_pairs` is 0.
