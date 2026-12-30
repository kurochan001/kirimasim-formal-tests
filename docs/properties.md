# Compare ways of writing assertions

[日本語](properties.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

Assertions in the other suites use little beyond `|=>` and `$past`. This suite applies 49 forms, including `|->`, `##N`, `[*N]`, `disable iff` and `$stable`, to waveforms with known outcomes. It showed that **the pinned fork can miss violations**.

```bash
export INFORMAL=/path/to/kirimasim-formal NATIVE=/path/to/kirimasim-formal-native KIRIMASIM=/path/to/kirimasim
python3 run.py --properties --plan
./check.sh --properties runs/properties-01
python3 audit_results.py properties runs/properties-01
```

Keep upstream `informal` beside `INFORMAL`. `./check.sh --all` includes this suite.

## A violation the fork misses

In this design `a` is 1 and `b` is 0 at sample 1. The violation is certain at that point, whatever `c` does next.

```systemverilog
module lost(input logic clk, rst_n);
  logic [2:0] n = 3'd0;
  logic a, b, c;
  always_ff @(posedge clk) n <= n + 3'd1;
  assign a = n == 3'd1;
  assign b = 1'b0;
  assign c = 1'b0;
  as_rst: assume property (@(posedge clk) rst_n == (n != 3'd2));
  ap_x: assert property (@(posedge clk) disable iff (!rst_n) a |-> b ##1 c);
endmodule
```

[![The violation is certain at sample 1. Native and the simulator report it there. The fork waits until sample 2, where rst_n is 0, cancels the attempt and reports BOUNDED_SAFE.](diagrams/property-late.svg)](diagrams/property-late.svg)

| Tool | `ap_x` at depths 2, 3 and 5 |
|---|---|
| Native | `FAILED` at sample 1 |
| kirimasim | Fails at sample 1 (15 ns) |
| Fork | `BOUNDED_SAFE` |

The fork waits for the last sample of the longest possible attempt before it decides. This has three effects.

| Effect | When it happens | Status |
|---|---|---|
| A violation or cover hit is reported at a later sample | The outcome is certain partway through the sequence | svlang design |
| A violation or cover hit near the end of the bound is not reported | The samples it waits for lie beyond the depth | Follows from that design. A greater depth reports it. |
| A violation or cover hit disappears | The outcome is certain, then the `disable iff` condition becomes true during the wait | Bug, [reported](https://github.com/mayurkubavat/svlang/issues/1) |

All three come from svlang, which converts SystemVerilog for the fork. Its source describes late reporting as intended. But once an outcome is certain, a later `disable iff` should not change it. The example above shows this bug, and no greater depth reveals the violation.

We reproduced this with pinned svlang `6c25f24` on December 30, 2026. On December 23 we also confirmed it with v0.9.0 (266a4ed), v0.10.5 and `main` at 89678ea.

### How to avoid it

Split `a |-> b ##1 c` into two assertions, `a |-> b` and `a |=> c`. Each is decided at its last sample, so the fork reports it correctly.

## Forms in the suite

Each design holds four sets of waveforms, with the same form of assertion and a cover on each. The cover confirms that the premise held and the check passed. All assertions hold in the correct version. The faulty version changes one bit in each set and violates at least two of them.

| Kind | Forms | Examples | Native |
|---|---:|---|---|
| Implications and delays | 17 | `a \|-> b`, `a \|-> ##2 b`, `a ##1 b \|=> c` | Supported |
| Fixed repetition | 5 | `a[*2] \|-> b`, `a \|=> b[*2]` | Supported |
| Comparison with the previous sample | 7 | `$past`, `$stable`, `$changed`, `$rose`, `$fell` | Supported |
| Sequences of varying length | 7 | `##[1:2]`, `##[1:$]`, `[*1:2]`, `first_match`, `[->1]` | Supported |
| Combined sequences | 4 | `and`, `or`, `intersect`, `throughout` | Supported |
| Combined properties | 9 | `not`, `implies`, `iff`, `if`–`else`, `nexttime`, `until` | Supported |

Every form appears with and without `disable iff (!rst_n)`, which gives 98 pairs and 196 designs at depth 7. Both backends must produce verdicts and evidence for all 196 designs. The 20 newly supported forms account for 80 native checks.

## Where expectations and waveforms come from

[property_model.py](../property_model.py) computes the expectations. Following IEEE 1800 clause 16, it steps through the attempt that starts at each sample and records when it is certain to fail or match. It uses no checker output. [Unit tests](../test_properties.py) compare it with values worked out by hand.

The waveforms are stored in [property_waves.json](../property_waves.json). We gave the evaluator likely misreadings one at a time, such as `|=>` for `|->`, a delay or count off by one, or an ignored `disable iff`, and chose waveforms on which each one changes the result. The unit tests list the few pairs that mean the same thing and cannot be told apart.

In replay we compare the time and number of all failures that the simulator reports.

## How the fork's differences are handled

For the fork, expectations follow the rule that it decides at the end of the longest attempt. They differ from the standard in 42 of the 196 designs. `summary.json` records the 42 as `late_fork_results`. This table compares the first failure or hit of each assertion and cover.

| Difference | Assertion failures | Cover hits |
|---|---:|---:|
| Reported late | 43 | 50 |
| Not reported because the depth is too short | 27 | 3 |
| Lost to `disable iff` (the bug) | 7 | 3 |

This suite will fail once the fork moves to an svlang version with the fix. If that version still reports late, change `late_outcomes` in [property_model.py](../property_model.py) to check `disable iff` only up to the sample where the outcome is certain. If it no longer reports late, remove the special case from `view` in [run.py](../run.py).

### Recheck the lost results

```bash
python3 disable_check.py --properties runs/properties-01 --out runs/split-01
python3 disable_check.py --properties runs/properties-01 --audit runs/split-01
```

[The separate check](../disable_check.py) audits the original 392 runs, then runs the fork on fixed-length parts of the seven affected forms. It retains the same four lanes, reset sequence and `disable iff`. The audit command needs the original and split directories and no executables beyond Python.

For `first_match(a ##[1:2] b) |-> c`, the earlier branch checks `a ##1 b |-> c`. The later one checks `a ##1 !b ##1 b |-> c`. Requiring `!b` at the intermediate sample prevents an earlier match from creating a second obligation. For each label, take the earliest failure among the assertions or earliest hit among the covers. [The tests](../test_disable_check.py) compare those observations for every binary input and reset pattern through the longest attempt, including shorter prefixes.

In `runs/split-01/report.json`, `differences` records the original 133 discrepancies by label. It distinguishes a late report, a reporting point beyond the bound and a reset after the decision. Each entry gives the attempt start, the deciding sample, the scheduled end and the fork's reported sample, if any. The 30 probes in `parts` recover all seven lost failures and three lost hits. Their 128 VCDs are checked. The original reports remain intact and the bounded adapter continues to export discrepancies as `unknown`.

On December 30 we reproduced the same counts with a local fork build using [svlang 6c25f24](https://github.com/mayurkubavat/svlang/commit/6c25f244abad07c8b39b214c51b49d47beedcb2d). The workaround covers only these seven forms. After an upstream fix, review the classifications and tests alongside the pinned expectations.

## Faults that the other suites miss

On December 23, 2026, we planted each of these faults in a copy of the pinned native checker. The existing tests are the 542 conditions that native can decide, plus hierarchical labels.

| Planted fault | Existing tests | This suite |
|---|---|---|
| Treat `\|->` as `\|=>` | Missed | Detected |
| Shorten `##N` by one for N of 2 or more | Missed | Detected |
| Drop one repetition from `[*N]` | Missed | Detected |
| Check only the first condition of a sequence | Missed | Detected |
| Ignore `disable iff` | Missed | Detected |
| Check `disable iff` only at the first sample | Missed | Detected |
| Check `disable iff` only at the last sample | Missed | Detected |
| Ignore `disable iff` on covers | Missed | Detected |
| Wait for the end of the sequence, like the fork | Missed | Detected |
| Swap `$stable` and `$changed` | Missed | Detected |
| `$rose` and `$fell` ignore the previous value | Missed | Detected |
| `$past` returns the current value | Detected | Detected |

## What was checked

[Linux CI on December 30, 2026](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) with native `ea9a90e` matched 392 bounded verdicts, 2,152 witnesses and 196 replay pairs. The original run tracks known differences across 42 designs. The fixed-length probes are checked separately. See [earlier builds](history.md) for the December 23 results.

The `disable iff` condition is assumed to change at most once between clock edges. The suite leaves out `$past` or `$rose` before the first sample, sequences in `assume`, multiple clocks, `strong` and local variables. The fork cannot decide nested implications such as `a |-> b |=> c` and exits with 3.
