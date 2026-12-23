# Response order for two overlapping read bursts

[日本語](burst.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

The [AXI4 formal exercise](https://github.com/kurochan001/lsi-verification-handbook/blob/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-axi4-formal/README.md) inspired a small controller that accepts up to two reads and returns one or two beats per request. All [circuit](../rtl/burst.sv) ports are one bit, so both checkers can test the same verdicts and first failure samples.

```bash
python3 run.py --burst --plan
# Set the three executable paths as shown in the README.
./check.sh --burst runs/burst-01
python3 audit_results.py burst runs/burst-01
```

## Request and response rules

- Apply synchronous reset on the first edge. A later reset clears outstanding requests.
- Out of reset, accept a request with ID `arid` when `ar=1` and there is space. `pair=0` requests one beat and `pair=1` requests two. When full (`queued=1`), reject a third request even if the head finishes on this edge.
- Respond in acceptance order. With `rvalid=1`, `rid` identifies the request and `rlast` marks its final beat. Hold both while `rready=0`. A second request can enter the queue during the stall.
- With space available, a new request can arrive as the head transfers its final beat. The new response is visible at the next sample.

The [reference model](../burst_model.py) stores each request as an ID and remaining beat count. Each transfer consumes a beat at the head. To check occupancy, add accepted requests to the previous count and subtract completions. RTL controls active and waiting registers separately.

## First failure samples

| Case | Fault | Violated property | First sample |
|---|---|---|---:|
| `burst_last` | Finish a directly accepted two-beat request in one beat | `ap_accept` | 2 |
| `burst_wait` | Invert the ID while stalled | `ap_wait` | 3 |
| `burst_loss` | Lose a request arriving with the first beat transfer | `ap_count`, `ap_enqueue` | 3 |
| `burst_order` | Invert the waiting ID on promotion to the head | `ap_promote` | 4 |
| `burst_overwrite` | Overwrite the waiting request when full | `ap_retain` | 4 |

For `burst_loss`, accept a two-beat request with ID 0 at sample 1. At sample 2, transfer the first beat and accept ID 1. Sample 3 should show the last beat of ID 0 with ID 1 waiting behind it. The mutant retains only the head. Depth 3 ends too early. Depth 4 detects the failure.

[![At sample 2 the first beat of ID 0 completes while ID 1 arrives. At sample 3 the correct circuit holds both requests and the faulty one has lost ID 1.](diagrams/burst-loss.svg)](diagrams/burst-loss.svg)

All eight control covers are reached at depth 4. With continuous reset, `burst_locked` misses all of them and gives INCONCLUSIVE. The pinned tools ran 7 cases × depths 2, 3, 4, 5 and 12 × 2 checkers, giving 10 BOUNDED_SAFE, 28 FAILED and 32 INCONCLUSIVE across 70 runs. We checked 362 witnesses and replayed 34 pairs, including cases with multiple failures.

This design omits addresses, memory, data, writes and error responses. It assumes neither request stability when full nor eventual response acceptance. The original RAM, complete AXI4 verification and unbounded proofs are outside this test.
