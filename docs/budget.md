# What can you trust after a timeout?

[日本語](budget.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

A checker that runs out of time may still have found counterexamples and cleared part of the search. It must never report the rest as safe. This suite compares the native checker's time budgets and reasons from [draft 0.3](spec-0.3.md#3-time-budgets-and-reasons-for-missing-goals-d2-f1-f2-n1) with the [reference model](../oracle.py).

```bash
export INFORMAL=/path/to/kirimasim-formal NATIVE=/path/to/kirimasim-formal-native KIRIMASIM=/path/to/kirimasim
python3 budget.py --out runs/budget-01
python3 budget.py --audit runs/budget-01
```

Keep upstream `informal` beside `INFORMAL`. `./check.sh --budget` runs the same suite, and `./check.sh --all` includes it. `--audit` rechecks saved reports, witnesses and replay waves without the tools.

## A known answer that takes too long to find

Twelve pigeons cannot each have one of eleven holes without sharing. The pigeonhole principle makes this obvious, but a SAT-based search has many assignments to rule out. In [pigeons.sv](../rtl/pigeons.sv) the 132-bit input `seat` assigns the holes. `full` becomes 1 only if everyone is seated without sharing. `ap_fit` checks that this never happens.

The `STUCK_BUSY` fault holds `busy` at 1. Its violation appears at sample 2, one sample before the hard question.

[![pigeons_busy at depth 5. A query limit stops only ap_fit at sample 3. A total limit stops every search at sample 3. Both keep the violation and the cover hit at sample 2.](diagrams/budget-search.svg)](diagrams/budget-search.svg)

We do not enumerate all 2¹³² values of `seat`. The [reference model](../pigeon_model.py) uses one representative. [Unit tests](../test_budget.py) enumerate smaller sizes to confirm that no valid seating exists.

## Six kinds of run

| Kind | Cases | Limit | Runs | What it checks |
|---|---|---|---:|---|
| `complete` | Every case in eight [standard suites](../README.md#choose-an-individual-suite) | 30 s per query | 417 | Verdicts, reasons and checked samples match the reference exactly |
| `short-query` | Same | 1 ms per query | 417 | The report makes no false claim, wherever the search stops |
| `short-total` | Counter at depths 254–256 | 1 s in total | 6 | Same |
| `hard-query` | Pigeons, native | 0.5 s per query | 2 | Only `ap_fit` stays open. The other goals finish. |
| `hard-total` | Pigeons, native | 2 s in total | 2 | The violation and cover hit found before the timeout are kept |
| `hard-fixed` | Pigeons, fork | Fixed, 3 s per query | 2 | The fork also leaves `ap_fit` open and returns the same violation and cover hit |

For faulty `hard-*` cases we [replay the counterexample](regression.md#compare-replay-waves) in four-state simulation. Separately, we try five accepted and 25 rejected option lists. Zero, negative numbers, fractions, units, out-of-range values and duplicates must exit with 2 and leave no output directory. A call with only the original four arguments must keep its output format.

## A pass that does not depend on speed

In `short-*` runs the number of open goals varies with the machine. We therefore check each report instead of comparing counts.

| Report | Accepted when |
|---|---|
| Violation or cover hit | Its sample is the first one in the reference model, and the `trace` satisfies the assumptions, transitions and property |
| `checked_samples` is N | No violation or hit was missed in samples 0 through N−1 |
| `BOUNDED_SAFE`, `NOT_REACHED` | The search reached the full depth with reason `bound_exhausted` |
| `INCONCLUSIVE` | The reason is a requested limit or conflicting assumptions |
| Overall verdict and exit code | They follow from the individual results. A remaining timeout rules out `BOUNDED_SAFE`. |

## Can the suite find faults?

On December 23, 2026, we planted each of these faults in a copy of the pinned source. The suite detected all eight.

| Planted fault | Detected by |
|---|---|
| Count the timed-out sample as checked | `checked_samples`, pigeons |
| Treat a timeout as a finished search | `checked_samples`, pigeons |
| Finish a long bound without checking the rest | Missed events at depths 254–256 |
| Leave timeouts out of the overall verdict | Only the correct pigeons circuit |
| Report a timeout as `unknown` | Reasons |
| Record a different limit from the requested one | `budget` |
| Count samples after a counterexample as checked | `checked_samples` |
| Ignore the total limit | Upper bound on elapsed time |

## Scope

[Linux CI on December 30, 2026](https://github.com/kurochan001/kirimasim-formal-tests/actions/runs/52651800322) with native `ea9a90e` checked 851 detailed reports and 25 rejected options, totaling 876 checks. We verified 1,741 witnesses and three replay pairs. See [earlier builds](history.md) for the December 23 results.

Budgets and reasons belong to draft 0.3, so we count them apart from the 0.2 verdicts shared by both CLIs. The fork's CLI has no limit options and writes no reasons. Memory use and the time spent parsing inputs or writing results are outside the budget.
