# Earlier runs and archived results

[日本語](history.ja.md) · [Current README](../README.md) · [Run guide](running.md) · [Results and reproduction](results.md)

This page collects the large experiments and older tool instructions previously covered in the README. Use these numbers to interpret older builds. The campaigns share cases or fault positions with other runs, so adding the counts would double-count some checks.

## How the standard regression grew

| Date in 2026 | Scope at the time | Record |
|---|---|---|
| December 13 | Seven interrupt and single-entry buffer cases at three depths on two checkers. 42 runs, 26 witnesses and six replay pairs | [Initial validation](validation.md) · [Baseline](baseline.json) |
| December 15 | A register and edge detector brought the suite to 15 cases at four depths, totaling 120 runs | [Extended regression](regression.md) |
| December 16 | Ten suites with 782 bounded checks and 100 vector input rejections | [Pinned builds at the time](results.md#december-16-ten-suites-with-the-pinned-tools) |
| December 23 | Native vector and hierarchy verdicts, then time budgets, operators and assertion forms. The 13 suites included 1,462 bounded checks and 120 rejections | [Verdicts by suite and chart](results.md#december-23-budgets-operators-and-assertion-forms) |

The extended suite still includes the initial 42 runs. The December 30 update to native `ea9a90e` converted 98 expected rejections to bounded checks. See [counts by revision](results.md#standard-regression).

On December 23, native [2d85e59](https://github.com/kurochan001/kirimasim-formal-native/commit/2d85e596ca637f499e7e535cded0478d2c674e9c) passed [200 vector checks](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/51206816583). On macOS arm64 both that build and [b84a941](https://github.com/kurochan001/kirimasim-formal-native/commit/b84a941) matched the expectations at the time for 296 operator cases, 392 assertion cases and 876 budget checks. The operator and assertion counts include the rejections expected on those builds.

## Large experiments on December 16

| Campaign | Scope and results |
|---|---|
| [All depths](results.md#all-depths) | 80 cases × depths 2–256 × two checkers. Both the pinned and comparison builds ran 40,800 checks each, comprising 35,700 bounded checks and 5,100 native vector rejections. |
| [State machines](results.md#generated-transition-tables) | 393,216 runs with one bit flipped per table across all 65,536 tables. A further campaign used 208,896 runs to flip each of 16 positions in the first 4,096 tables. |
| [IC3 proofs and witnesses](results.md#ic3-certificates-and-traces) | Independent external checks of 210,688 traces and 51,456 invariants across 65,536 tables and four states. |

The [depth summary](depths-2026-12-16.json) and [state machine summary](machines-2026-12-16.json) record revisions, ranges and executable hashes. IC3 was a separate experiment using the upstream shell.

## Hierarchical labels before the fork update

[Earlier CI on December 30](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) used fork `97fcdeb` and svlang `266a4ed`. Its 1,560 bounded checks, 7,013 witnesses and 707 replay pairs excluded 12 separate shell probes. The earlier CLI rejected child labels with exit code 3. Omit `--both` to audit those runs.

```bash
python3 hierarchy.py --audit runs/dec30-old/hierarchy
```

Replace `runs/dec30-old` with the original output directory. To reproduce the 13 suites with the older binaries, pass `--hierarchy-shell` to `regression.py`. The current [`--all`](running.md) saves verdicts from both CLIs in `hierarchy-both`.

## Recheck saved results from earlier builds

Use the original suite name and depths. Replace `runs/dec16` and `runs/dec23` with the directories containing your saved runs.

```bash
# Standard depths before the native checker supported vectors
python3 audit_results.py vectors runs/dec16/vectors

# Operator and assertion archives from native 2d85e59
python3 audit_results.py operators runs/dec23/operators --native-2d85e59
python3 audit_results.py properties runs/dec23/properties --native-2d85e59
```

- Use the suite name `vectors` to audit an old `--vectors` run for the rejection diagnostic, exit code 2 and absence of a verdict. Use [`--vectors-both`](vectors.md) for verdicts and evidence from both pinned checkers today.
- Add `--depths 2..256` for the historical all-depth archives. The [original sweep](results.md#reproduce-the-sweep) used `vectors`.
- Starting with kirimasim 0.7.5, concurrent assertion diagnostics include the label. Keep the original `sim.log` so the audit can read the version banner.
