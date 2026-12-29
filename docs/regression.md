# Reading expected results and counterexamples in the extended suite

[日本語](regression.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md) · [Current results](results.md) · [Reference model](../oracle.py)

## Scope

The standard regression includes this suite. Both checkers see 15 cases at depths 2, 3, 4 and 5. The [December 23, 2026 CI run](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51237981419) recorded 120 runs, 164 witnesses and 36 replay pairs, the same counts as on December 15. See [results](results.md) for all 153 unit tests and 13 suites.

### December 15, 2026 comparison

GitHub Actions on Ubuntu 24.04 used the revisions in [versions.json](https://github.com/kurochan001/kirimasim-formal-tests/blob/43058a893e97ad23bddac986e47a3037a64a9bc1/versions.json). We reproduced the initial 42 runs, then ran the additional cases with four-state replay.

| Build | Unit tests | Matched across checkers | Witnesses checked | Four-state replay |
|---|---:|---:|---:|---:|
| [Initial cases · 2a40b40](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49418391145) | 9 | 42 / 42 | 26 | Skipped |
| [Extended suite · 53b1876](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49419457007) | 30 | 120 / 120 | 164 | 36 pairs, 72 simulations |

The [workflow](../.github/workflows/regression.yml) builds the fork with standalone CaDiCaL. The native checker uses Z3. Native and kirimasim each build their own pinned slang revision. The simulator disables DPI and Z3. Verdicts agreed across all cases below for these small, synchronous, single-clock circuits.

## 1. Why the bug first appears at depth 4

When `level` rises from 0 to 1, the [edge detector](../rtl/rise_detector.sv) raises `pulse` for one cycle at the next sample. The `prev` register holds the last sampled input. The `edge_repeat` fault generates a pulse for as long as the input stays high.

```systemverilog
ap_quiet: assert property (@(posedge clk) rst_n && (!level || prev) |=> !pulse);
```

`|=>` checks the consequence at the **next sample** after the premise holds. In this example we drive high twice after initial reset. Each column shows values sampled on a rising edge. Intermediate transition times are schematic.

[![Depth 3 ends when the premise holds at sample 2. Depth 4 reveals pulse low on the control and high on the mutant at 35 ns.](diagrams/edge-repeat.svg)](diagrams/edge-repeat.svg)

| Sample | Replay | rst_n | level | prev | Control pulse | Mutant pulse | Observation |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 5 ns | 0 | 0 | Either | Either | Either | Apply synchronous reset. See its effect next. |
| 1 | 15 ns | 1 | 1 | 0 | 0 | 0 | Rising input. A pulse is due next. |
| 2 | 25 ns | 1 | 1 | 1 | 1 | 1 | Input stays high. The premise of `ap_quiet` holds. |
| 3 | 35 ns | 1 | 0 | 1 | 0 | **1** | The mutant violates `ap_quiet`. |

Depth 3 observes samples 0–2. A check triggered on the last sample still needs another observation. Depth 4 includes sample 3 and reveals the failure. Setting `level` to 1 at sample 3 would also demonstrate the violation. A counterexample need not be unique.

How can both `cp_high` and `cp_flush` be reached at depth 3? The checker searches for each separately. Changing sample 2 in the table to `rst_n=0` demonstrates `cp_flush`, another reset while a pulse is present.

## 2. Verdicts for all 15 cases

These **expectations** come from the circuit specifications. Both checkers must give the same overall verdict. Run `python3 run.py --extended --plan` for the first sample of each property.

| Case | Depth 2 | Depth 3 | Depth 4 | Depth 5 | Purpose or first violation |
|---|---|---|---|---|---|
| `irq_ok` | Safe | Safe | Safe | Safe | A new event wins over a simultaneous write-one-to-clear (W1C) |
| `irq_bug` | Safe | Fail | Fail | Fail | Clear wins and `ap_set` fails at 2 |
| `irq_masked` | Open | Open | Open | Open | Forbidding concurrent requests hides the trigger |
| `irq_locked` | Open | Open | Open | Open | Continuous reset prevents normal operation |
| `irq_conflict` | Conflict | Conflict | Conflict | Conflict | Reset must be high and low initially |
| `buffer_ok` | Open | Safe | Safe | Safe | Observe a stored item with neither push nor pop at 2 |
| `buffer_drop` | Open | Safe | Fail | Fail | Drop valid while stalled and fail `ap_stall` at 3 |
| `reg_ok` | Open | Safe | Safe | Safe | On a collision the later reset assignment wins |
| `reg_priority` | Fail | Fail | Fail | Fail | Write wins and `ap_reset` fails at 1 |
| `reg_hold` | Open | Safe | Fail | Fail | Clear while writes are disabled and fail `ap_hold` at 3 |
| `reg_cover` | Open | Hit | Hit | Hit | Require two hits in a cover-only design |
| `edge_ok` | Open | Safe | Safe | Safe | Observe sustained high input and reset during a pulse separately |
| `edge_repeat` | Open | Safe | Fail | Fail | Sustained high input extends the pulse and breaks `ap_quiet` at 3 |
| `edge_miss` | Open | Fail | Fail | Fail | Missing pulse breaks `ap_rise` at 2 and misses `cp_flush` |
| `edge_reset` | Open | Safe | Fail | Fail | Pulse survives another reset and breaks `ap_reset` at 3 |

| Key | Overall verdict | Exit | Expected count in 120 runs |
|---|---|---:|---:|
| Safe | `BOUNDED_SAFE` | 0 | 36 |
| Hit | `COVERED` | 0 | 6 |
| Fail | `FAILED` | 1 | 36 |
| Conflict | `INCONSISTENT` | 2 | 8 |
| Open | `INCONCLUSIVE` | 4 | 34 |

Safe applies only through the given depth. Expect 36 counterexamples and 128 cover witnesses, 164 in all. Four-state replay runs 72 simulations across the two circuit versions. The initial 42 runs use the first seven cases at all listed depths except 4.

### Three easy verdicts to misread

- **Overconstraint.** [IRQ](../rtl/irq.sv) case `irq_masked` adds only a ban on concurrent requests to `irq_bug`. That hides the counterexample and blocks the required `cp_both`, leaving the result open. In `irq_conflict` there is no legal initial input.
- **Covers alone.** In [register](../rtl/write_reg.sv) case `reg_cover` an attempt to write 1 during reset can hit `cp_collision` at sample 0. Reset after storing 1 hits `cp_rereset` no earlier than sample 2. Both are required for `COVERED`. This case has no assertions.
- **A failure and a missed cover.** In `edge_miss` there is never a pulse, so reset during a pulse is impossible. From depth 3, a counterexample to `ap_rise` makes the overall verdict `FAILED`. The missed cover remains in the individual results.

Native `NOT_REACHED` reports a completed bounded search. The fork maps `undetermined` to `INCONCLUSIVE`, which may include unfinished searches such as timeouts. Neither implies permanent unreachability. If the outer runner terminates a checker after 45 seconds, it records a test failure.

## 3. Investigate a mismatch

After `./check.sh --extended runs/extended-01` use this example to print only unexpected results.

```bash
python3 - <<'PY'
import json
from pathlib import Path

root = Path("runs/extended-01")
summary = json.loads((root / "summary.json").read_text())
for row in summary["results"]:
    if not row["passed"]:
        case = root / f"{row['case']}-d{row['depth']}" / row["backend"]
        print(case, row["expected"], row.get("exit_code"), row["error"])
PY
```

1. Inspect the active macros in the case's `design.sv` and the reason for the exit code in `informal.log` or `native.log`. For code 2 check whether `report.json` exists and whether assumptions are consistent.
2. Compare `top`, `depth`, `assumptions` and `properties` in the report. Native `first_illegal=0` confirms an initial conflict. Fork `assumption_depth_raw=0` alone also allows a legal prefix of just sample 0.
3. For `edge_repeat-d4`, inspect `informal/work/rise_detector.ap_quiet.vcd` or the `ap_quiet` trace in `native/report.json`. The pinned VCD has samples at 0, 10, 20 and 30. The last timestamp 40 marks the end of the wave.
4. For replay, read `mutant/sim.log` and `control/sim.log` under each backend. The first rising edge is at 5 ns, so sample 3 corresponds to 35 ns. The runner maps `dut.sv` line numbers in diagnostics back to labels and compares every expected label and time across the counterexample. The control must exit 0 with no violations. Multiple failing assertions each get a label directory with its own `mutant/` and `control/`.

### Compare replay waves

Read signals directly under `tb.dut` in both `trace.vcd` files. Inputs change at 0, 10, 20 ns and so on. Registers update at 5, 15, 25 ns and so on. Before each rising edge check the inputs and mutant state against the witness. After the edge check both sets of registers against their respective models. Initially uninitialized registers are X. Synchronous reset must make them known. The last falling edge may fail to reach the DUT when `$finish` occurs at the same time.

The fork's VCD uses 1 ns units and fixed-width values with leading zeros. kirimasim uses 1 ps units and may omit leading zeros. The checker handles each encoding and rejects width errors, missing inputs, unexpected unknowns, off-clock state changes and truncated waves.

## 4. Add a test

1. Put a design with a switchable fault in [rtl](../rtl). Add explicit covers for relevant inputs and states. Existing examples require reset at the first edge and permit it later.
2. Define ports, properties, assumptions, transitions, violations and cover conditions in [oracle.py](../oracle.py). Model the fault in transitions and use the correct specification for violation checks.
3. In [test_regression.py](../test_regression.py) add a hand-derived earliest failure sample and the preceding boundary. Keep expectations independent of checker output.
4. Run `./check.sh --self-test`, then `python3 run.py --extended --plan`, then the extended suite with both checkers and replay. Preserve [baseline.json](baseline.json) as the original measurement.
