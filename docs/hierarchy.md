# Repeated property labels in child instances

[日本語](hierarchy.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

[branches.sv](../rtl/branches.sv) instantiates the same module as `left` and `right`. Each of `ap_sample` and `cp_high` on a single source line becomes two distinct checks. The per-instance `BAD` parameter inverts data on one or both sides.

## Limits of the pinned tools

| Tool | Observed behavior |
|---|---|
| kirimasim-formal | After upstream processing, the added CLI exits 3 because `branches.left.ap_sample` is not a simple identifier. No shared `report.json`. |
| kirimasim-formal-native | Writes a shared `report.json` with IDs relative to the top, such as `left.ap_sample`. |
| Upstream shell in the fork | Qualified names survive in the Tcl inventory, `raw.json` and VCDs. Check each independently. |
| kirimasim | Diagnostic paths `tb.dut.left` and `tb.dut.right` distinguish violations on the same line. |

[![left and right share labels. The native checker uses left.ap_sample, the upstream shell branches.left.ap_sample and kirimasim tb.dut.left. The fork's CLI exits 3.](diagrams/hierarchy-labels.svg)](diagrams/hierarchy-labels.svg)

The [probe](../hierarchy.py) checks native verdicts, witnesses and replays like any other bounded suite. For the fork it checks the CLI's exact diagnostic, then validates shell evidence separately. It never counts exit 3 as a bounded success or synthesizes a shared report. If either behavior changes, the probe fails.

## Procedure

[Set the paths](../README.md#use-prebuilt-tools) for `INFORMAL`, `NATIVE` and `KIRIMASIM`.

```bash
python3 hierarchy.py --out runs/hierarchy-01
python3 hierarchy.py --audit runs/hierarchy-01
```

After initial reset the circuit captures input at sample 1. The first result is visible at sample 2. Depth 2 misses the mutant failures and all three covers. At depths 3 and 5 every cover is hit and the following violations are visible.

| Case | Failures at sample 2 |
|---|---|
| ok | None |
| left | left.ap_sample |
| right | right.ap_sample |
| both | left.ap_sample and right.ap_sample |

`both-d3/left.ap_sample/mutant/sim.log` reports two violations at 25 ns. For each counterexample compare all expected instance, label and time combinations. Neither side fails on the control. Native replays are under `both-d3/native/`. In `summary.json`, each result has a `native` and a `shell` entry with its exit code, hits, witnesses and replay pairs.

## Require verdicts from both CLIs

The fork at [38d1670](https://github.com/kurochan001/kirimasim-formal/commit/38d1670b5aa557b4c9f68290efcdef2e4614a5ba) reports separate left and right labels in the shared format. Point `INFORMAL` at this build, with its matching `informal` executable in the same directory. The default pin is still listed in [versions.json](../versions.json).

```bash
python3 hierarchy.py --both --out runs/hierarchy-both-01
python3 hierarchy.py --both --audit runs/hierarchy-both-01
```

On December 30, 2026, the macOS arm64 run with native `ea9a90e` and kirimasim 0.7.5 matched 24 verdicts across four cases, three depths and two engines. We checked 64 witnesses and 16 replay pairs. Each row includes the exit code and status of both `informal` and `native`. We also check the fork's shell inventory, `raw.json` and VCDs, counting each witness once. For a simultaneous failure see `both-d3/informal/left.ap_sample/mutant/sim.log`.

`--audit` rechecks the original design, the fork's saved RTL, inventories, verdicts, evidence and both sides of each replay without executables. Select the same mode used to create the archive. A mode mismatch fails the audit. We compare recorded exit codes with expectations. The original processes are never rerun during the audit.

For all 13 suites use `python3 regression.py --hierarchy-both --informal "$INFORMAL" --native "$NATIVE" --sim "$KIRIMASIM" --out runs/all-both-01`. The hierarchy records go into `hierarchy-both`. The default `./check.sh --all` checks the pinned behavior.

## Earlier results

On December 23, 2026, [Linux CI](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583) with the native checker at [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) matched all 12 native verdicts and all 12 shell probes. Each side had 32 witnesses and 8 replay pairs.

On December 16, 2026, the native checker pinned at the time still rejected child instances. Source builds on macOS arm64 matched all 12 probes across 4 cases and 3 depths. We checked 24 upstream cover witnesses and 8 counterexamples and ran 16 simulations across the mutant and control.
