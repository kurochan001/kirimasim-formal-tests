# kirimasim-formal-tests developer handoff

[日本語](HANDOFF.ja.md) · [README](README.md) · [Documentation guide](docs/README.md) · [Getting started](docs/getting-started.md)

Updated December 30, 2026. The initial implementation was `f44b73d`. This repository owns the shared specification for two checkers, independent expectations and the initial validation record.

[Repositories and setup](docs/related-repositories.md) · [Glossary](docs/glossary.md) · [FAQ and troubleshooting](docs/faq.md) · [Implementation status](docs/spec.md#implementation-status)

**Standard regression.** The [pins](versions.json) are fork `38d1670`, svlang `6c25f24`, native `ea9a90e` and kirimasim 0.7.5. Build the two slang revisions separately. `./check.sh --all` saves both CLI verdicts in `hierarchy-both`. Use the matching mode for [legacy archives](docs/history.md).

**Current results.** [Linux CI at `b440d75`](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) and macOS arm64 passed 187 unit tests and all 13 standard suites. The [measurements](docs/results.md) cover 1,572 bounded checks, 7,045 witnesses and 715 replay pairs. The [run guide](docs/running.md) covers suite commands and audits.

**Standard run.** Set the three executable paths and run `./check.sh --all runs/ci-local` for the CI suites. [regression.py](regression.py) checks evidence per backend, expected replay counts, JUnit names and generated test ranges. See below to narrow a problem.

**Audit saved outputs.** Use `python3 audit_results.py extended runs/ci-local/extended` for an individual suite. The first 42 runs use suite name `initial`. Counterexamples need both replays. Audit only trusted local records. The auditor cannot reproduce original process exit codes or authenticate provenance. CI audits each suite that emits JUnit.

**First steps.** Read the [specification](docs/spec.md) and [initial validation](docs/validation.md), then reproduce the 42 runs. The [extended regression](docs/regression.md) adds depth 4 and two circuits. Run [vectors](docs/vectors.md) with `./check.sh --vectors-both`, which requires evidence from both backends. `--vectors` expects a native rejection and only suits native builds before vector support.

**Earlier handoff and progress.** [Draft 0.3](docs/spec-0.3.md) covers the vector `trace`, budgets and unbounded acceptance conditions in the [December 14 note](docs/notes/claude-code-handoff-2026-12-14.md). The current shared verdicts remain at 0.2. An equivalence result contract is future work.

Use the commit trailer `Assisted-by: <tool>:<model>` and omit `Co-Authored-By`.

## Reproduce a run

Read the [README](README.md) and [versions.json](versions.json). The default layout places the three other repositories beside this checkout. `versions.json` records the revisions that CI builds. [Results](docs/results.md) name the revisions used for older measurements. Local runs do not automatically switch binaries.

| Variable | Executable |
|---|---|
| `INFORMAL` | [Fork](https://github.com/kurochan001/kirimasim-formal) `target/release/kirimasim-formal` with upstream `informal` beside it |
| `NATIVE` | [Native](https://github.com/kurochan001/kirimasim-formal-native) `build/kirimasim-formal-native` |
| `KIRIMASIM` | [Simulator](https://github.com/kurochan001/kirimasim) `kirimasim`. Individual bounded suites skip replay if omitted. Required for `--all`. |

Run from the repository root. Use absolute paths for custom layouts. For this example with replay, first set `KIRIMASIM`, for example with `export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"`.

```bash
set -eu
test -x "$KIRIMASIM"
out="runs/handoff-$(date -u +%Y%m%dT%H%M%SZ)-$$"
./check.sh "$out"
python3 - "$out" <<'PY'
import json, sys
from pathlib import Path
s = json.loads((Path(sys.argv[1]) / "summary.json").read_text())
print({k: s[k] for k in ("tests", "failures", "witnesses", "replay_pairs")})
PY
```

The seven initial cases × depths 2, 3 and 5 × two checkers should give 42 runs and zero failures. Verify 26 witnesses and replay six counterexamples on both the mutant and control. If `replay_pairs` is 0, check the simulator setting. Use [check.sh](check.sh) locally. There is no scheduled nightly workflow.

For the extended suite, use `./check.sh --extended "$out"` with a fresh path. Expect 120 runs including initial cases, 164 witnesses and 36 replay pairs. `./check.sh --self-test` runs unit tests and `python3 run.py --extended --plan` prints expectations. Neither needs checker executables.

[CI](.github/workflows/regression.yml) runs unit tests on pull requests. Relevant pushes to main and manual runs also build the pinned tools and check two generate cases, 13 standard suites, 30 fixed-length rewrites and three plan items. CI audits the hierarchy archive, ten JUnit suites, generate results and both proof experiments.

### Standard regression suites

`./check.sh --all` runs these suites and the extended suite. Use the commands below to run one suite, and keep the listed conditions when you change it.

| Suite | Command | When changing it |
|---|---|---|
| [FIFO data](docs/fifo.md) | `./check.sh --fifo` | The [reference queue](fifo_model.py) checks contents in order. Simultaneous requests when full accept only the read here. The `occupancy` design replaces an entry. |
| [Small bus example](docs/bus.md) | `./check.sh --bus` | One fixed address, one data bit and one strobe bit isolate write request combinations, response stability, concurrent reads and writes and reset. Keep `DELAY2` in the control for delayed replay. |
| [Read bursts](docs/burst.md) | `./check.sh --burst` | Hold up to two requests of one or two beats each. Check ID and last-beat signaling. A full queue rejects new requests even when the head completes on that edge. |
| [Power-up reset](docs/reset.md) | `./check.sh --reset` | Only `boot` in `REPLAY_INITIAL` sets and immediately releases the initial witness state before the first clock. Continue checking for initial X values on other circuits. |
| [Depth limit](docs/bounds.md) | `./check.sh --bounds` | Preview one depth with `python3 run.py --bounds --depths 256 --plan`. Depth intervals include both endpoints. |
| [Later assumption conflicts](docs/prefix.md) | `./check.sh --prefix` | Replay counterexamples on legal prefixes even when the overall verdict is INCONSISTENT. Here assumptions depend on sample index and current input. Constraints depending on earlier inputs or states would require per-state checks that the next observation is possible. |
| [Vectors](docs/vectors.md) | `./check.sh --vectors-both` | Require evidence from both checkers. Use `--vectors` only with native builds before vector support. |
| [Operators](docs/operators.md) | `./check.sh --operators` | [The evaluator](expressions.py) computes the expectations. Do not adjust it to match a tool. Only variable divisors require rejection. Keep `EXTENDED_OPS` fixed for reproducibility. Changing the random expressions also changes the hash in the [unit test](test_expressions.py). |
| [Assertion forms](docs/properties.md) | `./check.sh --properties` | [property_model.py](property_model.py) computes the expectations. For the fork, `run.view` covers svlang's design of deciding only at the end of an attempt and the [bug](https://github.com/mayurkubavat/svlang/issues/1) that lets `disable iff` hide a failure in the meantime. After adding a form, choose waveforms again with `python3 properties.py`. |
| [Generated machines](docs/machines.md) | `python3 sweep.py --stop 8 --out runs/machines` | Requires all three binaries. To flip each of 16 bits separately, add `--all-flips` to both generation and audit. Split long runs with `--start` and `--stop`. Summaries remain partial until completion. |
| [Hierarchical labels](docs/hierarchy.md) | `python3 hierarchy.py --both --out runs/hierarchy-01` | Check 24 verdicts from both CLIs and the shell records. Recheck with `--both --audit DIR`. |
| [Generate conditions](docs/running.md#check-generate-conditions) | `python3 generate_check.py --out runs/generate-01` | Require a rejection for `inside` and a counterexample at sample 1 with explicit comparisons. Recheck with `--audit DIR`. |
| [Time budgets](docs/budget.md) | `./check.sh --budget` | Belongs to draft 0.3, so count it apart from 0.2 verdicts. The number of open goals depends on the machine. Check each report instead of comparing counts. Start the timed `hard-*` runs after the others finish. Recheck saved runs with `python3 budget.py --audit DIR`. |

### Invariants and lost outcomes

- [finite.py](finite.py) lists the reviewed cases. Before adding one, check the power-up state, legal inputs, time independence after reset and one-step assertion model against the RTL. Use [the offline audit](docs/formal-plan.md#check-native-invariants) to verify the clauses and each reachable violation.
- [disable_check.py](disable_check.py) takes the [saved properties suite](docs/properties.md#recheck-the-lost-results) and probes the seven affected forms separately. When moving to a fixed svlang, revisit both the original expectations and the split check.

### Independent guard proof and plan

Full CI runs [formal-plan.toml](formal-plan.toml) separately after the standard suites. See [reproduction and scope](docs/formal-plan.md). Review changes to the guard RTL against the independent transition table, reset assumption and invariant before updating the hash. Keep `STEP_SAT` out of the counterexample count.

### Optional experiments with external checkers

Standard CI runs only the unit tests that need no external checkers. Along with `INFORMAL`, [set up](docs/induction.md#reproduce-the-experiment) `PROOF_TOOLS` and `CERT_CHECK`.

| Experiment | Command | When reading results |
|---|---|---|
| [Independent induction checks](docs/induction.md) | `python3 induction.py --out runs/induction-01` | Also requires `NATIVE` and `KIRIMASIM`. Keep upstream shell experiments in their own schema outside 0.2 bounded verdicts. |
| [IC3 state machines](docs/ic3.md) | `python3 proof_sweep.py --out runs/ic3`<br>`python3 audit_proofs.py --stop 8 --recheck runs/ic3` | Covers eight tables, then rechecks certificates and traces. IC3 bit-level traces and display VCDs may have different lengths. BMC still checks earliest observations. |
| [Antecedent reachability](docs/vacuity.md) | `python3 vacuity.py --out runs/vacuity-01` | Confirm unreachable premises for `ap_shift` in the one-entry FIFO and every assertion except `ap_reset` under continuous reset. |

## Investigate discrepancies

1. Select cases using `passed` and `error` in `summary.json` and the JUnit results. Both checkers receive the same `design.sv`, for example under `irq_bug-d3`. Inspect `informal.log` and `native.log` for exit reasons.
2. Compare top, depth, assumptions, property IDs and kinds, status and first violation sample in each `report.json`. A mutation test expecting `FAILED` passes when the checker finds the right violation.
3. Fork `work/*.vcd` and native `trace` may contain different legal sequences. Check constraints, transitions and final violation or hit for each independently. Distinguish `INCONCLUSIVE` and `NOT_REACHED` for missed goals.
4. Read `mutant/sim.log` and `control/sim.log`. The original IRQ clear-priority bug fails at sample 2 (25 ns) and the buffer hold bug at sample 3 (35 ns). Sampling starts at 0 and depth N ends at N−1.

## Test definitions and development notes

- [oracle.py](oracle.py) defines the seven initial `CASES` and eight `EXTRA_CASES`. Define inputs, outputs, assertions and covers by top. Write transitions independently of [RTL](rtl). State is a tuple in output order. Enumerate ports listed in `WIDTHS` over the values allowed by their width. Checks can look ahead one sample.
- `STATIONARY_AFTER_RESET` applies when allowed inputs, transitions and verdicts are time independent after the first sample and legal inputs always exist. Explore outgoing transitions on the first visit to each state. Start new circuits with default per-time enumeration and check agreement before adding them.
- `matrix` and `check_inventory` in [run.py](run.py) detect missing and duplicate combinations of case, depth and checker. [test_regression.py](test_regression.py) compares expectations for the first 42 runs with [baseline.json](docs/baseline.json). Preserve that record and store new measurements separately.
- `vcd_rows` in [evidence.py](evidence.py) checks scalar and vector values, declarations and clocks for the pinned builds. Rising edges are ten ticks apart, with a half-period of five. Ignore the empty final timestamp. [test_evidence.py](test_evidence.py) checks corrupted waves and JSON. [test_cli.py](test_cli.py) covers timeouts, exit codes, logs, JUnit and refusal to overwrite.
- `replay` wires ports from `INPUTS` and `OUTPUTS`. Separate replays by label for multiple assertion failures. Put each label and `assert property` on the same line so diagnostics identify it by line number.
- D4 in [draft 0.3](docs/spec-0.3.md) proposes a signal table and fixed-width binary strings. The pinned native build writes both for vector designs. Run the [20 vector cases](test_vectors.py) on both checkers. Unit tests also use synthetic native data to cover corrupted evidence.

Keep raw RTL, waves and replay logs under `runs/`. For a public fork, construct an independent minimal example suitable for publication. The 38 earlier exercises and these regressions are separate suites.
