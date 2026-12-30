# kirimasim-formal shared specification 0.2

[日本語](spec.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

December 13, 2026. This document describes the initial implementation and the acceptance criteria for later work.

[Draft 0.3](spec-0.3.md) proposes a signal table and vector traces, time budgets and criteria for accepting unbounded proofs.

## Implementation status

As of December 30, 2026, both CLIs share the bounded verdicts in 0.2. Section 4 records the original plan. See [measurements](results.md) and [related repositories](related-repositories.md) for the scope actually exercised.

| Phase | Verified | Remaining scope |
|---|---|---|
| P1–P2 | [First 42 runs](validation.md), [one- and three-entry FIFOs](fifo.md), [vectors on both checkers](vectors.md), [hierarchical labels on both CLIs with fork 38d1670](hierarchy.md) | The fork CLI rejects `inside` in [generate conditions](running.md#check-generate-conditions) |
| P3 | [Reset with initial states](reset.md), [bus](bus.md), [read bursts](burst.md), replay waves for both circuit versions | Restoring arbitrary internal state and arrays, full comparison with the course material |
| P4–P5 | Upstream shell and external checks for [k-induction](induction.md), [IC3](ic3.md) and [antecedent reachability](vacuity.md) | Unbounded proof verdicts in the shared CLI contract. Native [k-induction](induction.md#compare-native-k-induction) is experimental. |
| P6–P7 | Standard regression on Linux and macOS, comparison across builds, native [time budgets](budget.md) | [Budgets shared with the fork](spec-0.3.md#implementation-status), distribution audit and comparison with external tools under identical conditions |

## 1. Architecture

| Component | Current responsibility | Later work |
|---|---|---|
| kirimasim-formal | Pinned InFormal fork. An added Rust CLI runs BMC with svlang and CaDiCaL and checks assumptions and output. | Unbounded proof mode, stable property IDs, vacuity and search completion reasons |
| kirimasim-formal-native | Independent elaboration and bounded checks for synchronous RTL with scalars, packed vectors and child instances using C++23, its own pinned slang and Z3 | Bring its experimental memory, k-induction and invariant search into the shared contract |
| kirimasim-formal-tests | Shared designs, independent expectations, witness validation and kirimasim replay, including small FIFO, reset and bus examples | Larger RTL and nightly regression |
| kirimasim | Four-state simulation of the original SystemVerilog | General replay including initial state |

The engines use separate SystemVerilog translations and solvers. A common suite checks their results without adding dependencies to the simulator. This repository owns the test plan and expectations independently of either checker. The public fork must remain buildable and testable on its own.

## 2. Initial contract

Both commands take `TOP DEPTH SOURCE.sv NEW_DIR` in that order. The design is a trusted local file, self-contained, with one top, `posedge clk`, one-bit ports and registers, synchronous control and explicitly labeled concurrent properties. Top names and labels use letters, underscores and digits after the first character.

- `DEPTH` is an integer from 2 through 256. Depth 3 observes samples 0, 1 and 2. Pass `DEPTH - 1` as the InFormal bound.
- Uninitialized registers may start at 0 or 1. The DUT and explicit assumptions control reset. Tests requiring an initial reset impose it only on the first sample and allow later resets.
- Synchronous assignments read pre-update values. For multiple assignments to a register in one process, the last enabled assignment wins. Check next-cycle implications where a next sample exists. An attempt that starts at the final sample cannot establish success.
- Every explicit cover is mandatory. Search separately for assertion failures and cover hits on paths constrained only by assumptions. A later assumption cannot erase an earlier violation.
- Internal computation is two-state. Explicit X/Z, complex SVA, multiple clocks, large designs and asynchronous behavior fall outside the common guarantees. Accepted input differs between upstream and native implementations.

## 3. Result contract

A completed check writes `report.json` in a new output directory with `schema`, `backend`, `top`, `depth`, `status`, `assumptions` and `properties`. The schema is `kirimasim-formal/1`. The backend is `informal` or `native`. Assumptions are the applied labels. Each property has `id`, `kind` and `status`. A witness adds `sample` and either `vcd` or `trace`. Compare IDs by top and label together.

| Outcome | Exit | Meaning |
|---|---:|---|
| BOUNDED_SAFE | 0 | No counterexample through the bound and all mandatory covers hit |
| COVERED | 0 | All goals reached in a cover-only plan |
| FAILED | 1 | Counterexample found. The common runner verifies inputs, transitions and the failing sample. |
| INCONSISTENT | 2 | No legal sequence of the requested length. Retain earlier counterexamples. |
| Invalid input, unsupported feature or no targets | 2 | No valid verdict available. A report may be absent. |
| Execution error | 3 | Abnormal termination, missing output or failure to parse results |
| INCONCLUSIVE | 4 | Budget exhausted, result unconfirmed or mandatory cover missing |

Exit codes apply to the whole task. Native `NOT_REACHED` means a finite cover search completed. The fork's `undetermined` includes unresolved searches and maps to `INCONCLUSIVE`. Neither establishes unreachability for all time. Evaluate execution validity, assumption consistency, counterexamples and unresolved results in that order.

A raw `assumption_depth_raw` of 0 on the fork does not distinguish an impossible sample 0 from a legal prefix of just sample 0. Native `first_illegal` marks the first sample with no legal path. Never widen the proof scope to reconcile different results.

## 4. Development sequence

| Phase | Focus | Acceptance criteria |
|---|---|---|
| P1 integration | Two executables, one-bit BMC, two designs and regression runner | 42 runs, 26 witnesses and 6 replay pairs match locally |
| P2 | Vectors, signedness, bit ranges, partial updates, parameters and hierarchical labels | Exhaustive checks at small widths and boundary tests at large widths. Both engines check synchronous FIFO control at depths 1 and 3. |
| P3 | Arrays, reset verification, SVA and general replay | Compare the bounded portion of 38 exercises. Replay arbitrary initial states and compare waves automatically. |
| P4 | k-induction and auxiliary invariants | Separate base and step. Exclude failures possible only from unreachable states from real counterexamples. |
| P5 | IC3/PDR and practical designs | Independently check proofs and invariants and satisfy criteria for unbounded `PROVEN`. |
| P6 | Performance, portability, limits and distribution audit | Reproduce on Linux and macOS. Record time and memory limits, dependencies and license terms. |
| P7 | External comparison | Match assumptions and observation points, minimize disagreements and use an appropriately licensed environment. |

Test needed features on the fork first and gradually expand native comparisons. Unverified dependencies, unsupported syntax and unexplained differences cannot count as passes. The [kirimasim-regress plan](formal-plan.md) records independent proofs separately from bounded results. Scheduled runs remain future work.
