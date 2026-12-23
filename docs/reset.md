# Replaying missed resets from power-up states

[日本語](reset.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

[boot.sv](../rtl/boot.sv) stores two bits, data `q` and flag `valid`. Neither has an initial value. The first rising edge requires `rst_n=0`. Reset may recur on any later cycle. Reset clears both bits. Otherwise `en` selects a write or hold.

```bash
python3 run.py --reset --plan
# Set the three executable paths as shown in the README.
./check.sh --reset runs/reset-01
```

## Initial states and observations

The [reference model](../oracle.py) starts from all four values of `(q, valid)`. Each cover from `cp_00` through `cp_11` can hold only at sample 0. We verify that the witnesses show distinct initial states. `ap_q` and `ap_valid` check the sample after reset.

| Case | Reset behavior | First violation | Earliest repeated reset with both bits high |
|---|---|---|---:|
| `boot_ok` | Always clear both bits | None through depth 5 | 2 |
| `boot_q` | Retain data | `ap_q` at 1 | 2 |
| `boot_valid` | Retain the flag | `ap_valid` at 1 | 2 |
| `boot_full` | Retain both only when both are high | Both at 1 | 1 |
| `boot_once` | Only the first reset works | Both at 3 | 2 |

For `boot_full` start in `11` at sample 0. Even with consecutive resets, sample 1 still shows `11`. For `boot_once` reset first to `00`, drive `en=d=rst_n=1` at sample 1 and reset again at sample 2. The failure becomes visible at sample 3. Depth 3 gives `BOUNDED_SAFE` and depth 4 gives `FAILED`.

[![boot_full still holds 11 at sample 1. boot_once clears to 00, then keeps 11 at sample 3 after a write and a second reset. The correct circuit returns to 00 in both.](diagrams/reset-replay.svg)](diagrams/reset-replay.svg)

## Match inputs and initial values

1. Read the inputs and initial `q` and `valid` from each witness. Check the transitions and violation against the model.
2. In the testbench, `force` the same starting values on the mutant and control and `release` them at time 0. The first rising edge is at 5 ns. Keep the mutant RTL submitted to the checker unchanged.
3. The [waveform checker](../evidence.py) compares initial values, inputs and state after each rising edge in both `tb.dut` instances. Apply correct transitions to the control. Compare labels and times on the mutant, including simultaneous violations.

For example, `runs/reset-01/boot_full-d2/native/ap_q/mutant/sim.log` reports two failures at 15 ns. In `control/` both bits clear. Replay `ap_valid/` separately because it may have a different witness.

On December 16, 2026, all 40 runs on macOS arm64 matched expectations for 5 cases × depths 2, 3, 4 and 5 × 2 checkers. We checked 232 witnesses, including 40 counterexamples replayed twice each. The [pinned builds](https://github.com/kurochan001/kirimasim-formal-tests/blob/43058a893e97ad23bddac986e47a3037a64a9bc1/versions.json) and the pair of [fork 8cc1215](https://github.com/kurochan001/kirimasim-formal/commit/8cc12152f4d1ff3f4ee51ffefc796ae7693ada7e) and [native ccab7a2](https://github.com/kurochan001/kirimasim-formal-native/commit/ccab7a2e9ebba880eaf019edd54daff927a8ccb6) agreed on verdicts, samples, witness counts and replays across all 40 runs. Both used the pinned simulator.

Here the checker chooses concrete initial zeros and ones. This experiment leaves arbitrary registers, internal memory and proofs of X propagation open. Other regressions check that uninitialized outputs remain X at time 0.
