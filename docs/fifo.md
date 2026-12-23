# Data and read order in one- and three-entry FIFOs

[日本語](fifo.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

```bash
python3 run.py --fifo --plan
# Set the three executable paths as shown in the README.
./check.sh --fifo runs/fifo-01
```

The handbook's [synchronous FIFO control rules](https://github.com/kurochan001/lsi-verification-handbook/blob/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-fifo/README.md) and [bounded data checks](https://github.com/kurochan001/lsi-verification-handbook/blob/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-fifo-formal/README.md) inspired this [new circuit](../rtl/fifo_data.sv). Both checkers accept its one-bit signals and concurrent properties. A shift register holds one or three one-bit entries with synchronous reset and a single clock. The course's eight-bit memory, pointer wraparound and unbounded control proofs are outside this result.

## Acceptance and retention

The [antecedent experiment](vacuity.md) compares a FIFO that cannot hold a second item with one that can store and move it.

Read and write acceptance depend independently on occupancy just before the edge. With simultaneous requests the rules are as follows.

| Before the edge | Read | Write | After the edge |
|---|---|---|---|
| Empty | Reject | Accept | One item, no direct forwarding to the reader |
| Nonempty with space | Accept | Accept | Read the old head and append new data |
| Full | Accept | Reject | One fewer item |

The separate [occupancy design](../rtl/occupancy.sv) allows replacement when full. The two tests therefore expect different outcomes for the same requests.

[![A three-entry FIFO with a simultaneous read and write. Counts agree when empty or partly full. When full, the data suite drops to two entries and the occupancy suite stays at three.](diagrams/fifo-simultaneous.svg)](diagrams/fifo-simultaneous.svg)

Without a read, the output holds its value and `valid` is 0. Reset is required at sample 0 and allowed again at any point. It clears storage, read output and read count. Only the initial reset clears `flushed`. A later reset with data present sets it to 1. All starting states converge on reset and no goal checks pre-reset values, so the [reference model](../fifo_model.py) merges them.

## Counterexamples and cover hits

The [RTL](../rtl/fifo_data.sv) packs valid entries toward the front. Python uses a list, removing the head and appending at the tail. At every sample for both checkers, we verify contents, valid bits, outputs, reset history and read count. Eight assertions cover reset, occupancy, validity, output hold, read data, moving entries, retaining entries and writing entries.

| Case suffix | Change | First violation with 1 entry | First violation with 3 entries |
|---|---|---|---|
| ok | Correct design | None | None |
| flip | Invert read data | ap_data at 3 | ap_data at 3 |
| full | Write on simultaneous requests when full | ap_count at 3 | ap_count at 5 |
| reset | Ignore reset with stored data | ap_reset at 3 | ap_reset at 3 |
| locked | Require continuous reset | No cover hit | No cover hit |
| order | Read the second item if present | Inapplicable | ap_data at 4 |

Mandatory covers on the control check empty, full, simultaneous requests, reset with stored data, a later read request and the fourth accepted read within one reset interval. With one entry, reads and writes alternate, so the fourth read first occurs at sample 8. With three entries, simultaneous reads and writes can maintain one stored item, reaching the fourth read at sample 5. Including initial reset requires depths 9 and 6 respectively. Cover searches on mutants apply only assumptions, so they can retain paths through a violation.

## Pinned results

On December 16, 2026, [pinned builds](https://github.com/kurochan001/kirimasim-formal-tests/blob/43058a893e97ad23bddac986e47a3037a64a9bc1/versions.json) on macOS arm64 matched all 176 runs for 11 cases, depths 2, 3, 4, 5, 6, 8, 9 and 10, and two checkers. There were 12 bounded-safe results, 78 failures and 86 inconclusive results. We checked 674 cover witnesses and 78 counterexamples, replayed each counterexample on both designs in four-state simulation and checked 156 waveforms.
