# Frequently asked questions

[README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [Related repositories](related-repositories.md) · [Results and reproduction](results.md) · [日本語](faq.ja.md)

Before using a result as evidence, check the conditions in [open-source tools and approved uses](OPEN_SOURCE_TOOLS.md).

[Setup](#setup) · [Verdicts](#verdicts) · [Counterexamples and replay](#counterexamples-and-replay) · [Scope and proofs](#scope-and-proofs) · [Saved results](#saved-results)

## Setup

### What can I do with just this repository?

With Bash and Python 3.12 or later you can run the unit tests and calculate expectations from the reference model. Run these commands from the repository root.

```bash
./check.sh --self-test
python3 run.py --extended --depths 3..4 --plan
```

`--plan` leaves the checkers idle. For a measured run, [set three executable paths](../README.md#use-prebuilt-tools). You can skip the handbook and the other series repositories.

### Why is an executable missing?

`INFORMAL` points to the fork's added CLI, `kirimasim-formal`. Put upstream `informal` beside it. `NATIVE` points to the native checker and `KIRIMASIM` to the replay simulator. Check the configured paths in Bash.

```bash
for exe in "$INFORMAL" "$(dirname "$INFORMAL")/informal" "$NATIVE" "$KIRIMASIM"; do
  if test -x "$exe"; then printf 'OK  %s\n' "$exe"; else printf 'NG  %s\n' "$exe"; fi
done
```

Local runs use your binaries without switching to the revisions in [versions.json](../versions.json). `./check.sh --all` requires four-state replay. See [how the tools fit together](related-repositories.md).

### Should I use the pinned or the latest tools?

| Goal | Revision |
|---|---|
| Compare counts with these documents or CI | The pins in [versions.json](../versions.json) |
| Try new checker features | Each repository's `main`. Read [how it differs from the pin](related-repositories.md#pinned-and-latest-revisions) first. |
| Move a pin | Pass every standard suite and CI with the new revision, then update `versions.json` and the [results](results.md) |

### What if the output directory already exists?

To keep records separate, the runner requires a fresh path. Omit the directory with `./check.sh --all` to generate one under `runs/`. When calling `run.py` directly, choose a new path on each run.

```bash
out="runs/edges-$(date -u +%Y%m%dT%H%M%SZ)-$$"
python3 run.py --extended --depths 3..4 \
  --informal "$INFORMAL" --native "$NATIVE" --sim "$KIRIMASIM" --out "$out"
python3 audit_results.py extended "$out" --depths 3..4
```

This runs 15 extended cases × 2 depths × 2 checkers. Expect 60 runs, 96 witnesses and 20 replay pairs with the pinned tools. Both endpoints of `--depths` are included.

## Verdicts

### Why can a test pass with FAILED?

`FAILED` means a checker found a violation. The runner sets `passed: true` when it confirms the expected result and evidence. For example, `edge_repeat` deliberately keeps a pulse high too long.

| Depth | Expected verdict | Observation | What makes the test pass |
|---:|---|---|---|
| 3 | `BOUNDED_SAFE` | No violation through sample 2. Both covers hit. | Verdict and witnesses match. |
| 4 | `FAILED` | `ap_quiet` fails at sample 3. | Correct label, time and counterexample. During replay only the mutant fails. |

See how one extra sample affects the result in the [waveform and RTL](regression.md#1-why-the-bug-first-appears-at-depth-4). With the [December 30 pins](results.md#standard-regression), 687 of 1,572 bounded checks gave `FAILED`. Each caught the intended fault.

### How do INCONCLUSIVE and INCONSISTENT differ?

| Verdict | Meaning | Example | What to check next |
|---|---|---|---|
| `INCONCLUSIVE` | Legal inputs exist, but required evidence is missing | `irq_masked` forbids simultaneous requests, so the required `cp_both` is out of reach | Missed covers, depth and overly strong assumptions |
| `INCONSISTENT` | No legal input sequence reaches the requested depth | `irq_conflict` requires reset and its release at the first sample | The conflicting assumptions and the first impossible sample |

The [verdict order diagram](glossary.md#verdicts) shows how these relate to the other verdicts.

### Does exit code 2 mean conflicting assumptions?

Check the report directories and logs for both CLIs. The code alone is ambiguous.

| Observation | Where to look |
|---|---|
| `INCONSISTENT` in `report.json` | Assumptions and first impossible sample, recorded as `first_illegal` by the native checker |
| Native diagnostic names a rejected vector port and there is no report | The native build. It predates [vector support](vectors.md), so rebuild the [pinned revision](../versions.json). |
| Invalid input, wrong executable or existing output directory | Runner stderr and backend logs. These do not count as an expected rejection. |

### Why keep a counterexample after the assumptions conflict?

In [`prefix_stop3`](prefix.md), the violation is established at sample 2. The assumptions become impossible at sample 3. At depth 4 the overall verdict is `INCONSISTENT`, but the inputs through sample 2 are legal. The runner replays this counterexample too.

### Can I use a result that timed out?

You can use any counterexample or cover hit it found. `FAILED` remains valid with its counterexample even if other goals timed out. Open goals stay `INCONCLUSIVE`. With `--details` the native checker records the samples it finished in `checked_samples` and why it stopped in `reason`. The [time budget suite](budget.md) shows a deliberate timeout.

### Can I rely on BOUNDED_SAFE from the fork?

The fork can miss a violation when the outcome is certain partway through a sequence. Split `a |-> b ##1 c` into `a |-> b` and `a |=> c`. See the [seven forms and the workaround](properties.md#recheck-the-lost-results).

The pinned CLI at `38d1670` rejects `N inside {2, 3}` in a generate condition with exit code 2. The previous fork could drop the branch and incorrectly declare the input safe. The [explicit comparison control](running.md#check-generate-conditions) exposes the failure at sample 1.

## Counterexamples and replay

### Can the two checkers return different inputs?

Yes. Several sequences may reach the same earliest violation. For each sequence we check the assumptions, every state transition, the label and the first observation. A replay pair uses identical inputs on both the mutant and control.

### Where are the counterexamples and diagnostics?

After `./check.sh --all runs/ci-local`, open `runs/ci-local/extended/edge_repeat-d4/`. Inspect the files in this order.

| Relative path | What to check |
|---|---|
| `design.sv` | Common input and fault switches |
| `native/report.json` | `sample` is 3 for `ap_quiet` and `trace` includes samples 0–3 |
| `informal/report.json` | The `work/*.vcd` file referenced by `vcd` for the same label |
| `native/mutant/sim.log` and `native/control/sim.log` | Only the mutant reports the failure at 35 ns (35,000 ps) |
| `trace.vcd` in each replay directory | Both versions receive the same inputs and visit the expected states |

Multiple assertion violations have separate label directories, such as `native/ap_count/mutant/`. If a tool failed before writing `report.json`, read `native.log` or `informal.log`.

### Why are there zero replay pairs or more pairs than FAILED verdicts?

Individual suites skip replay when `KIRIMASIM` is unset. Cover hits alone also produce zero replays. If several assertions fail in one run, each label gets a replay. The [lost read request](burst.md) breaks both `ap_count` and `ap_enqueue`.

## Scope and proofs

### Do both tools support vectors?

Yes, for the [tested packed vectors](vectors.md). `./check.sh --vectors-both` requires bounded verdicts and evidence from both, and the standard regression runs it. The older `--vectors` suite expects a native rejection, so it fails with the native build in [versions.json](../versions.json). A passing rejection test never counts as a vector check.

### Do all cover hits establish correctness?

Cover hits alone leave transitions unchecked. In [table 78dc](machines.md#matching-first-visits-can-hide-a-bad-transition) every first visit matches despite a wrong transition. The [one-entry FIFO](vacuity.md) hits every cover but never triggers the assertion for moving a second item.

### Is depth 256 without a counterexample an unbounded proof?

Depth 256 observes samples 0 through 255. Later safety requires separate evidence. The [induction](induction.md) and [IC3](ic3.md) experiments use external tools to check bit-level evidence from the upstream shell. We still trust the RTL translation. Both shared CLIs report bounded verdicts.

### Why can IC3 depth and VCD length differ?

First check whether a number refers to a final sample index or a sample count. IC3's bit-level trace and the RTL waveform may also follow different legal paths. In [table 1](ic3.md#two-trace-lengths), the bit-level trace includes another reset. Standard BMC still requires matching first observations.

## Saved results

### Which audit command should I use?

| Saved records | Example | Checks |
|---|---|---|
| Individual suite | `python3 audit_results.py extended runs/ci-local/extended` | Summary, JUnit, designs, evidence and both replays |
| Summary only | Add `--summary-only` to the command above | Summary and JUnit without loading waves |
| First eight generated tables | `python3 audit_sweep.py --stop 8 runs/ci-local/machines` | Range, counts, matching builds, verdicts and samples. Successful waves were checked at run time. |
| Hierarchical labels | `python3 hierarchy.py --both --audit runs/ci-local/hierarchy-both` | Both verdicts, instance paths, shell inventory, witnesses and replays. [Earlier runs](history.md) use a different mode. |
| Generate conditions | `python3 generate_check.py --audit runs/generate-01` | Diagnostic, control verdict and waveform. [Saved separately](running.md#check-generate-conditions). |
| Time budgets | `python3 budget.py --audit runs/ci-local/budget` | Completion reasons, evidence and replay waves |
| First eight IC3 tables | `python3 audit_proofs.py --stop 8 runs/ic3` | [Saved archives](ic3.md) and check results. Add `--recheck` to rerun external checkers. |

Match custom `--depths` when auditing an individual suite. Generated tests exclude the `--stop` endpoint. Repeat `--all-flips` in the audit if the run used it. See [options for older archives](history.md#recheck-saved-results-from-earlier-builds).

### Can I add all the counts together?

The extended suite includes the initial 42 runs. The standard and all-depth runs share cases, and the two generated campaigns overlap in fault positions. The [results](results.md) distinguish tool invocations from distinct faults.
