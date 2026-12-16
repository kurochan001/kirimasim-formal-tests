# Repeated property labels in child instances

[日本語](hierarchy.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

[branches.sv](../rtl/branches.sv) instantiates the same module as `left` and `right`. Each of `ap_sample` and `cp_high` on a single source line becomes two distinct checks. The per-instance `BAD` parameter inverts data on one or both sides.

## Limits of the pinned tools

| Tool | Observed behavior |
|---|---|
| kirimasim-formal | After upstream processing, the added CLI exits 3 because `branches.left.ap_sample` is not a simple identifier. No shared `report.json`. |
| kirimasim-formal-native | Unsupported instance `left` leads to exit 2 and no shared `report.json`. |
| Upstream shell in the fork | Qualified names survive in the Tcl inventory, `raw.json` and VCDs. Check each independently. |
| kirimasim | Diagnostic paths `tb.dut.left` and `tb.dut.right` distinguish violations on the same line. |

Both CLIs have incomplete hierarchy support. The [probe](../hierarchy.py) checks the exact limitations and diagnostics, then validates shell evidence separately. It neither counts exits 3 or 2 as bounded successes nor synthesizes a shared report. If CLI behavior changes, the probe fails. Revisit the hierarchical ID contract and migration into the shared suite.

## Procedure

[Set the paths](../README.md#use-prebuilt-tools) for `INFORMAL`, `NATIVE` and `KIRIMASIM`.

```bash
python3 hierarchy.py --out runs/hierarchy-01
```

After initial reset the circuit captures input at sample 1. The first result is visible at sample 2. Depth 2 misses the mutant failures and all three covers. At depths 3 and 5 every cover is hit and the following violations are visible.

| Case | Failures at sample 2 |
|---|---|
| ok | None |
| left | left.ap_sample |
| right | right.ap_sample |
| both | left.ap_sample and right.ap_sample |

`both-d3/left.ap_sample/mutant/sim.log` reports two violations at 25 ns. For each counterexample compare all expected instance, label and time combinations. Neither side fails on the control. Inspect `scope`, `cli_exit_codes` and `shell_hits` in `summary.json`.

On December 16, 2026, [pinned source builds](../versions.json) on macOS arm64 matched all 12 probes across 4 cases and 3 depths. We checked 24 upstream cover witnesses and 8 counterexamples and ran 16 simulations across the mutant and control.
