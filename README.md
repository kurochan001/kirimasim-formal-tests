# kirimasim-formal-tests

[日本語](README.ja.md)

[Your first counterexample](docs/getting-started.md) · [Documentation guide](docs/README.md) · [Glossary](docs/glossary.md) · [FAQ](docs/faq.md)

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

We give the same SystemVerilog design to two formal checkers and ask **which inputs break which property, and on which cycle?** A Python model derives expected results from the specification. The kirimasim simulator replays each counterexample.

[Quick start](#quick-start) · [Related repositories](#related-repositories) · [Results](docs/results.md) · [Developer handoff](HANDOFF.md)

## Quick start

New to formal verification? [Follow an interrupt circuit for three clock edges](docs/getting-started.md) to learn how to read a counterexample.

Run these commands from the repository root on Linux or macOS. They require Bash and Python 3.10 or later with its standard library. You can build the checkers later.

```bash
./check.sh --self-test
python3 run.py --extended --depths 3..4 --plan
```

`--plan` prints the expected verdict and first sample for each observed event. Look for these two lines for `edge_repeat`, a faulty rising edge detector.

```text
edge_repeat       3    BOUNDED_SAFE    cp_flush=2 cp_high=2
edge_repeat       4    FAILED          ap_quiet=3 cp_flush=2 cp_high=2
```

Depth 3 covers samples 0 through 2. Depth 4 includes sample 3, when the pulse should have gone low. See the [timing diagram and all 15 cases](docs/regression.md).

| Next task | Where to start |
|---|---|
| Run both checkers and the simulator | [Set the executable paths](#use-prebuilt-tools) and run `./check.sh --all runs/ci-local` |
| Preview a FIFO or bus test | Pick a [suite](#regression-scope) and try a command such as `python3 run.py --fifo --plan` |
| Audit a previous run | [Recheck saved results](#recheck-saved-results) |
| Understand the verdicts and supported features | [Glossary](docs/glossary.md) · [Shared specification 0.2](docs/spec.md) · [Draft 0.3](docs/spec-0.3.md) |

## How the checks work

[![Two checkers read one design. Python checks each verdict and witness. The same counterexample drives the correct and faulty circuits.](docs/diagrams/verification-flow.svg)](docs/diagrams/verification-flow.svg)

The checkers can return different counterexamples. We check the assumptions, state transitions and violations or cover hits against the [reference model](oracle.py) sample by sample. **A test passes when the checker catches an intentional fault as expected.** See [why FAILED can pass a test](docs/faq.md#why-can-a-test-pass-with-failed).

## Related repositories

[![Two checkers and kirimasim run in the standard suite. The handbook and UNR supply examples and build instructions.](docs/diagrams/related-repositories.svg)](docs/related-repositories.md)

The standard regression sends identical designs to the [InFormal fork](https://github.com/kurochan001/kirimasim-formal) and the [native checker](https://github.com/kurochan001/kirimasim-formal-native), then replays counterexamples in [kirimasim](https://github.com/kurochan001/kirimasim). See [repository roles and file exchange](docs/related-repositories.md) for the handbook, UNR, regress and kirima-meta.

### Use prebuilt tools

This example assumes sibling checkouts. Build the [pinned revisions](versions.json) using the instructions in each repository. Local runs use the executables you specify.

```bash
export INFORMAL="$PWD/../kirimasim-formal/target/release/kirimasim-formal"
export NATIVE="$PWD/../kirimasim-formal-native/build/kirimasim-formal-native"
export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"
./check.sh --all runs/ci-local
```

| Variable | Default in `check.sh` | Details |
|---|---|---|
| `INFORMAL` | Same relative location as above | Keep upstream `informal` in the same directory |
| `NATIVE` | Same relative location as above | Adjust for a different build directory |
| `KIRIMASIM` | Skip replay in individual bounded suites | `--all` requires four-state replay |

Choose a new output directory or let the script generate a name under `runs/`. Check the overall outcome in `runs/ci-local/summary.md` and executable SHA-256 hashes in `runs/ci-local/summary.json`.

**Known limitation of the pinned fork**
The fork at `97fcdeb` can silently omit a generate branch when its condition uses `inside` and report an incorrect `BOUNDED_SAFE` verdict. See the [reproducer and upgrade plan](https://github.com/kurochan001/kirimasim-formal-tests/issues/2).

## Regression scope

On December 30, 2026, [Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) passed 181 unit tests, all 13 standard suites, 30 split probes and all three tests in the formal plan. The [bounded counts](docs/results.md#december-30-native-coverage) matched macOS arm64. The campaigns below overlap.

| Scope | Checks performed |
|---|---|
| Standard `--all` | 1,560 bounded checks, 22 native rejections, 876 time budget checks, 12 upstream hierarchy probes |
| [All depths](docs/results.md#all-depths) | 80 cases × depths 2–256 × 2 backends. 40,800 runs each for the pinned and comparison builds |
| [State machines](docs/machines.md) | 393,216 runs with one bit flipped per table across 65,536 tables. 208,896 runs with every bit flipped individually in the first 4,096 tables |
| [IC3 proofs and witnesses](docs/ic3.md) | 65,536 tables × 4 states. External checks of 210,688 traces and 51,456 invariants |

Across the 1,560 bounded checks, both checkers together produced [7,013 witnesses and 707 replay pairs](docs/results.md#december-30-native-coverage). All 681 `FAILED` verdicts detected intended faults.

| BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT |
|---:|---:|---:|---:|---:|
| 505 | 6 | 681 | 338 | 30 |

### Choose an individual suite

Replay counts assume `KIRIMASIM` is set. A pair runs the faulty and correct designs once each. The extended suite includes the 42 initial runs, which count only once in `--all`.

| Command | Cases | Depths | Runs across both checkers | Witnesses | Replay pairs |
|---|---|---|---:|---:|---:|
| `./check.sh` | 7 interrupt and single-entry buffer cases | 2, 3, 5 | 42 | 26 | 6 |
| `./check.sh --extended` | [15 including a register and edge detector](docs/regression.md) | 2, 3, 4, 5 | 120 | 164 | 36 |
| `./check.sh --fifo` | [11 with one-bit data and 1 or 3 entries](docs/fifo.md) | 2, 3, 4, 5, 6, 8, 9, 10 | 176 | 752 | 78 |
| `./check.sh --bus` | [14 with independent channels and delays of 0 or 2](docs/bus.md) | 3, 4, 5, 6, 7, 12 | 168 | 1,272 | 72 |
| `./check.sh --burst` | [7 for read ordering and the final beat](docs/burst.md) | 2, 3, 4, 5, 12 | 70 | 362 | 34 |
| `./check.sh --reset` | [5 covering four power-up states and missing resets](docs/reset.md) | 2, 3, 4, 5 | 40 | 232 | 40 |
| `./check.sh --bounds` | [2 for a counter at the depth limit](docs/bounds.md) | 254, 255, 256 | 12 | 12 | 2 |
| `./check.sh --prefix` | [6 including assumptions that become inconsistent](docs/prefix.md) | 2, 3, 4, 5 | 48 | 132 | 12 |

The standard regression runs the seven suites from `--extended` through `--prefix` and the six below.

### Check feature support

| Suite | What it checks |
|---|---|
| [Vectors](docs/vectors.md) · `--vectors-both` | Addition, counting, FIFO occupancy, sign extension, index direction, partial updates and a 65-bit carry. 100 bounded checks on each checker, with 538 witnesses and 68 replay pairs in total. |
| [Operators](docs/operators.md) · `--operators` | Operators, bit widths and signedness, in single expressions and random combinations on every input value. 274 verdicts, 22 native rejections of variable divisors, 1,197 witnesses and 137 replay pairs. |
| [Assertion forms](docs/properties.md) · `--properties` | 49 forms, including `\|->`, `##N` and `disable iff`, on waveforms with known outcomes. 392 verdicts, 2,152 witnesses and 196 replay pairs. It also tracks the known conditions under which the fork misses violations. |
| [State machines](docs/machines.md) | Compare a two-bit register with two single-bit registers, shortest distances and single-bit faults. CI uses eight tables. |
| [Hierarchical labels](docs/hierarchy.md) | The native checker and the upstream shell distinguish identical labels in child instances. The pinned fork rejects these labels. Use `--both` with fork `38d1670` for two CLI verdicts per case. |
| [Time budgets](docs/budget.md) · `--budget` | After a timeout, the native checker keeps its evidence and never reports unchecked samples as safe. 876 checks, counted apart from the shared bounded verdicts. |

With simultaneous requests when full, the vector FIFO replaces one item. The FIFO data test accepts only the read. See the [diagram of both FIFOs](docs/fifo.md#acceptance-and-retention).

The [pinned](versions.json) tools support the following features.

| Feature | Fork CLI | Upstream shell | Native checker | Checked here |
|---|---|---|---|---|
| Bounded checks on scalars and packed vectors | Yes | Yes | Yes | Standard regression compares both checkers |
| Shifts, multiplication, division and remainder | Yes | Yes | Constant divisors only | Check [why native rejects variable divisors](docs/operators.md#operators-the-native-checker-rejects) |
| Sequences decided partway, such as `a \|-> b ##1 c` | [Late or missed](docs/properties.md#a-violation-the-fork-misses) | Same as fork | Yes | Check the original timing differences and [fixed-length rewrites](docs/properties.md#recheck-the-lost-results) |
| Identical labels in child instances | No | Yes | Yes | Standard regression checks native verdicts and upstream evidence |
| Time budget options | No | Yes | Yes | Standard regression checks native [reports after a timeout](docs/budget.md) |
| k-induction | No | Yes | Experimental | Check the native guard proof and optionally verify upstream certificates |
| Invariant search | No | Yes | Experimental | [Independent enumeration for 13 designs](docs/formal-plan.md#check-native-invariants) |
| IC3 proofs | No | Yes | No | Optional external certificate checks |

The simulator and native checker require [different slang revisions](docs/related-repositories.md#pinned-and-latest-revisions). Build each separately.

### Try induction and certificates

Run `python3 guard_proof.py --out runs/guard-01` with `NATIVE` and `KIRIMASIM`. Use `python3 invariant_proof.py --out runs/invariants-01` to check native invariants on 13 designs. The [kirimasim-regress plan](docs/formal-plan.md) combines both experiments with the 42 initial bounded runs.

The [optional induction and IC3 experiment](docs/induction.md) contrasts a one-step failure from an unreachable state, a two-step proof and a real counterexample after reset. Separately built tools check the upstream shell's certificates and counterexamples. Both CLIs still report bounded results. `--all` excludes these experiments.

[State reachability and certificates](docs/ic3.md) uses IC3 to obtain traces for reachable states and invariants for unreachable states. ZIP archives retain the design, models and results for each table so you can recheck the certificates.

[Checking antecedents](docs/vacuity.md) asks whether each FIFO and bus assertion can trigger. The one-entry FIFO reaches every cover but can never trigger the rule for moving a second item.

### Run on GitHub Actions

What [Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml) runs depends on the trigger.

| Trigger | Unit tests | Build and thirteen standard suites | Audit of saved results |
|---|---|---|---|
| Pull request | Yes | No | No |
| Push to `main` that changes a file listed below | Yes | Yes | Ten suites with JUnit reports |
| Push to `main` that changes only other files | No | No | No |
| **Run workflow** button | Yes | Yes | Ten suites with JUnit reports |

The listed files are Python code, RTL, `check.sh`, `formal-plan.toml`, `versions.json`, `docs/baseline.json`, `docs/spec-0.3.ja.md` and the workflow. The build uses the [pinned](versions.json) checkers and simulator.

After the standard suites, full CI checks [the fork workaround](docs/properties.md#recheck-the-lost-results), runs the [three-item plan](docs/formal-plan.md) and audits both proof experiments.

## Inspect results

`--all` creates a directory for each suite, such as `extended/`. For the opening example, look in `runs/ci-local/extended/edge_repeat-d4/native/report.json` for the native result.

| Output | Contents |
|---|---|
| Top-level `summary.md` and `summary.json` | Counts and outcomes by suite. Later suites continue after a failure. |
| Per-suite `summary.json` | Outcome, expectation, first violation or cover hit, exit code, witness count, replays and errors |
| `junit.xml` | Results for each case, backend and depth |
| `CASE-dN/design.sv` | Common input including fault and assumption switches |
| `CASE-dN/informal/report.json` and `CASE-dN/native/report.json` | Verdict and per-property results. The fork writes witnesses in `work/*.vcd` and the native checker embeds `trace` in JSON. |
| `mutant/` and `control/` under each backend, grouped by label for multiple violations | Replay testbench, logs and waves |

The [counterexample walkthrough](docs/regression.md) covers depth boundaries, excessive assumptions and `INCONCLUSIVE`. Logs and waves may contain design data. Git ignores `runs/`.

### Recheck saved results

For saved runs with both checkers and the simulator, you only need Python and the matching test code.

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 audit_results.py vectors-both runs/ci-local/vectors-both
python3 audit_results.py bus runs/ci-local/bus --summary-only
python3 audit_sweep.py --stop 8 runs/ci-local/machines
```

[audit_results.py](audit_results.py) recomputes expectations and checks summaries, JUnit, input RTL, per-property reports and witnesses, replay RTL and testbenches, diagnostics and both waveforms. For runs saved with `--vectors` it checks the recorded native exit code, rejection reason and absence of a verdict. `--summary-only` checks just the summary and JUnit. Match [custom depths](docs/bounds.md) to the saved run. Use [audit_sweep.py](docs/machines.md) for generated cases.

## Scope and license

Both checkers have been cross-checked on single-clock synchronous designs with scalar and packed vector signals. A bounded result leaves later samples open. We keep [initial validation](docs/validation.md) and [current results](docs/results.md) separately. See the [specification](docs/spec.md) for the shared contract and unbounded proofs, and the [handoff](HANDOFF.md) for development notes.

New work in this repository uses [Apache-2.0 WITH LLVM-exception](LICENSE). External engine sources and executables are distributed separately.
