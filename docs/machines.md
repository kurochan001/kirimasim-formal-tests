# Generated tests for four-state transition tables

[日本語](machines.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

We encode the same transitions as [two designs](../machines.py). The fork checks `packed_fsm` with two-bit `q`. Both checkers run `split_fsm` with individual high and low bits `hi` and `lo`. The scalar encoding lets the native checker verify the same transitions and arrival times. We designed the sweep when the native checker still rejected [vectors](vectors.md), so it receives only `split_fsm`.

## Run the tests

[Set the executable paths](../README.md#use-prebuilt-tools) for `INFORMAL`, `NATIVE` and `KIRIMASIM`. Every counterexample requires four-state replay.

```bash
python3 sweep.py --stop 8 --out runs/machines-01
python3 sweep.py --start 8 --stop 256 --seconds 600 --out runs/machines-02
```

The first command runs eight tables, the same 48 bounded checks as CI. The second covers indices 8 through 255 and finishes the current table if elapsed time exceeds 600 seconds. Choose fresh output directories. Use `--stop 65536` for all tables. This can take several hours or more.

| Output | Contents |
|---|---|
| `summary.json` | Status, range, `next_index`, seconds elapsed, check, witness and replay counts, executable and source SHA-256 hashes |
| `results.jsonl` | One row per table with index, transitions, flipped bit, expected status, first hit and failure samples and mismatch count |
| `failure-INDEX/` | Original and mutated designs for a failing table, logs, outputs from each backend and `results.json` |

`complete` (exit 0) covers the requested range. `failed` (1) indicates a mismatch. `partial` (2) means the budget expired. Resume a partial run with `next_index` as `--start` and a new directory. To reproduce a failure use the index from `failure-INDEX` as the start and one greater as `--stop`. Large intermediate files for successful tables are discarded as the run progresses.

## Audit multiple runs

```bash
python3 audit_sweep.py --stop 8 runs/machines-01
# For runs split into [0, 32768) and [32768, 65536)
python3 audit_sweep.py runs/first-half runs/second-half
```

[audit_sweep.py](../audit_sweep.py) checks that the requested range is covered exactly once and recorded executable and source hashes match across runs. It regenerates each table, mutation position, observation times and verdicts and checks totals. The default is all 65,536 tables. Combine a partial run with its continuation. Running jobs, failures, gaps, duplicates and inconsistent builds fail the audit. VCDs were checked during generation and are excluded from the summary audit.

## Flip each of 16 bits separately

```bash
python3 sweep.py --all-flips --stop 2 --out runs/flips
python3 audit_sweep.py --all-flips --stop 2 runs/flips
```

| Option | Versions per table | Runs per table | Measured range | Measured runs |
|---|---|---:|---|---:|
| None | Control and one mutant with a selected bit flipped | 6 | All 65,536 tables | 393,216 |
| `--all-flips` | Control and 16 mutants, one per bit position | 51 | First 4,096 tables | 208,896 |

Each version gets three checks. `packed_fsm` runs on the fork and `split_fsm` on both checkers. Replay every counterexample on both the mutant and control as usual. Budget stops occur only between tables.

Each table's `mutations` in `results.jsonl` contains 16 entries in bit order. Pass `--all-flips` to the auditor as well. It detects mixed modes, missing or duplicate entries and incorrect order.

### Measurements for the first 4,096 tables

On December 16, 2026, we exercised all 16 positions in each of the first 4,096 tables. Including controls, 208,896 runs produced zero mismatches, 829,350 witnesses and 157,932 replay pairs. Of 65,536 mutations, 52,644 produced violations and 12,892 affected unreachable sources. Among detected faults, 27,409 preserved both the reachable set and every first arrival time.

These commands reproduce the range in four parts. Standard CI omits this long campaign.

```bash
set -eu
root="runs/flips-$(date -u +%Y%m%dT%H%M%SZ)-$$"
for start in 0 1024 2048 3072; do
  python3 sweep.py --all-flips --start "$start" --stop "$((start+1024))" --out "$root/$start"
done
python3 audit_sweep.py --all-flips --stop 4096 "$root/0" "$root/1024" "$root/2048" "$root/3072"
```

### Predict a failure from the bit position

For bit b the source state is the integer quotient of b divided by 4. Each state has two inputs and each input has two destination bits. A mutated transition cannot be taken before its source is reached. If the control reaches that state, the next edge can select the changed row. The earliest observable violation is one sample after arrival. An unreachable source makes the fault unobservable.

Cover hits match those of another correct table obtained by toggling bit b of the original. The auditor uses this relationship and shortest distances in the control to derive mutant expectations. Generation instead follows the mutated transitions, giving independent checks of verdicts and times.

## Interpreting arrival times and faults

- Inputs are `rst_n` and `sel`. Initial synchronous reset sets state 0 at sample 1. Further resets are allowed. State q and input sel select row `2*q + sel`. Each of eight rows has four possible destinations, giving 4⁸ = 65,536 tables.
- Pack each table into 16 bits with row 0 in the lowest two. Use the low 16 bits of the product of index i and the odd number `0x9e37`. This varies high bits even in short runs and avoids duplicates over the full range. By default compare the control with a mutant flipping bit `(i ^ (i >> 8)) % 16`.
- RTL branches on state and input. Assertions enumerate predecessor conditions for each correct destination. Only transitions are mutated. The model enumerates hit times and checks them against [breadth-first search](../sweep.py). A change solely to a transition from an unreachable state causes no violation.
- A shortest path from state 0 after reset takes at most three transitions without repetition. The last new state is visible by sample 4 and a violation from it by sample 5. We use depth 6 and retain bounded verdicts. Every state has a cover, so a missed goal with no violation gives INCONCLUSIVE.

## Reference calculation for every position

On December 16, 2026, three calculations agreed for 65,536 tables × 16 positions, or 1,048,576 combinations. They used two correct tables, breadth-first search with the mutation and per-sample enumeration of both circuit encodings. Changes in reachable sets and reachability of source states also matched the correct tables checked with [IC3](ic3.md). These are reference calculations. Actual checker invocations are counted separately.

| First violation sample | 2 | 3 | 4 | 5 | Unreachable source |
|---|---:|---:|---:|---:|---:|
| Table and bit pairs | 262,144 | 344,064 | 196,224 | 40,320 | 205,824 |

Recompute these counts without checkers or saved runs.

```bash
python3 - <<'PY'
from collections import Counter
import audit_sweep, machines, run, sweep

counts = Counter()
for index in range(sweep.COUNT):
    normal, *faults = sweep.designs(index, all_flips=True)
    clean = sweep.shortest_paths(normal)[1]
    for fault in faults:
        predicted = audit_sweep.mutation_result(normal.table, fault.flip, clean)
        if predicted != sweep.shortest_paths(fault) or any(
            predicted != run.reference(top, fault, sweep.DEPTH) for top in machines.TOPS
        ):
            raise ValueError(fault)
        counts[predicted[1].get("ap_next", "unobservable")] += 1
print(counts)
PY
```

## Measurements and fault classes with one flip per table

On December 16, 2026, the pinned tools ran three checks each on the control and mutant for all 65,536 tables. **All 393,216 bounded checks matched expectations.** Totals were 94,464 BOUNDED_SAFE, 157,674 FAILED and 141,078 INCONCLUSIVE. We validated 1,421,346 witnesses and replayed 157,674 pairs. We audited the two runs split at index 43,008 together.

Counting each mutation once, 52,558 of 65,536 led to transition violations. The audit's `fault_effects` compares violations and changes in the four covers. The audit checks that the classes sum to the total and that replay pairs equal three times the detected fault count.

| Class | Tables | Meaning |
|---|---:|---|
| `changed_states` | 17,696 | Violation with a changed reachable set |
| `changed_samples_only` | 7,439 | Violation with the same set but different first arrival times |
| `unchanged_covers` | 27,423 | Violation with identical sets and first arrival times |
| `unreachable_source` | 12,978 | Unreachable row and no violation |

### Matching first visits can hide a bad transition

Flip bit 4 in table index 4 (`78dc`). After reset keep `rst_n=1` and drive `sel` with 1, 1, 0 starting at sample 1.

[![Both designs visit 0, 3 and 1. At sample 4 the control stays in 1 and the mutant returns to 0. Both destinations were already visited.](diagrams/fsm-78dc.svg)](diagrams/fsm-78dc.svg)

| Sample | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| Control | 0 | 3 | 1 | 1 |
| Mutant | 0 | 3 | 1 | 0 |

Both versions first visit states 0, 3 and 1 at samples 1, 2 and 3. Neither reaches 2. The `ap_next` check on the transition from state 1 catches the error at sample 4. A [unit test](../test_sweep.py) preserves this sequence. To reproduce it with real checkers, run `python3 sweep.py --start 4 --stop 5 --out runs/fsm-example`.
