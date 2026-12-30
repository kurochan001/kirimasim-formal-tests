# Results and reproduction

[日本語](results.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Related repositories](related-repositories.md) · [Glossary](glossary.md) · [FAQ](faq.md) · [Shared specification 0.2](spec.md)

**December 30, 2026** · On both [Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) and macOS arm64, the 13 suites with the [pinned tools](../versions.json) produced 1,572 bounded checks, 7,045 witnesses and 715 replay pairs. The [fork update](#december-30-hierarchical-labels-on-the-newer-fork) brings hierarchy verdicts from both CLIs into the totals.

[Earlier runs and archived results](history.md) cover the initial 42 runs and the large experiments. The all-depth sweep, generated tables and IC3 measurements date from December 16, when the native pin was [f65afec](https://github.com/kurochan001/kirimasim-formal-native/commit/f65afec49817a448f8f26a2288328f5b5fc9e199).

| Question | Record | Counting unit |
|---|---|---|
| Did the regular suites pass? | [Standard regression](#standard-regression) | Bounded checks, unsupported-input rejections and shell probes counted separately |
| How do verdicts change with depth? | [All depths](#all-depths) | Case, depth and backend |
| How many distinct faults were tested? | [Generated tables](#generated-transition-tables) | Table and changed bit, excluding controls and duplicate backends |
| Is each state reachable? | [IC3](#ic3-certificates-and-traces) | Transition table and target state |

## Standard regression

| Date | Record | Unit tests | Bounded checks | Rejection tests | Witnesses | Replay pairs |
|---|---|---:|---:|---:|---:|---:|
| December 13 | [First 42 runs](validation.md) | 9 | 42 | 0 | 26 | 6 |
| December 15 | [CI at 53b1876](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49419457007) | 30 | 120 | 0 | 164 | 36 |
| December 16 | [CI at 0e9f78f](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49773650383) | 112 | 782 | 100 | 3,363 | 332 |
| December 23 | [CI at 21831dc](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) | 115 | 894 | 0 | 3,664 | 374 |
| December 23 | [CI at a07b4cb](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51237981419) | 153 | 1,462 | 120 | 6,487 | 658 |
| December 30 | [macOS arm64](results-2026-12-30.json) | 156 | 1,560 | 22 | 7,013 | 707 |
| December 30 | [CI at 6167455](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52629131046) | 166 | 1,560 | 22 | 7,013 | 707 |
| December 30 | [CI at ce7083f](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52638697462) | 178 | 1,560 | 22 | 7,013 | 707 |
| December 30 | [CI at 7c8abd9](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) | 181 | 1,560 | 22 | 7,013 | 707 |
| December 30 | [macOS arm64, both hierarchy CLIs](results-hierarchy-both-2026-12-30.json) | 187 | 1,572 | 22 | 7,045 | 715 |
| December 30 | [CI at b440d75](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) | 187 | 1,572 | 22 | 7,045 | 715 |

The table excludes legacy shell probes, 876 [time budget checks](budget.md), two [generate checks](running.md#check-generate-conditions), 30 split probes and the three formal plan items.

The December 30 verdicts before and after the fork update are shown below. Each `FAILED` verdict detected an intentional violation.

| Fork | BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT |
|---|---:|---:|---:|---:|---:|
| `97fcdeb` | 505 | 6 | 681 | 338 | 30 |
| `38d1670` | 507 | 6 | 687 | 342 | 30 |

<details>
<summary>Verdicts and replay counts by suite for the current pins</summary>

| Suite | Bounded checks | BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT | Witnesses | Replay pairs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [extended](regression.md) | 120 | 36 | 6 | 36 | 34 | 8 | 164 | 36 |
| [fifo](fifo.md) | 176 | 12 | 0 | 78 | 86 | 0 | 752 | 78 |
| [bus](bus.md) | 168 | 24 | 0 | 72 | 72 | 0 | 1,272 | 72 |
| [burst](burst.md) | 70 | 10 | 0 | 28 | 32 | 0 | 362 | 34 |
| [reset](reset.md) | 40 | 8 | 0 | 28 | 4 | 0 | 232 | 40 |
| [bounds](bounds.md) | 12 | 2 | 0 | 2 | 8 | 0 | 12 | 2 |
| [prefix](prefix.md) | 48 | 4 | 0 | 8 | 14 | 22 | 132 | 12 |
| [vectors-both](vectors.md) | 200 | 70 | 0 | 66 | 64 | 0 | 538 | 68 |
| [operators](operators.md) | 274 | 137 | 0 | 137 | 0 | 0 | 1,197 | 137 |
| [properties](properties.md) | 392 | 194 | 0 | 196 | 2 | 0 | 2,152 | 196 |
| [machines](machines.md) | 48 | 6 | 0 | 24 | 18 | 0 | 168 | 24 |
| [hierarchy-both](hierarchy.md) | 24 | 4 | 0 | 12 | 8 | 0 | 64 | 16 |
| **Total** | **1,572** | **507** | **6** | **687** | **342** | **30** | **7,045** | **715** |

The 22 rejections in `operators` are counted separately from bounded verdicts.

</details>

### December 30, hierarchical labels on the newer fork

The current pins are fork `38d1670`, svlang `6c25f24`, native `ea9a90e` and kirimasim 0.7.5. On macOS arm64 we used a local source build of the same svlang revision. The `./check.sh --all` summary matched the [comparison run saved with `--hierarchy-both`](results-hierarchy-both-2026-12-30.json) before the update. We also checked the ten JUnit archives, hierarchy evidence, time budgets, fixed-length rewrites and all three plan items.

The [hierarchy suite](hierarchy.md) now includes shared verdicts for all 12 cases previously counted as separate shell probes. These add 32 witnesses and eight replay pairs. The other 12 suite totals stayed the same, including the known discrepancies in [assertion forms](properties.md).

We separately ran the [generate example from fork issue 8](https://github.com/kurochan001/kirimasim-formal/issues/8) at depth 4. The earlier fork `97fcdeb` exited with code 3. Fork `38d1670` reported `cp_one`, `counts[2].cp` and `counts[3].cp` as `COVERED` at sample 0. The three VCDs showed `rst_n=1` and counter values of 1, 2 and 3 respectively.

At depth 5, the [generate condition with `inside` from fork issue 10](https://github.com/kurochan001/kirimasim-formal/issues/10) produced an incorrect `BOUNDED_SAFE` on the earlier fork. The current CLI rejects the input with exit code 2 and issues no verdict. Explicit comparisons expose the failure at sample 1. The [regression for issue 2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2) checks both inputs.

### December 30, native coverage

[Ubuntu 24.04 CI at 94406ee](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52627431972) matched the macOS counts. [CI at 6167455](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52629131046) passed all 166 unit tests, 13 suites, 10 offline JUnit suite audits and the separate [formal plan](formal-plan.md), including the guard proof audit. The plan adds no runs to the bounded totals.

[The local run](results-2026-12-30.json) at `94406ee` on macOS arm64 passed 156 unit tests, all 13 suites and offline audits of all 10 JUnit suites. It used the existing fork binaries, a clean build of native `ea9a90e` and the kirimasim 0.7.5 release. Compared with December 23, 98 native rejections became bounded checks. The generated RTL stayed the same.

| Suite | Bounded | Native rejections | Witnesses | Replay pairs |
|---|---:|---:|---:|---:|
| Operators | 274 | 22 | 1,197 | 137 |
| Assertion forms | 392 | 0 | 2,152 | 196 |
| Other bounded suites | 894 | 0 | 3,664 | 374 |
| **Total** | **1,560** | **22** | **7,013** | **707** |

Counts exclude 12 upstream hierarchy probes and 876 budget checks, including 25 rejected options. The 42 known fork differences remain. For saved December 23 operator and assertion results use `python3 audit_results.py operators DIR --native-2d85e59` or substitute `properties`.

With both 0.7.4 and 0.7.5, all 42 initial checks, their six replay pairs and all 12 hierarchy probes passed. From 0.7.5 the simulator appends the assertion label to the scope. The runner reads the version banner, checks the RTL line and retains the full instance path.

#### Independent proof and plan

[Linux CI at ce7083f](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52638697462) passed the same 13 suites and ten saved-result audits. Its 30 split probes, three plan items and two proof audits matched the local run. In a separate local export of 3,136 assertion and cover records, all 133 fork discrepancies were marked `unknown`. Each corresponding native observation had a checked witness.

On December 30 at `ce7083f`, macOS arm64 passed 178 unit tests and all 19 rules of the [three-item plan](formal-plan.md). The new invariant run checked 36 configurations of 13 designs. Fifteen configurations gave 52 independently checked assertions. The other 21 produced 22 replay pairs, including both failures of `count_both`. For each of the 52 assertions we also found a reachable state and legal input where substituting an incorrect successor could violate the assertion.

As an additional local check, Yices 2.7.0 returned `unsat` for all 99 saved queries. The new run contributed 15 initiation, 15 closure, 52 exclusion and 15 continuation queries. The guard induction experiment contributed two continuation queries. These counts exclude the base and step searches. The experiments overlap and are separate from the bounded totals.

The [split checks](properties.md#recheck-the-lost-results) recovered seven failures and three cover hits lost to `disable iff`. The two audits rejected all ten independent edits to saved copies. Seven changed the design, invariant, target label, closure query, initial state, replay waveform or manifest. Three changed the split RTL, a split witness or the loss count.

On December 30 the [two-item plan](formal-plan.md) at `6167455` passed all nine rules on macOS arm64. Unit tests passed 166/166. The initial runs gave 210 property records, including 38 unknowns. Seven rules passed and 203 checks were recorded as observations. The other two rules checked the guard proof and the replayed violation. Raising the required IRQ depth from 3 to 4 rejected both depth-3 results. The guard audit rejected six independent changes to the RTL, induction result, violation sample, replay diagnostic, continuation file and formal manifest.

For the same guard design, [external checks](induction.md) also verified the upstream K = 2 certificate and the IC3 invariant. Each experiment verified an antecedent trace and a counterexample. These experiments overlap the plan and are separate from the totals above.

### December 16, ten suites with the pinned tools

[GitHub Actions on Ubuntu 24.04 at 0e9f78f](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/49773650383) passed 112 unit tests. Counts for all ten suites matched macOS arm64. Direct upstream shell probes are separate from the CLI checks.

| Check | Matched | Witnesses | Mutant and control replay pairs |
|---|---:|---:|---:|
| Bounded checks on both engines, vectors on the fork only | 782 | 3,363 | 332 |
| Explicit native rejection of vectors | 100 | 0 | 0 |
| Upstream shell hierarchy probes | 12 | 32 | 8 |

Bounded checks include 48 runs on the first eight [state machine tables](machines.md). The [hierarchy probes](hierarchy.md) also verify the limitations of both CLIs. [External induction and IC3 checks](induction.md) are optional.

### December 23, native vectors and hierarchy

The [native pin](../versions.json) moved from f65afec to [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c). The other pins are unchanged. [GitHub Actions on Ubuntu 24.04 at 21831dc](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) passed 115 unit tests and all ten suites, then audited the eight with JUnit reports. The standard regression now requires native verdicts for [vectors](vectors.md) and [hierarchical labels](hierarchy.md) in place of the rejection tests.

| Check | Matched | Witnesses | Mutant and control replay pairs |
|---|---:|---:|---:|
| Bounded checks on both engines, hierarchical labels on the native checker only | 894 | 3,664 | 374 |
| Upstream shell hierarchy probes | 12 | 32 | 8 |

The increase of 112 bounded checks consists of 100 native vector checks and 12 native hierarchy checks.

Counts by suite are the same as in the [next section's table](#december-23-budgets-operators-and-assertion-forms), which adds the `operators` and `properties` rows.

### December 23, budgets, operators and assertion forms

Three suites were added: [time budgets](budget.md), [operators](operators.md) and [assertion forms](properties.md). The pins did not change. [GitHub Actions on Ubuntu 24.04 at a07b4cb](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51237981419) passed 153 unit tests and all thirteen suites, then audited the ten with JUnit reports.

| Check | Matched | Witnesses | Mutant and control replay pairs |
|---|---:|---:|---:|
| Bounded checks on both engines, hierarchical labels on the native checker only | 1,462 | 6,487 | 658 |
| Native rejection of unsupported operators and assertion forms | 120 | 0 | 0 |
| Native time budgets, draft 0.3 | 876 | 1,741 | 3 |
| Upstream shell hierarchy probes | 12 | 32 | 8 |

The increase of 568 bounded checks consists of 256 for operators and 312 for assertion forms. On the pinned fork, results were [late or missing](properties.md#a-violation-the-fork-misses) on exactly the 42 predicted designs.

[![Stacked bars of 1,462 bounded checks in twelve suites. 456 BOUNDED_SAFE, 6 COVERED, 632 FAILED, 338 INCONCLUSIVE and 30 INCONSISTENT.](diagrams/suite-verdicts.svg)](diagrams/suite-verdicts.svg)

| Suite | Bounded checks | BOUNDED_SAFE | COVERED | FAILED | INCONCLUSIVE | INCONSISTENT | Witnesses | Replay pairs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [extended](regression.md) | 120 | 36 | 6 | 36 | 34 | 8 | 164 | 36 |
| [fifo](fifo.md) | 176 | 12 | 0 | 78 | 86 | 0 | 752 | 78 |
| [bus](bus.md) | 168 | 24 | 0 | 72 | 72 | 0 | 1,272 | 72 |
| [burst](burst.md) | 70 | 10 | 0 | 28 | 32 | 0 | 362 | 34 |
| [reset](reset.md) | 40 | 8 | 0 | 28 | 4 | 0 | 232 | 40 |
| [bounds](bounds.md) | 12 | 2 | 0 | 2 | 8 | 0 | 12 | 2 |
| [prefix](prefix.md) | 48 | 4 | 0 | 8 | 14 | 22 | 132 | 12 |
| [vectors-both](vectors.md) | 200 | 70 | 0 | 66 | 64 | 0 | 538 | 68 |
| [operators](operators.md) | 256 | 128 | 0 | 128 | 0 | 0 | 1,119 | 128 |
| [properties](properties.md) | 312 | 154 | 0 | 156 | 2 | 0 | 1,704 | 156 |
| [machines](machines.md) | 48 | 6 | 0 | 24 | 18 | 0 | 168 | 24 |
| [hierarchy](hierarchy.md) | 12 | 2 | 0 | 6 | 4 | 0 | 32 | 8 |
| **Total** | **1,462** | **456** | **6** | **632** | **338** | **30** | **6,487** | **658** |

Every count matched its expectation. `FAILED` means an intended fault was found. `INCONCLUSIVE` marks cases where the depth is too short or an assumption is too strong to reach a cover. `hierarchy` counts the 12 native checks and leaves out the upstream shell probes. The two `INCONCLUSIVE` checks in `properties` are covers that the fork misses through a [known bug](properties.md#how-the-forks-differences-are-handled).

### Comparison builds

On macOS arm64 we combined [fork 8cc1215](https://github.com/kurochan001/kirimasim-formal/commit/8cc12152f4d1ff3f4ee51ffefc796ae7693ada7e), [native ccab7a2](https://github.com/kurochan001/kirimasim-formal-native/commit/ccab7a2e9ebba880eaf019edd54daff927a8ccb6) and [kirimasim 0.6.2 dd31846](https://github.com/kurochan001/kirimasim/commit/dd31846ae5478205726ec67747fafb3d396b7a4b). The simulator used its specified slang revision `6a300f1`.

With the [tests at 0e9f78f](https://github.com/kurochan001/kirimasim-formal-tests/commit/0e9f78fd7e605500d0d66429df20e11124817755), all ten suites matched the pinned outcomes and counts. We audited saved RTL, witnesses and replays for eight individual suites. Separately, the induction and IC3 examples each had one proof and two traces checked externally. The CI pins did not change in this comparison.

On December 23 we ran all ten suites on macOS arm64 with [native fdd9e17](https://github.com/kurochan001/kirimasim-formal-native/commit/fdd9e17) and [kirimasim 0.7.1 053feada](https://github.com/kurochan001/kirimasim/commit/053feadaa250). All 894 bounded checks and the counts for each suite matched CI with the pinned tools. The source of [2c1c9da](https://github.com/kurochan001/kirimasim-formal-native/commit/2c1c9da) on the native `main` branch is identical to fdd9e17. The fork was a local build whose source we did not match to the pin, so treat this run as supplementary.

## All depths

On macOS arm64 with the checkers and simulator pinned on December 16, we ran each depth from 2 through 256 separately for every case. Across 80 cases × 255 depths × 2 checkers there were **zero mismatches in 40,800 runs**. Each shorter depth had its own run. We audited all saved outputs with [audit_results.py](../audit_results.py).

| Suite | Cases | Bounded checks | Rejection tests | Witnesses | Replay pairs |
|---|---:|---:|---:|---:|---:|
| [Extended](regression.md) | 15 | 7,650 | 0 | 13,216 | 3,550 |
| [FIFO data](fifo.md) | 11 | 5,610 | 0 | 30,880 | 3,536 |
| [Bus](bus.md) | 14 | 7,140 | 0 | 65,776 | 5,032 |
| [Read bursts](burst.md) | 7 | 3,570 | 0 | 27,362 | 3,034 |
| [Initial state and reset](reset.md) | 5 | 2,550 | 0 | 15,794 | 3,052 |
| [Depth limit](bounds.md) | 2 | 1,020 | 0 | 12 | 2 |
| [Assumption conflicts](prefix.md) | 6 | 3,060 | 0 | 9,670 | 1,016 |
| [Vectors](vectors.md) | 20 | 5,100 | 5,100 | 19,519 | 3,284 |
| **Total** | **80** | **35,700** | **5,100** | **182,229** | **22,506** |

The 35,700 bounded results comprised 7,621 BOUNDED_SAFE, 20,227 FAILED, 4,804 INCONCLUSIVE, 2,540 INCONSISTENT and 508 COVERED. FAILED means a checker detected an intended violation. Replay pairs exceed FAILED verdicts because a run can break multiple properties or find violations before assumptions become inconsistent.

We repeated and audited all 40,800 runs with the [comparison builds](#comparison-builds). All eight suites matched the pinned `summary.json` contents, including first samples per property, and the exact bytes of `junit.xml`. Inputs may have multiple solutions, so each waveform was checked independently against the design and property. See `comparison` in the [machine-readable summary](depths-2026-12-16.json) for sources and binaries.

### Reproduce the sweep

**This loop reproduces the December 16 run.** With the current pins, change `vectors` to `vectors-both` in the loop. [Set the executable paths](../README.md#use-prebuilt-tools). This long run keeps RTL, evidence and replay waves at every depth. For a first run, `./check.sh --all` covers the standard scope.

```bash
set -eu
root="runs/depths-$(date -u +%Y%m%dT%H%M%SZ)-$$"
for suite in extended fifo bus burst reset bounds prefix vectors; do
  python3 run.py "--$suite" --depths 2..256 \
    --informal "$INFORMAL" --native "$NATIVE" --sim "$KIRIMASIM" --out "$root/$suite"
  python3 audit_results.py "$suite" "$root/$suite" --depths 2..256
done
```

The [summary](depths-2026-12-16.json) records source revisions, executable hashes, counts and verdicts by suite. `summary_sha256` hashes each parsed `summary.json` after normalizing key order and whitespace with Python's `json.dumps(data, sort_keys=True, separators=(',', ':')).encode()`. `junit_sha256` hashes the file directly. On a new system, validate each result against expectations even if binary or waveform hashes differ.

Native rejections have no bounded verdict, so this sweep establishes no vector agreement. The deeper `vectors-both` sweep has not been run. The standard regression covers depths 2–6.

## Generated transition tables

We compared controls and single-bit mutants of [four-state transition tables](machines.md) at depth 6. Both pinned campaigns had zero mismatches. Waves for successful tables were checked during the run. Saved records support later checks of ranges, verdicts and observation times.

| Scope sent to checkers | Bounded checks | Witnesses | Replay pairs |
|---|---:|---:|---:|
| All 65,536 tables, one position each | 393,216 | 1,421,346 | 157,674 |
| [First 4,096 tables, 16 positions each](machines.md#measurements-for-the-first-4096-tables) | 208,896 | 829,350 | 157,932 |

Each campaign used 65,536 table and bit pairs. All 4,096 overlapping records agreed. Of 126,976 distinct pairs, 101,941 produced violations. The [reference calculation](machines.md#reference-calculation-for-every-position) covered all 1,048,576 pairs.

**In 27,423 tables in the one-flip campaign, we detected an incorrect transition despite identical reachable states and first visit times.** In [table 78dc](machines.md#matching-first-visits-can-hide-a-bad-transition) the designs diverge at sample 4.

## IC3 certificates and traces

- Across [four states for all 65,536 tables](ic3.md#results-across-all-65536-tables), we confirmed 210,688 reachable and 51,456 unreachable targets, then rechecked every saved witness and certificate externally. Each single-bit mutant's reachable set also matched the IC3 result for the corresponding modified table.
- In the [FIFO and bus premise checks](vacuity.md), 47 of 48 assertions could trigger under normal reset. Only five could trigger under continuous reset.

These are separate upstream shell experiments. External checkers validate bit-level models. The translation from RTL has no independent proof here.

The [state machine summary](machines-2026-12-16.json) records revisions, executable hashes, ranges and counts for bounded checks and IC3. `results_jsonl_sha256` hashes the raw record file for each partition. IC3 records include ZIP hashes. Archive timestamps and paths vary by environment, so reruns compare individual evidence and verdicts.
