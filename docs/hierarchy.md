# Repeated property labels in child instances

[日本語](hierarchy.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

[branches.sv](../rtl/branches.sv) instantiates the same module as `left` and `right`. Each of `ap_sample` and `cp_high` on a single source line becomes two distinct checks. The per-instance `BAD` parameter inverts data on one or both sides.

## Limits of the pinned tools

| Tool | Observed behavior |
|---|---|
| kirimasim-formal `38d1670` and kirimasim-formal-native `ea9a90e` | Both `report.json` files use paths relative to the top, including `left.ap_sample` and `right.ap_sample`. |
| Upstream shell in the fork | The Tcl inventory, `raw.json` and VCDs retain full names such as `branches.left.ap_sample`. |
| kirimasim | Diagnostic paths `tb.dut.left` and `tb.dut.right` distinguish violations on the same line. |

## Require verdicts from both CLIs

[Set the paths to the pinned executables](../README.md#use-prebuilt-tools). The standard `./check.sh --all runs/ci-local` saves this suite in `hierarchy-both`. For a standalone run, specify `--both`.

```bash
python3 hierarchy.py --both --out runs/hierarchy-01
python3 hierarchy.py --both --audit runs/hierarchy-01
```

The [probe](../hierarchy.py) records exit codes, verdicts, witnesses and replays under `informal` and `native`. It also cross-checks the shell inventory and report, counting each witness once. Four cases across three depths and two checkers give [24 verdicts, 64 witnesses and 16 replay pairs](results-hierarchy-both-2026-12-30.json).

## Procedure

After initial reset the circuit captures input at sample 1. The first result is visible at sample 2. Depth 2 misses the mutant failures and all three covers. At depths 3 and 5 every cover is hit and the following violations are visible.

| Case | Failures at sample 2 |
|---|---|
| ok | None |
| left | left.ap_sample |
| right | right.ap_sample |
| both | left.ap_sample and right.ap_sample |

`both-d3/informal/left.ap_sample/mutant/sim.log` reports two violations at 25 ns. Native replays are under `both-d3/native/`. For each counterexample we check the full set of expected instances, labels and times. Neither side fails on the control.

Use `python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both` for a saved standard run. The audit checks the original and saved RTL, inventories, verdicts, witnesses and both replays without invoking the checkers. A mode mismatch fails the audit.

## Earlier results

The CLI at `97fcdeb` rejected child labels with exit code 3. The diagram below records how we checked native verdicts and upstream shell evidence separately on that build. Omit `--both` for [legacy runs and audits](history.md#hierarchical-labels-before-the-fork-update).

[![left and right share labels. The native checker uses left.ap_sample, the upstream shell branches.left.ap_sample and kirimasim tb.dut.left. The fork's CLI exits 3.](diagrams/hierarchy-labels.svg)](diagrams/hierarchy-labels.svg)

On December 23, 2026, [Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) with the native checker at [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) matched all 12 native verdicts and all 12 shell probes. Each side had 32 witnesses and 8 replay pairs.

On December 16, 2026, the native checker pinned at the time still rejected child instances. Source builds on macOS arm64 matched all 12 probes across 4 cases and 3 depths. We checked 24 upstream cover witnesses and 8 counterexamples and ran 16 simulations across the mutant and control.
