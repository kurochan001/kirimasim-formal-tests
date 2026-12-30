# Reachability and IC3 certificates for four states

[日本語](ic3.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

For each [generated table](machines.md), determine which states are reachable after reset. The control `split_fsm` uses two one-bit registers. Assume synchronous reset at the first sample and allow it again later. This experiment targets four covers. The standard generated tests handle the two assertions separately.

## Relationship to bounded checks

A missed cover at BMC depth 6 leaves later reachability open. [proof_sweep.py](../proof_sweep.py) runs `informal-ic3` separately via the upstream shell. Compare every state against the reachable set from [breadth-first search](../sweep.py) and check the corresponding evidence.

| Graph result | Required result | Evidence checks |
|---|---|---|
| Reachable | `covered` | `aigsim` checks the bit-level trace and the reference model checks the RTL waveform |
| Unreachable | `unreachable` | Certifaiger, Kissat and related tools check the invariant |

[![The conversion from RTL to a bit-level model is trusted. aigsim and the reference model check traces. Certifaiger and Kissat check invariants.](diagrams/proof-evidence.svg)](diagrams/proof-evidence.svg)

To test a cover, use a property that fails upon reaching the target. In this context `unsafe` in certificate results means the state was reached. Accept `unreachable` only after external validation of the invariant. The upstream translation from RTL to the bit-level model remains trusted.

## Run and audit

Follow the [proof tool setup](induction.md#reproduce-the-experiment) for `INFORMAL`, `PROOF_TOOLS` and `CERT_CHECK`. Keep upstream `informal` next to `INFORMAL`. This experiment needs neither the native checker nor the simulator.

```bash
python3 proof_sweep.py --out runs/ic3
python3 audit_proofs.py --stop 8 runs/ic3
python3 audit_proofs.py --stop 8 --recheck runs/ic3
```

On December 30 we ran the first eight tables with fork `38d1670` and its `certificate_check.py`, then externally rechecked 24 reached and eight unreachable targets. The digest of the driver from `97fcdeb` remains valid in archived metadata. New runs and `--recheck` require the current pinned script. The auditor rejects ranges that mix builds.

For the historical run we also audited the RTL, waveforms, certificate metadata and totals for all 65,536 tables offline. We confirmed 210,688 reached and 51,456 unreachable targets.

Generation defaults to the first eight tables. Auditing defaults to all 65,536 tables. Both include `--start` and exclude `--stop`. For long runs, use separate output paths and pass them together for auditing.

```bash
python3 proof_sweep.py --stop 4 --out runs/ic3-a
python3 proof_sweep.py --start 4 --stop 8 --out runs/ic3-b
python3 audit_proofs.py --stop 8 --recheck runs/ic3-a runs/ic3-b
```

- With `--seconds`, finish the current table after the deadline and exit with `partial`. Resume at `next_index` from `summary.json` in a new directory. On failure the tool keeps the affected directory uncompressed.
- `certificates/NNNNN.zip` holds input RTL, Tcl, shell inventory, models, certificates or traces, VCDs and external check results. `results.jsonl` records table indices, individual observation times and ZIP SHA-256 hashes. Git ignores these outputs.
- [audit_proofs.py](../audit_proofs.py) reads trusted local records. It validates ranges, executable and source combinations, ZIP hashes, designs, evidence mapping, every VCD sample and totals. By default it checks stored external results. Add `--recheck` to rerun external checkers. Timeouts or missing evidence fail the audit.

## Two trace lengths

On December 16, 2026, the pinned IC3 result for `cp_q3` in table index 1 (`9e37`) reported depth 3 in `raw.json`. The bit-level trace had four samples, including a second reset. The corresponding `work/split_fsm.cp_q3.vcd` reached state 3 in the shortest possible three samples.

`depths` records the final bit-level sample index and `rtl_samples` the final VCD sample index. The former must equal reported depth. The latter must lie between the earliest graph sample and that depth, inclusive. Standard bounded tests continue to require the earliest possible violation or hit from both checkers.

## Results across all 65,536 tables

On December 16, 2026, the pinned tools checked four covers per table, 262,144 in total. Traces confirmed 210,688 reachable targets and invariants confirmed 51,456 unreachable targets. We reopened all 65,536 ZIP files and rechecked every item of evidence externally. The original campaign took about 3 hours 50 minutes and its external recheck about 2 hours 17 minutes. Timing varies with the environment and concurrent work.

```bash
python3 proof_sweep.py --stop 65536 --out runs/ic3-full
python3 audit_proofs.py --recheck runs/ic3-full
```

| Reachable states | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| Tables | 4,096 | 9,216 | 20,736 | 31,488 |

Initial reset reaches state 0 in every table. States 1, 2 and 3 are each reachable in 48,384 tables. The table compares shortest graph observations, upstream depths and RTL waves.

| Earliest sample | IC3 depth | Final VCD sample | Count |
|---:|---:|---:|---:|
| 1 | 1 | 1 | 65,536 |
| 2 | 2 | 2 | 82,432 |
| 2 | 3 | 2 | 3,584 |
| 3 | 3 | 3 | 49,056 |
| 4 | 4 | 4 | 10,080 |

All 3,584 length differences followed the pattern of table index 1. Every VCD in this run happened to follow a shortest path. The IC3 contract allows longer counterexamples.
