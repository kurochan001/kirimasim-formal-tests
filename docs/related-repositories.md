# Related repositories and file exchange

[日本語](related-repositories.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Results](results.md) · [Glossary](glossary.md) · [FAQ](faq.md)

**This repository tests the checkers.** It contains small SystemVerilog designs, expected results derived from their specifications and Python code that validates reports and waves. The checkers and simulator each have their own repository.

[![The suite uses two checkers and kirimasim at run time. The handbook supplies design examples and UNR supplies build instructions.](diagrams/related-repositories.svg)](diagrams/related-repositories.svg)

Solid arrows mark calls in the standard `./check.sh --all` regression. Dashed arrows indicate design references and optional proof tool setup. Select the diagram to open the SVG.

## What to install

| Goal | Requirements | Entry point |
|---|---|---|
| Preview expectations or run unit tests | This repository, Python 3.10 or later and Bash | `python3 run.py --extended --plan` or `./check.sh --self-test` |
| Check designs with both backends | Above plus both checkers. Put upstream `informal` next to the fork's CLI. | `./check.sh --extended` |
| Replay counterexamples and match standard CI scope | Above plus [kirimasim](https://github.com/kurochan001/kirimasim) | `./check.sh --all` |
| Audit saved bounded runs | This repository, Python and the original outputs | [Recheck saved results](../README.md#recheck-saved-results) |
| Check reachability and antecedents with IC3 | Fork, upstream shell, certificate script and external checkers | [State machines](ic3.md), [antecedents](vacuity.md) |
| Compare induction proofs and replayed counterexamples | Standard executables and proof tools | [Induction setup](induction.md#reproduce-the-experiment) |

## Three tools in the standard regression

[Executable settings](../README.md#use-prebuilt-tools) are local paths. [versions.json](../versions.json) records tested combinations. [CI](../.github/workflows/regression.yml) fetches those revisions. Local runs use the executables at the configured paths.

| Repository | Inputs and role | Outputs checked here |
|---|---|---|
| [kirimasim-formal](https://github.com/kurochan001/kirimasim-formal) · `INFORMAL` | Added Rust CLI calls upstream `informal` for bounded checks with svlang and CaDiCaL | Signal widths, values and times in `work/*.vcd` referenced by `report.json` |
| [kirimasim-formal-native](https://github.com/kurochan001/kirimasim-formal-native) · `NATIVE` | C++ checker elaborates designs with slang and runs bounded checks with Z3 | Inputs and state at each sample in the `trace` field of `report.json` |
| [kirimasim](https://github.com/kurochan001/kirimasim) · `KIRIMASIM` | Four-state simulation using RTL and a testbench generated from a validated counterexample | Violation labels, times and signal values in `sim.log` and `trace.vcd` for the mutant and control |

Both checkers receive the same `design.sv` and depth. [oracle.py](../oracle.py) enumerates inputs and states from the specification to determine the first observable violation or cover hit. [run.py](../run.py) and [evidence.py](../evidence.py) validate each backend independently. The native checker and simulator share [slang](https://github.com/kurochan001/slang). The fork uses a separate front end, [svlang](https://github.com/mayurkubavat/svlang).

### Pinned and latest revisions

CI results count only for the pinned revisions. This table compares them with each `main` branch as checked on December 23, 2026.

| Repository | Pinned | `main` | Main difference |
|---|---|---|---|
| kirimasim-formal | [97fcdeb](https://github.com/kurochan001/kirimasim-formal/commit/97fcdeb53dc7933edd69deaecd348a6d5db38ddb) | [5cca453](https://github.com/kurochan001/kirimasim-formal/commit/5cca453) | Merges upstream v0.2.1 and adds CI. The added CLI source is unchanged. |
| kirimasim-formal-native | [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) | [b84a941](https://github.com/kurochan001/kirimasim-formal-native/commit/b84a941) | Adds experimental invariant search with `--find-invariant`. Both k-induction and invariant search now handle assumptions that conflict later. |
| kirimasim | [2772e55](https://github.com/kurochan001/kirimasim/commit/2772e55f59805d366c3e7621301860683f3605ea), after 0.6.1 | [a178610](https://github.com/kurochan001/kirimasim/commit/a178610), after 0.7.1 | Includes releases 0.6.2, 0.7.0 and 0.7.1 |

See [comparison builds](results.md#comparison-builds) for a standard regression with newer revisions. Before moving a pin, every standard suite must pass in CI.

### Two entry points in the fork

| Executable | Called by | Results |
|---|---|---|
| `kirimasim-formal` | [Common runner](../run.py) | Bounded verdicts under [specification 0.2](spec.md), compared with native results |
| `informal` | [Hierarchy](hierarchy.md), [induction](induction.md), [IC3](ic3.md) and other probes | Direct [upstream shell](https://github.com/mayurkubavat/informal/tree/8517a5b2880bf1d5f7178f718ac1c09f40b1144a) output. Check inventories, `raw.json` and certificates where applicable. |

For example, the upstream shell can distinguish identical labels in different child instances while the fork's CLI cannot provide a shared verdict for them. The native checker can. We also count upstream unbounded proofs separately from both CLIs' bounded results.

## Other projects in the series

| Repository | Role | Relationship to this suite |
|---|---|---|
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | Checks simulator behavior against SystemVerilog semantics | Here we check formal verdicts and counterexamples and use the simulator to replay them. |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook/tree/7293e382044ef74973b57f02519b1575e7a05e9e) | Verification exercises | The [FIFO](fifo.md), [bus](bus.md) and [burst](burst.md) examples adapt selected rules to small designs both checkers can handle. These results cover only those adaptations. |
| [kirimasim-unr](https://github.com/kurochan001/kirimasim-unr) | Sorts coverage points missed by simulation into reachable, unreachable and undecided, using both checkers | Its [L2 tests](https://github.com/kurochan001/kirimasim-unr/blob/eed9ec6d401610b2d61d50d147a3148f930729ad/tests/README.md#例題-l2) take RTL and expectations from this suite. In return, optional proof experiments here use its [build instructions](https://github.com/kurochan001/kirimasim-unr/blob/e371ef27611cb7da0e1b5b29e99c6d020c7ecc3f/tools/build-proof-tools.sh). `CERT_CHECK` points to the fork's [certificate script](https://github.com/kurochan001/kirimasim-formal/blob/97fcdeb53dc7933edd69deaecd348a6d5db38ddb/scripts/certificate_check.py). |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | Runs test plans and aggregates results | It can judge formal checks recorded by a runner, and UNR emits `formal.json` for it. Direct integration with this suite is future work. |
| [kirima-meta](https://github.com/kurochan001/kirima-meta/blob/main/manifest.toml) | Tracks repositories and revisions across the series | Since [December 24, 2026](https://github.com/kurochan001/kirima-meta/pull/9) the manifest includes the fork, the native checker and this suite, which is registered as depending on both checkers and kirimasim. [versions.json](../versions.json) still decides the revisions used by CI. |

## Where to start investigating

| Observation | First check |
|---|---|
| Predicted failure time differs from `--plan` | [RTL](../rtl), [reference model](../oracle.py) and [depth definition](spec.md#2-initial-contract) |
| Only one checker disagrees on a verdict or witness | Compare logs and `report.json` for the same `design.sv`. Different input sequences can both be legal. |
| Verdicts match but replay fails | Generated `tb.sv` and both waves. Check reset, clock, initial state and diagnostic labels. |
| IC3 result cannot be validated | Shell inventory, model number, certificate and external `checked.json`. Review [proof tool setup](induction.md#reproduce-the-experiment). |

The [FAQ](faq.md) walks through concrete directory names and commands.
