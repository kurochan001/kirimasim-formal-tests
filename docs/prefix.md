# Counterexamples before an assumption conflict

[日本語](prefix.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

Under [shared specification 0.2](spec.md), the overall verdict is `INCONSISTENT` when no legal input sequence reaches the requested depth. Violations and cover hits before the conflict remain valid.

```bash
python3 run.py --prefix --plan
./check.sh --prefix runs/prefix-01
```

[prefix.sv](../rtl/prefix.sv) resets initially. Out of reset, it copies input `d` to `q` for the next sample. The mutant writes the inverse. The first possible write is at sample 1 and the earliest `ap_data` violation is at sample 2.

Three other registers track the first three edges, including reset. `as_limit` forbids a selected register from reaching 1, making later samples impossible. Checkers elaborate the RTL while the [reference model](../oracle.py) derives the constraint from the sample index.

## Results at depth 4

[![Six cases across samples 0 to 3. prefix_bug and prefix_stop3 violate at sample 2. Legal input runs out at samples 1, 2, 3 and 3 for stop1, stop2, stop3 and clean3.](diagrams/prefix-cases.svg)](diagrams/prefix-cases.svg)

| Case | First impossible sample | Overall | `ap_data` | Cover hit samples |
|---|---:|---|---|---|
| `prefix_ok` | None | BOUNDED_SAFE | BOUNDED_SAFE | 0, 1, 2, 3 |
| `prefix_bug` | None | FAILED | FAILED (2) | 0, 1, 2, 3 |
| `prefix_stop1` | 1 | INCONSISTENT | INCONCLUSIVE | 0 |
| `prefix_stop2` | 2 | INCONSISTENT | INCONCLUSIVE | 0, 1 |
| `prefix_stop3` | 3 | INCONSISTENT | FAILED (2) | 0, 1, 2 |
| `prefix_clean3` | 3 | INCONSISTENT | INCONCLUSIVE | 0, 1, 2 |

- `prefix_stop2` is legal through sample 1. A write can start but the next sample is unavailable, so the violation cannot be established.
- `prefix_stop3` gives FAILED at depth 3 and INCONSISTENT at depth 4. At both depths the counterexample through sample 2 holds under the same conditions. We validate each witness independently and check that only the mutant fails at 25 ns. Replay ends with the counterexample and retains the assumptions on the control.
- `prefix_clean3` uses the same assumptions without inverting data. Finding no counterexample on the legal prefix cannot establish safety through depth 4.

Native `first_illegal` matches the first impossible sample above. The fork's `assumption_depth_raw` for `stop1`, `stop2` and `stop3` is 0, 1 and 2 respectively. Initial case `irq_conflict` is impossible at sample 0 and also returns 0. This field alone cannot determine whether sample 0 is feasible.

The pinned checkers matched all 48 runs for 6 cases × depths 2, 3, 4 and 5 × 2 backends, with 132 witnesses checked. Four of the 12 replay pairs had overall verdict INCONSISTENT. These were `prefix_stop3` at depths 4 and 5 on both checkers.
