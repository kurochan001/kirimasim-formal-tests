# kirimasim-formal-tests

We use AI to assist development. People decide specifications and acceptance. [AI policy](AI_POLICY.md)

[日本語](README.ja.md)

[Your first counterexample](docs/getting-started.md) · [Documentation guide](docs/README.md) · [FAQ](docs/faq.md) · [Glossary](docs/glossary.md) · [Quick start](#quick-start) · [Run the regression](#use-prebuilt-tools) · [Results](docs/results.md) · [Earlier runs](docs/history.md)

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

### Use of commercial simulators and other commercial EDA tools

Commercial software licenses may restrict reverse engineering, use of a product to develop competing products, and publication of comparisons and evaluation results.

To avoid license violations, keep development independent and make verification reproducible, this project prohibits the following activities regardless of the license terms of any individual product.

- Running commercial simulators or other commercial electronic design automation (EDA) tools for the purpose of development, investigation, comparison, or verification within this project
- Comparing behavior, performance or results with those of these products
- Reverse engineering these products or investigating how they work internally
- Asking a third party to perform any of the above activities
- Using or posting output or diagnostics from these products

This prohibition also covers third-party results, anonymized excerpts and summaries. Sharing this material through file attachments or external links is also prohibited.

Base implementation and verification on published standards and specifications, minimal examples you create to reproduce the behavior, analytical solutions, independent reference models and [open-source tools approved by the project](docs/OPEN_SOURCE_TOOLS.md).

## Project overview

We give the same SystemVerilog design to two formal checkers and ask **which inputs break which property, and on which cycle?** A Python model derives the expected results from the specification. The kirimasim simulator replays each counterexample on the faulty and correct designs.

## Regression scope

**December 30, 2026** · [Linux CI at `b440d75`](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52661721217) and macOS arm64 passed 187 unit tests and all 13 standard suites with the [pinned builds](versions.json). The bounded total includes 24 [hierarchical label checks](docs/hierarchy.md) across four cases, three depths and both checkers.

| Check | Verified results |
|---|---|
| [Standard bounded checks](docs/results.md#standard-regression) | 1,572 checks, 7,045 witnesses and 715 replay pairs. All 687 `FAILED` verdicts caught intentional faults. |
| Separate counts in the standard regression | 22 [variable-divisor rejections](docs/operators.md) and 876 [time budget checks](docs/budget.md) |
| Additional CI checks alongside `--all` | Two [generate conditions](docs/running.md#check-generate-conditions), 30 [fixed-length rewrites](docs/properties.md#recheck-the-lost-results) and three [formal plan items](docs/formal-plan.md). The independent invariant check verified 52 assertions and 22 replay pairs. |

### Interpreting a verdict

- The fork CLI rejects `N inside {2, 3}` in a generate condition with exit code 2. Writing `N == 2 || N == 3` in the [example](rtl/generate_inside.sv) exposes the failure at sample 1. Invoking the upstream shell directly bypasses this check.
- The pinned fork missed seven violations and three cover hits when `disable iff` became true after the outcome was already certain. See the [seven affected forms and the workaround](docs/properties.md#recheck-the-lost-results).
- A bounded check says nothing about samples beyond the chosen depth. See [why a test can pass with a FAILED verdict](docs/faq.md#why-can-a-test-pass-with-failed).

## Quick start

Run these commands from the repository root on Linux or macOS. They require only Bash and Python 3.12 or later with its standard library.

```bash
./check.sh --self-test
python3 run.py --extended --depths 3..4 --plan
```

`--plan` prints expected results without launching either checker. For the faulty rising edge detector `edge_repeat`, increasing the depth from 3 to 4 includes sample 3, when the pulse should have gone low.

```text
edge_repeat       3    BOUNDED_SAFE    cp_flush=2 cp_high=2
edge_repeat       4    FAILED          ap_quiet=3 cp_flush=2 cp_high=2
```

[Follow the waveform and RTL](docs/regression.md) · [Read your first counterexample on an interrupt circuit](docs/getting-started.md)

## How the checks work

[![The checkers read one design. Python checks both verdicts and witnesses. The same counterexample drives the faulty and correct circuits.](docs/diagrams/verification-flow.svg)](docs/diagrams/verification-flow.svg)

The two checkers can return different input sequences. We check each one against the [reference model](oracle.py) sample by sample, including assumptions, state transitions, violations and cover hits.

## Related repositories

The standard regression uses the [InFormal fork](https://github.com/kurochan001/kirimasim-formal) at `38d1670`, the [native checker](https://github.com/kurochan001/kirimasim-formal-native) at `ea9a90e` and [kirimasim](https://github.com/kurochan001/kirimasim) 0.7.5. See [tool roles and differences from current development branches](docs/related-repositories.md).

### Use prebuilt tools

This example assumes sibling checkouts built at the [pinned revisions](versions.json). Keep the matching `informal` executable alongside `INFORMAL`. Local runs use the binaries you specify.

```bash
export INFORMAL="$PWD/../kirimasim-formal/target/release/kirimasim-formal"
export NATIVE="$PWD/../kirimasim-formal-native/build/kirimasim-formal-native"
export KIRIMASIM="$PWD/../kirimasim/build/src/driver/kirimasim"
./check.sh --all runs/ci-local
```

Choose a new output directory or omit it to create one under `runs/` automatically. The full `--all` run requires the four-state simulator.

### Choose an individual suite

Preview FIFO expectations with `python3 run.py --fifo --plan` and run the suite with `./check.sh --fifo`. The [run guide](docs/running.md) lists the commands for all 13 suites, checker support and CI triggers.

## Inspect results

Start with `runs/ci-local/summary.md` for the outcome of each suite. The top-level `summary.json` holds executable SHA-256 hashes and counts. For the opening example, the native verdict is in `extended/edge_repeat-d4/native/report.json` under the run directory.

### Recheck saved results

Use Python and the same test code to check trusted local runs without the engines.

```bash
python3 audit_results.py extended runs/ci-local/extended
python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both
python3 budget.py --audit runs/ci-local/budget
```

[Output files and audits](docs/running.md#inspect-results) · [Shared specification 0.2](docs/spec.md) · [Draft 0.3](docs/spec-0.3.md) · [Developer handoff](HANDOFF.md)

## Scope and license

The checks cover single-clock synchronous designs with scalar and packed vector signals. New work in this repository uses [Apache-2.0 WITH LLVM-exception](LICENSE). External engine sources and executables are distributed separately.
