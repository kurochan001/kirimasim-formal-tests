# Running the standard regression

[日本語](running.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Results](results.md) · [Earlier runs](history.md)

[Set the executable paths](../README.md#use-prebuilt-tools) and run `./check.sh --all runs/ci-local` from the repository root. Choose a fresh output directory. `check.sh` runs the unit tests before launching the selected suites.

| Variable | Default in `check.sh` | Details |
|---|---|---|
| `INFORMAL` | `../kirimasim-formal/target/release/kirimasim-formal` | Keep upstream `informal` in the same directory |
| `NATIVE` | `../kirimasim-formal-native/build/kirimasim-formal-native` | Adjust for a different build directory |
| `KIRIMASIM` | Skip replay in individual bounded suites | Required for `--all`, state machines, hierarchy and budgets |

## Choose an individual suite

Use `./check.sh` before a standalone option. Replay counts assume `KIRIMASIM` is set. A pair runs the faulty and correct designs once each. The extended suite includes the 42 initial runs, which count only once in `--all`.

| Command | Cases | Depths | Runs across both checkers | Witnesses | Replay pairs |
|---|---|---|---:|---:|---:|
| `./check.sh` | 7 interrupt and single-entry buffer cases | 2, 3, 5 | 42 | 26 | 6 |
| `./check.sh --extended` | [15 including a register and edge detector](regression.md) | 2, 3, 4, 5 | 120 | 164 | 36 |
| `./check.sh --fifo` | [11 with one-bit data and 1 or 3 entries](fifo.md) | 2, 3, 4, 5, 6, 8, 9, 10 | 176 | 752 | 78 |
| `./check.sh --bus` | [14 with independent channels and delays of 0 or 2](bus.md) | 3, 4, 5, 6, 7, 12 | 168 | 1,272 | 72 |
| `./check.sh --burst` | [7 for read ordering and the final beat](burst.md) | 2, 3, 4, 5, 12 | 70 | 362 | 34 |
| `./check.sh --reset` | [5 covering four power-up states and missing resets](reset.md) | 2, 3, 4, 5 | 40 | 232 | 40 |
| `./check.sh --bounds` | [2 for a counter at the depth limit](bounds.md) | 254, 255, 256 | 12 | 12 | 2 |
| `./check.sh --prefix` | [6 including assumptions that become inconsistent](prefix.md) | 2, 3, 4, 5 | 48 | 132 | 12 |

The standard regression runs the seven suites from `--extended` through `--prefix` and the six below.

## Check feature support

| Suite | What it checks |
|---|---|
| [Vectors](vectors.md) · `--vectors-both` | Addition, counting, FIFO occupancy, sign extension, index direction, partial updates and a 65-bit carry. 100 bounded checks on each checker, with 538 witnesses and 68 replay pairs in total. |
| [Operators](operators.md) · `--operators` | Operators, bit widths and signedness, in single expressions and random combinations on every input value. 274 verdicts, 22 native rejections of variable divisors, 1,197 witnesses and 137 replay pairs. |
| [Assertion forms](properties.md) · `--properties` | 49 forms, including `\|->`, `##N` and `disable iff`, on waveforms with known outcomes. 392 verdicts, 2,152 witnesses and 196 replay pairs. It also tracks the known conditions under which the fork misses violations. |
| [State machines](machines.md) · `python3 sweep.py --stop 8 --out runs/machines-01` | Compare a two-bit register with two single-bit registers, shortest distances and single-bit faults. CI checks the first eight tables with 48 bounded checks, 168 witnesses and 24 replay pairs. |
| [Hierarchical labels](hierarchy.md) · `python3 hierarchy.py --both --out runs/hierarchy-01` | Distinguish identical labels in child instances. The two checkers produce 24 verdicts, 64 witnesses and 16 replay pairs. We cross-check the fork’s inventory and raw report and count each witness once. |
| [Time budgets](budget.md) · `--budget` | After a timeout, the native checker keeps its evidence and never reports unchecked samples as safe. 876 checks, counted apart from the shared bounded verdicts. |

With simultaneous requests when full, the vector FIFO replaces one item. The FIFO data test accepts only the read. See the [diagram of both FIFOs](fifo.md#acceptance-and-retention).

The [pinned](../versions.json) tools support the following features.

| Feature | Fork CLI | Upstream shell | Native checker | Checked here |
|---|---|---|---|---|
| Bounded checks on scalars and packed vectors | Yes | Yes | Yes | Standard regression compares both checkers |
| Shifts, multiplication, division and remainder | Yes | Yes | Constant divisors only | Check [why native rejects variable divisors](operators.md#operators-the-native-checker-rejects) |
| Sequences decided partway, such as `a \|-> b ##1 c` | [Late or missed](properties.md#a-violation-the-fork-misses) | Same as fork | Yes | Check the original timing differences and [fixed-length rewrites](properties.md#recheck-the-lost-results) |
| Identical labels in child instances | Yes | Yes | Yes | Check both CLI verdicts and the upstream shell evidence |
| Time budget options | No | Yes | Yes | Standard regression checks native [reports after a timeout](budget.md) |
| k-induction | No | Yes | Experimental | Check the native guard proof and optionally verify upstream certificates |
| Invariant search | No | Yes | Experimental | [Independent enumeration for 13 designs](formal-plan.md#check-native-invariants) |
| IC3 proofs | No | Yes | No | Optional external certificate checks |

The simulator and native checker require [different slang revisions](related-repositories.md#pinned-and-latest-revisions). Build each separately.

## Try induction and certificates

Run `python3 guard_proof.py --out runs/guard-01` with `NATIVE` and `KIRIMASIM`. Use `python3 invariant_proof.py --out runs/invariants-01` to check native invariants on 13 designs. The [kirimasim-regress plan](formal-plan.md) combines both experiments with the 42 initial bounded runs.

The [optional induction and IC3 experiment](induction.md) contrasts a one-step failure from an unreachable state, a two-step proof and a real counterexample after reset. Separately built tools check the upstream shell's certificates and counterexamples. Both CLIs still report bounded results. `--all` excludes these experiments.

[State reachability and certificates](ic3.md) uses IC3 to obtain traces for reachable states and invariants for unreachable states. ZIP archives retain the design, models and results for each table so you can recheck the certificates.

[Checking antecedents](vacuity.md) asks whether each FIFO and bus assertion can trigger. The one-entry FIFO reaches every cover but can never trigger the rule for moving a second item.

## Check generate conditions

Set `INFORMAL` to the pinned fork. In the [test circuit](../rtl/generate_inside.sv), `N = 2`, so the first clock edge sets `q` from 0 to 1 and `ap_low` fails at sample 1. The [script](../generate_check.py) checks two inputs at depth 5 that differ only in the condition. CI runs this pair separately from the 13 suites.

```bash
python3 generate_check.py --out runs/generate-01
python3 generate_check.py --audit runs/generate-01
```

| Condition | Expected result |
|---|---|
| `N inside {2, 3}` | The specific unsupported-condition diagnostic and exit 2. Neither `report.json` nor `raw.json` is written. |
| `N == 2 \|\| N == 3` | Exit 1, `ap_low` reports `FAILED` at sample 1. The VCD must confirm the transition of `q`. |

The earlier fork dropped the branch and returned an incorrect `BOUNDED_SAFE` verdict on the original input. The guard in [issue 2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2) runs in the fork CLI. Use explicit comparisons when calling the upstream shell directly. The offline `--audit` compares the input and saved designs, exit codes, diagnostics, verdict and waveform.

## Run on GitHub Actions

What [Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml) runs depends on the trigger.

| Trigger | Unit tests | Build and thirteen standard suites | Audit of saved results |
|---|---|---|---|
| Pull request | Yes | No | No |
| Push to `main` that changes a file listed below | Yes | Yes | Ten JUnit suites, hierarchy, generate, split probes and two proof experiments |
| Push to `main` that changes only other files | No | No | No |
| **Run workflow** button | Yes | Yes | Ten JUnit suites, hierarchy, generate, split probes and two proof experiments |

The listed files are Python code, RTL, `check.sh`, `formal-plan.toml`, `versions.json`, `docs/baseline.json`, `docs/spec-0.3.ja.md` and the workflow. The build uses the [pinned](../versions.json) checkers and simulator.

During the standard regression [regression.py](../regression.py) also audits the hierarchy archive, generated test counts and budget records. After the standard suites, full CI checks [the fork workaround](properties.md#recheck-the-lost-results), runs the [three-item plan](formal-plan.md) and audits both proof experiments.

## Inspect results

`--all` creates a directory for each suite, such as `extended/`. For the [edge detector example](regression.md), look in `runs/ci-local/extended/edge_repeat-d4/native/report.json` for the native result.

| Output | Contents |
|---|---|
| Top-level `summary.md` and `summary.json` | Counts and outcomes by suite. Later suites continue after a failure. |
| Per-suite `summary.json` | Outcome, expectation, first violation or cover hit, exit code, witness count, replays and errors |
| `junit.xml` | Results for each case, backend and depth |
| `CASE-dN/design.sv` | Common input including fault and assumption switches |
| `CASE-dN/informal/report.json` and `CASE-dN/native/report.json` | Verdict and per-property results. The fork writes witnesses in `work/*.vcd` and the native checker embeds `trace` in JSON. |
| `mutant/` and `control/` under each backend, grouped by label for multiple violations | Replay testbench, logs and waves |

The [counterexample walkthrough](regression.md) covers depth boundaries, excessive assumptions and `INCONCLUSIVE`. Logs and waves may contain design data. Git ignores `runs/`.

## Recheck saved results

For saved runs with both checkers and the simulator, you only need Python and the matching test code.

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 audit_results.py vectors-both runs/ci-local/vectors-both
python3 audit_results.py bus runs/ci-local/bus --summary-only
python3 audit_sweep.py --stop 8 runs/ci-local/machines
python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both
python3 budget.py --audit runs/ci-local/budget
```

[audit_results.py](../audit_results.py) recomputes expectations and checks summaries, JUnit, input RTL, per-property reports and witnesses, replay RTL and testbenches, diagnostics and both waveforms. `--summary-only` checks just the summary and JUnit. Match [custom depths](bounds.md) to the saved run. Use [audit_sweep.py](machines.md) for generated cases.

See [earlier runs](history.md) to audit legacy hierarchy output. Audit trusted local records. These checks compare recorded exit codes with expectations. They cannot rerun the original processes or authenticate the source of the records.
