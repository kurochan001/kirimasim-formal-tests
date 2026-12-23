# Glossary

[日本語](glossary.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [FAQ](faq.md) · [Related repositories](related-repositories.md) · [Shared specification 0.2](spec.md)

[Designs and properties](#designs-and-properties) · [Time and scope](#time-and-scope) · [Verdicts](#verdicts) · [Evidence and replay](#evidence-and-replay) · [Proof and reachability](#proof-and-reachability)

## Designs and properties

| Term | Meaning in this suite |
|---|---|
| RTL (register transfer level) | A circuit described as registers and the logic between them. The suite reads [SystemVerilog designs](../rtl) and [generated state machines](machines.md). |
| DUT (design under test) | The circuit being checked. `top` names its outermost module, such as `rise_detector`. |
| SVA (SystemVerilog Assertions) | Notation for assumptions and properties over time. Most properties here are concurrent and sampled on `posedge clk`. |
| `assume` | Restricts the sequences to consider. For example, `as_initial_reset` requires reset at the first sample. |
| `assert` | A property that must hold under the assumptions. A single legal violation is a counterexample. |
| `cover` | A goal that at least one legal path should reach. Different goals may use different paths. |
| Label or property ID | A name such as `ap_quiet`. Shared tests use the top and label. Repeated child labels need [instance information](hierarchy.md). |
| Scalar and vector | A single bit and a group of bits, respectively. `logic [1:0] q` is a two-bit vector. |
| FIFO (first in, first out) | A queue that returns the oldest item first. The [data](fifo.md) and [occupancy](vectors.md) tests have different rules when full. |
| Beat and burst | A beat transfers one item. A burst groups transfers for one request. The [read example](burst.md) uses one or two beats. |
| FSM (finite state machine) | Current state and inputs determine the next state. The [generated tests](machines.md) use four states and a one-bit selector. |

## Time and scope

| Term | Meaning and example |
|---|---|
| Sample | Values observed at a rising clock edge, numbered from 0. Sample 3 occurs at 35 ns in the replay testbench. |
| Depth | Number of samples to examine. Depth N ends at sample N−1. Both CLIs accept 2 through 256. |
| `\|=>` (non-overlapping implication) | For a single-sample premise, check the consequence at the next sample. A trigger at the last sample needs one more observation. |
| `$past` | The one-argument form used here returns the expression's value at the preceding sample. |
| BMC (bounded model checking) | Search legal paths for violations and cover hits up to a specified depth. |
| Legal prefix | An initial stretch satisfying every assumption. [A later conflict](prefix.md) preserves counterexamples already observed. |
| Reference model or oracle | Independent Python description of the design rules. It enumerates legal inputs and states to predict verdicts and first observations. |
| BFS (breadth-first search) | Visit states in order of distance from the starting state. Used to cross-check earliest observations in the FSM tests. |

[See samples and depth in the timing diagram](regression.md#1-why-the-bug-first-appears-at-depth-4)

## Verdicts

These are **overall verdicts for one checker invocation**. The regression passes if the verdict and supporting evidence meet the expectations checked by `check.sh`.

| `status` in `report.json` | Checker exit code | Meaning |
|---|---:|---|
| `BOUNDED_SAFE` | 0 | No assertion violation in range. All required covers reached. Later behavior remains open. |
| `COVERED` | 0 | All goals reached in a cover-only run. Also used for individual cover hits. |
| `FAILED` | 1 | A legal sequence violates an assertion. Detecting an intended fault is required for the corresponding test to pass. |
| `INCONSISTENT` | 2 | No sequence satisfies all assumptions through the requested depth. Earlier evidence remains valid. |
| `INCONCLUSIVE` | 4 | No conclusive verdict, for example because a required cover was missed or the search could not be confirmed complete. |

Unsupported inputs can also cause [exit code 2](faq.md#does-exit-code-2-mean-conflicting-assumptions). Code 3 indicates an execution error. Read the report and diagnostics together.

The verdict follows the order below. For example, a design with a counterexample is still `INCONSISTENT` overall when no legal input reaches the requested depth.

[![Checks run in order: completion, a legal trace, counterexamples, covers and completed search, then whether an assertion exists. The first match sets the verdict and exit code.](diagrams/verdict-flow.svg)](diagrams/verdict-flow.svg)

| Term used elsewhere | Meaning |
|---|---|
| `NOT_REACHED` | The native checker did not reach an individual cover within the bound. It may be reachable later. |
| `UNSUPPORTED` | Runner expectation for rejection of an unsupported input. Excluded from checker verdicts. |
| `passed` / `failures` | Test outcome and failure count after checking verdicts, timing, evidence and required replays. |
| `PROVEN` | Proposed unbounded verdict in [draft 0.3](spec-0.3.md). Outside the current shared CLI contract. |

## Evidence and replay

| Term | Meaning and location |
|---|---|
| Witness | Concrete sequence of inputs and states demonstrating a violation or cover hit. The standard regression counts both. |
| Counterexample | Witness for a failed assertion. We validate each checker's sequence independently. |
| VCD (Value Change Dump) | Waveform file recording values and times. The fork writes `work/*.vcd` and simulation separately produces `trace.vcd`. |
| `trace` | The native checker's inputs and states per property in `report.json`. IC3 uses a separate bit-level trace format. |
| `reason` and `checked_samples` | Why a native result ended and how many samples it finished. Written with `--details` or a time limit. See [timeouts](budget.md). |
| Two-state and four-state | Bounded checks use 0 and 1. Four-state simulation also represents X (unknown) and Z (high impedance). See [initial values](reset.md). |
| Mutant and control | A deliberately altered circuit and the original used for comparison. |
| Replay pair (`replay_pairs`) | Two simulations applying the same counterexample inputs to the mutant and control. |
| JUnit | XML test report for CI. Here `junit.xml` records the result by case, backend and depth. |

## Proof and reachability

| Term | Use in this repository |
|---|---|
| k-induction | Check an initial interval (base case) and whether k consecutive good states imply the next one is good (inductive step). See the [two-step example](induction.md). |
| IC3 / PDR | Search for an invariant including reachable states and excluding bad states. The upstream shell checks [state reachability](ic3.md). |
| Inductive invariant | A condition true initially and preserved by legal transitions. We also check that it implies the safety property. |
| Vacuity | An implication always holds because its premise can never occur. The [one-entry FIFO](vacuity.md) never has a second item. |
| Certificate and external checking | A separate checker validates proof evidence against a bit-level model. The translation from RTL remains trusted. |
