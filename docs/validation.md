# Initial validation record

[日本語](validation.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

Use this page to reproduce the initial version. See [current results](results.md) for later Linux and macOS coverage, counts and commands.

This run used Debian 13 x86-64 on December 13, 2026. The repository includes the [pinned revisions](https://github.com/kurochan001/kirimasim-formal-tests/blob/43058a893e97ad23bddac986e47a3037a64a9bc1/versions.json) and [summary JSON](baseline.json).

## Initial shared tests

All 42 runs matched prior expectations across seven cases, three depths and two checkers. There were 14 bounded-safe results, six counterexamples, six assumption conflicts and 16 inconclusive results due to missed mandatory covers. We retained the different details each checker reported for missed goals and confirmed the overall inconclusive verdict.

| Input | Depth 2 | Depth 3 | Depth 5 | Reason |
|---|---|---|---|---|
| Correct IRQ | Safe | Safe | Safe | Simultaneous requests reachable at sample 1 |
| IRQ with clear priority | Safe | Failure | Failure | Concurrent requests at 1 break ap_set at 2 |
| IRQ with simultaneous requests forbidden | Open | Open | Open | Assumption excludes the mandatory cover |
| IRQ held in reset | Open | Open | Open | Normal operation cannot be exercised |
| IRQ with contradictory initial conditions | Conflict | Conflict | Conflict | Requires both reset and release initially |
| Correct one-entry buffer | Open | Safe | Safe | A stall can start at sample 2 |
| Buffer losing stored data | Open | Safe | Failure | Failure to hold breaks ap_stall at 3 |

Safe is limited to the requested samples. Comparing depths 2 and 3 checks that the IRQ failure is reported no earlier than the actual violation.

- The independent model enumerates all inputs at each sample for reachable states of the one-bit signals. Python specifies transitions directly. We compare labels, assumptions, states, first violations and cover hits.
- We reconstructed six counterexamples and 20 cover witnesses from the actual VCD or JSON values. We checked constraints, every transition and the required violation or hit at the last observation.
- Each counterexample drove identical inputs into the mutant and control. Twelve four-state simulations with kirimasim 0.6.1 reproduced the original SVA failures at 25 ns for IRQ and 35 ns for the buffer. Every control exited 0.
- We ran four Rust unit tests and eight CLI tests on the fork, 23 native checks and nine common runner unit tests. These included no targets, initial conflicts, missing evidence, changed input values and lost assumptions.
- Each checker runs as a separate process with a 45-second timeout. Reruns generate individual logs and raw waves. They are excluded from version control.

## Build conditions

- The fork used Rust 1.100.0, standalone CaDiCaL and Tcl 8.6.16. Release settings were `opt-level=1`, LTO disabled and `codegen-units=16`. Bitwuzla was unused.
- Native builds used CMake 3.31.10, Ninja, GCC 14.2, prebuilt slang from kirimasim and the C++ interface to z3-solver 5.3.3.0. Tests covered unoptimized and Release builds. We checked CMake configuration for independent dependency sources. This initial run left full dependency rebuilds and macOS unverified.
- The reference simulator disabled DPI and Z3. The native checker linked Z3 separately. Performance comparisons and redistribution review were outside this run.

## Earlier evaluation

The earlier F0 evaluation ran 16 synchronous FIFO and 22 reset exercises with unmodified InFormal and checked their expected results. The shared tests use different small RTL designs with both engines. They establish no claim of native support for all 38 exercises or for unbounded proofs.

[FIFO exercises](https://github.com/kurochan001/lsi-verification-handbook/tree/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-fifo-formal) · [Reset exercises](https://github.com/kurochan001/lsi-verification-handbook/tree/7293e382044ef74973b57f02519b1575e7a05e9e/examples/local-reset-x-formal)
