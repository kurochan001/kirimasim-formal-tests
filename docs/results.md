# Results and reproduction

[日本語](results.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Related repositories](related-repositories.md) · [Glossary](glossary.md) · [FAQ](faq.md) · [Shared specification 0.2](spec.md)

These measurements are from December 16, 2026, except for the [standard regression on December 23](#december-23-native-vectors-and-hierarchy). The December 16 runs used native [f65afec](https://github.com/kurochan001/kirimasim-formal-native/commit/f65afec49817a448f8f26a2288328f5b5fc9e199), which was the pinned revision at the time. The [initial 42 runs](validation.md) remain a separate record. Standard CI and the all-depth sweep overlap, so we report their counts separately.

| Question | Record | Counting unit |
|---|---|---|
| Did the regular suites pass? | [Standard regression](#standard-regression) | Bounded checks, unsupported-input rejections and shell probes counted separately |
| How do verdicts change with depth? | [All depths](#all-depths) | Case, depth and backend |
| How many distinct faults were tested? | [Generated tables](#generated-transition-tables) | Table and changed bit, excluding controls and duplicate backends |
| Is each state reachable? | [IC3](#ic3-certificates-and-traces) | Transition table and target state |

## Standard regression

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

### Comparison builds

On macOS arm64 we combined [fork 8cc1215](https://github.com/kurochan001/kirimasim-formal/commit/8cc12152f4d1ff3f4ee51ffefc796ae7693ada7e), [native ccab7a2](https://github.com/kurochan001/kirimasim-formal-native/commit/ccab7a2e9ebba880eaf019edd54daff927a8ccb6) and [kirimasim 0.6.2 dd31846](https://github.com/kurochan001/kirimasim/commit/dd31846ae5478205726ec67747fafb3d396b7a4b). The simulator used its specified slang revision `6a300f1`.

With the [tests at 0e9f78f](https://github.com/kurochan001/kirimasim-formal-tests/commit/0e9f78fd7e605500d0d66429df20e11124817755), all ten suites matched the pinned outcomes and counts. We audited saved RTL, witnesses and replays for eight individual suites. Separately, the induction and IC3 examples each had one proof and two traces checked externally. The CI pins did not change in this comparison.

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

[Set the executable paths](../README.md#use-prebuilt-tools). This long run keeps RTL, evidence and replay waves at every depth. For a first run, `./check.sh --all` covers the standard scope.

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

Native rejections have no bounded verdict, so this sweep establishes no vector agreement. With the current native pin, replace `vectors` with `vectors-both` in the loop above. The deeper `vectors-both` sweep has not been run. The standard regression covers depths 2–6.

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
