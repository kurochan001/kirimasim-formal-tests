# kirimasim-formal-tests

[日本語](README.ja.md) · [Your first counterexample](docs/getting-started.md) · [Documentation guide](docs/README.md) · [FAQ](docs/faq.md) · [Glossary](docs/glossary.md)

[![Formal regression](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-formal-tests/actions/workflows/regression.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

We give the same SystemVerilog design to two formal checkers and ask **which inputs break which property, and on which cycle?** A Python model derives the expected results from the specification. The kirimasim simulator replays each counterexample on the faulty and correct designs.

[Quick start](#quick-start) · [Run the regression](#use-prebuilt-tools) · [Results](docs/results.md) · [Earlier runs](docs/history.md)

## Regression scope

**December 30, 2026** · [Linux CI at `7c8abd9`](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) passed 181 unit tests and all 13 standard suites.

| Check | Verified results |
|---|---|
| [Bounded checks with the pinned builds](docs/results.md#standard-regression) | 1,560 checks, 7,013 witnesses and 707 replay pairs. All 681 `FAILED` verdicts caught intentional faults. |
| Separate counts in the standard regression | 22 [variable-divisor rejections](docs/operators.md), 12 [shell probes for hierarchical labels](docs/hierarchy.md) and 876 [time budget checks](docs/budget.md) |
| Additional CI steps after `--all` | 30 [fixed-length rewrites](docs/properties.md#recheck-the-lost-results) and three [formal plan items](docs/formal-plan.md). The independent invariant check verified 52 assertions and 22 replay pairs. |

**Newer fork comparison.** The [macOS run with `38d1670`](docs/results.md#december-30-hierarchical-labels-on-the-newer-fork) obtained CLI verdicts for all 12 hierarchy cases, bringing the bounded count to 1,572. Standard CI uses the revisions in [versions.json](versions.json).

### Interpreting a verdict

- The pinned fork can omit a generate branch with `inside` in its condition and incorrectly report `BOUNDED_SAFE`. Fork `38d1670` rejects that input. See the [reproducer and upgrade plan in issue 2](https://github.com/kurochan001/kirimasim-formal-tests/issues/2).
- Both fork revisions missed seven violations and three cover hits when `disable iff` became true after the outcome was already certain. See the [seven affected forms and the workaround](docs/properties.md#recheck-the-lost-results).
- A bounded check says nothing about samples beyond the chosen depth. See [why a test can pass with a FAILED verdict](docs/faq.md#why-can-a-test-pass-with-failed).

## Quick start

Run these commands from the repository root on Linux or macOS. They require only Bash and Python 3.10 or later with its standard library.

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

The standard regression uses the [InFormal fork](https://github.com/kurochan001/kirimasim-formal) at `97fcdeb`, the [native checker](https://github.com/kurochan001/kirimasim-formal-native) at `ea9a90e` and [kirimasim](https://github.com/kurochan001/kirimasim) 0.7.5. See [tool roles and differences from current development branches](docs/related-repositories.md).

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
python3 hierarchy.py --audit runs/ci-local/hierarchy
python3 budget.py --audit runs/ci-local/budget
```

[Output files and audits](docs/running.md#inspect-results) · [Shared specification 0.2](docs/spec.md) · [Draft 0.3](docs/spec-0.3.md) · [Developer handoff](HANDOFF.md)

## Scope and license

The checks cover single-clock synchronous designs with scalar and packed vector signals. New work in this repository uses [Apache-2.0 WITH LLVM-exception](LICENSE). External engine sources and executables are distributed separately.
