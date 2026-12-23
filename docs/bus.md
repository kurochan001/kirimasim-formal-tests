# Independent write channels and stable read data

[日本語](bus.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

The [AXI4-Lite register exercise](https://github.com/kurochan001/lsi-verification-handbook/blob/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-axi/README.md) and [bounded bus checks](https://github.com/kurochan001/lsi-verification-handbook/blob/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-bus-formal/README.md) motivate four questions about arrival order, response stalls, concurrent access to one location and reset. [lite.sv](../rtl/lite.sv) is a single-clock synchronous circuit both checkers can handle.

```bash
python3 run.py --bus --plan
# Set the three executable paths as shown in the README.
./check.sh --bus runs/bus-01
```

## Circuit rules

- The address is fixed. Data `wd` and write enable `strobe` are each one bit. The write address request `aw` and data request `w` may arrive in either order. The circuit retains the first accepted values.
- Let T be the edge by which both have arrived and D the extra delay (0 or 2). At T + 1 + D, update the register if the saved strobe is 1 and assert `bvalid` regardless of the strobe.
- Capture the read value when `ar` is accepted. Assert `rvalid` after 1 + D more edges. A concurrent write supplies the pre-update value to the read. Another write can complete while the read response waits.
- At most one write and one read may be outstanding. Hold each response until `bready` or `rready`. That direction accepts no new request through the response handoff edge. No assumption requires eventual acceptance.
- Assume synchronous reset initially. Later resets can occur at any edge and clear partial requests, responses, stored values and delay state.

The [reference model](../lite_model.py) keeps the data and strobe together and uses an integer for elapsed time. RTL updates holding flags and delay registers at each edge. After initial reset the model enumerates every input on the first visit to each state. Conditions are time independent from then on. Starting from the same state later cannot produce an earlier violation or cover hit.

## First observable violation

| Suffix | Fault | Property | D = 0 | D = 2 |
|---|---|---|---:|---:|
| `live` | Replace saved data with the live input at commit | `ap_write` | 3 | 5 |
| `mask` | Write with a zero strobe | `ap_keep` | 3 | 5 |
| `bypass` | Read the value written on the same edge | `ap_snapshot` | 3 | 5 |
| `drop` | Withdraw the write response before acceptance | `ap_bvalid` | 4 | 6 |
| `unstable` | Change a stalled read response | `ap_stable` | 4 | 6 |

Both configurations also have `ok` and `locked` cases. The ten covers on the control check address first, data first, simultaneous arrival, suppressed writes, B stalls, R stalls, simultaneous reads and writes, updates during a read stall, reset with a partial request, and reset while holding both responses. Continuous reset in `locked` misses every cover and gives INCONCLUSIVE.

### Read a counterexample

Here is one example from `lite2_bypass-d6/native/report.json`. The next sample shows the effect of each edge.

| Sample | Action and pre-edge state |
|---:|---|
| 0 | Reset |
| 1 | Accept a write with `aw=w=wd=strobe=1` |
| 2, 3 | Two extra delay edges. Saved data is 1 and the current register is 0. |
| 4 | `ar=1` coincides with the write. The read must capture 0. |
| 5 | Both registers hold 1. The mutant saved 1 for the read, while the control saved 0. |

[![A write and a read share the edge of sample 4. At sample 5 stored is 1 in both circuits, while rdata is 0 in the correct one and 1 in the faulty one.](diagrams/bus-bypass.svg)](diagrams/bus-bypass.svg)

Here `ap_snapshot` fails at 55 ns. The property checks the saved output before response acceptance.

## Measured scope

The pinned tools matched expectations for 14 cases × depths 3, 4, 5, 6, 7 and 12 × 2 checkers. The 168 runs gave 24 BOUNDED_SAFE, 72 FAILED and 72 INCONCLUSIVE. We checked 1,272 witnesses and replayed 72 counterexamples on both designs.

Requests matter only at accepting edges. There is no constraint to hold a request while waiting. Full AXI4-Lite interfaces, address decoding, 32-bit lanes, error responses, asynchronous reset, AHB-Lite, AXI4 bursts and unbounded proofs are outside this test.
