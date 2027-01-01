# Documentation guide

[README](../README.md) · [Getting started](getting-started.md) · [日本語](README.ja.md)

[Open-source tools and approved uses](OPEN_SOURCE_TOOLS.md)

Start with [your first counterexample](getting-started.md). Fill in three rows for an interrupt circuit and check your prediction with Python. Then [read the edge detector waveform](regression.md) to see how one extra sample reveals a bug.

## Find a task

| Goal | Where to look |
|---|---|
| Select a standard suite and check saved evidence | [Run guide](running.md) · [Audit commands](running.md#recheck-saved-results) |
| Check induction and a kirimasim-regress plan | [Independent proofs and formal manifests](formal-plan.md) |
| Understand a term or verdict | [Glossary](glossary.md) · [FAQ](faq.md) |
| Set up the tools and run a check | [Related repositories and file formats](related-repositories.md) · [Run instructions](../README.md#use-prebuilt-tools) |
| Check the pinned totals and hierarchical verdicts | [Results and reproduction](results.md) · [Hierarchy verdicts from both CLIs](hierarchy.md#require-verdicts-from-both-clis) |
| Check for dropped generate branches | [Rejection and counterexample](running.md#check-generate-conditions) |
| Find older runs and large experiments | [Earlier runs and archived results](history.md) · [Initial validation](validation.md) |
| Implement checker output | [Shared specification 0.2](spec.md) · [Proposal for 0.3](spec-0.3.md) |
| Add a test | [Developer handoff](../HANDOFF.md) · [Review notes from December 14, 2026](notes/claude-code-handoff-2026-12-14.md) |

## Explore the designs

| Topic | What you can learn |
|---|---|
| [Extended regression](regression.md) | Read counterexamples for an interrupt, buffer, register and edge detector |
| [FIFO](fifo.md) · [Bus](bus.md) · [Read bursts](burst.md) | Check data order, independent acceptance and response timing |
| [Reset](reset.md) · [Depth limit](bounds.md) · [Conflicting assumptions](prefix.md) | Find the first and last observable samples and a counterexample on a legal prefix |
| [Vectors](vectors.md) · [State machines](machines.md) · [Hierarchical labels](hierarchy.md) | Check bit widths, transitions and properties with identical local names |
| [Operators](operators.md) | See how width and signedness decide the value of an expression |
| [Assertion forms](properties.md) | See when a violation becomes certain and when the fork misses it |
| [Time budgets](budget.md) | Decide what remains trustworthy after a timeout |
| [Induction](induction.md) · [IC3](ic3.md) · [Vacuity](vacuity.md) | Try optional experiments with unbounded proofs and the reachability of their premises |

## Browse the diagrams

Select a diagram on its page to open the SVG on its own.

| What it shows | Page |
|---|---|
| [Three samples where an event and a clear collide](getting-started.md#1-work-through-three-clock-edges) | Getting started |
| [How the overall verdict and exit code are decided](glossary.md#verdicts) | Glossary |
| [A violation revealed by one more sample](regression.md#1-why-the-bug-first-appears-at-depth-4) | Extended regression |
| [What depths 254, 255 and 256 observe](bounds.md#derive-the-expectations) | Depth limit |
| [The legal prefix before assumptions conflict](prefix.md#results-at-depth-4) | Conflicting assumptions |
| [Reset faults from the same power-up state](reset.md#initial-states-and-observations) | Reset |
| [Two FIFOs with simultaneous requests when full](fifo.md#acceptance-and-retention) | FIFO |
| [A read on the same edge as a write](bus.md#read-a-counterexample) | Bus |
| [A request lost during the first beat](burst.md#first-failure-samples) | Read bursts |
| [Faults in sign, index, partial update and carry](vectors.md#signedness-ranges-partial-writes-and-width-limits) | Vectors |
| [A shift result that depends on a neighbor's signedness](operators.md#a-neighbors-signedness-changes-the-result) | Operators |
| [A certain violation lost by a late decision](properties.md#a-violation-the-fork-misses) | Assertion forms |
| [How the legacy CLI rejected repeated labels](hierarchy.md#earlier-results) | Hierarchical labels |
| [A wrong transition with unchanged arrival times](machines.md#matching-first-visits-can-hide-a-bad-transition) | State machines |
| [Evidence and open samples after a timeout](budget.md#a-known-answer-that-takes-too-long-to-find) | Time budgets |
| [A spurious induction failure and a real bug](induction.md#one-step-versus-two) | Induction |
| [Proof evidence and the trusted conversion](ic3.md#relationship-to-bounded-checks) | IC3 |
| [A one-entry FIFO whose premise never holds](vacuity.md#results-on-december-16-2026) | Vacuity |
| [Checking expectations, counterexamples and replay waves](../README.md#how-the-checks-work) | README |
| [Related repositories and data flow](related-repositories.md) | Related repositories |
