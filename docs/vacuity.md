# Can a proven property ever trigger?

[日本語](vacuity.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

A one-entry FIFO cannot violate the rule “If there is a second item, move it to the head after a read.” It has no room for that second item. When an implication holds because its premise can never be true, we call this **vacuity**. Such a proof leaves the actual move operation untested.

[vacuity.py](../vacuity.py) uses IC3 in the upstream shell to ask three separate questions about the correct [FIFO](fifo.md), [bus with independent reads and writes](bus.md) and [read burst controller](burst.md).

| Question | Yes | No |
|---|---|---|
| Does each assertion hold in every reachable state? | Invariant | A counterexample fails the test |
| Can a path trigger that assertion's premise? | Trace reaching the premise | Invariant excluding the premise |
| Can each cover be reached? | Trace reaching the target | Invariant excluding the target |

## Reproduce the experiment

Follow the [proof tool setup](induction.md#reproduce-the-experiment) to set `INFORMAL`, `PROOF_TOOLS` and `CERT_CHECK`. Standard CI and `./check.sh --all` omit the external checkers.

```bash
python3 vacuity.py --out runs/vacuity-01
```

1. Run five configurations with initial reset and again with continuous reset. Continuous reset also admits legal inputs. Check assumption consistency over 12 samples.
2. Match labels to model numbers. Require the appropriate certificate or trace for every assertion, premise and cover. Check invariants and bit-level traces externally. Timeouts, missing evidence and unexpected vacuity fail the test.
3. Read RTL waves and validate assumptions and all transitions with the reference model. Every assertion here uses `|=>`. Check its premise at the penultimate sample and cover hits at the final sample.
4. The output `report.json` stores per-configuration `vacuous`, checked `rtl_samples`, counts and hashes. Subdirectories contain designs, shell inventories, models, certificates, waves and external results.

## Results on December 16, 2026

| Normal configuration | Assertions | Premises reached | Premises unreachable | Covers reached |
|---|---:|---:|---:|---:|
| One-entry FIFO | 8 | 7 | 1 | 6 |
| Three-entry FIFO | 8 | 8 | 0 | 6 |
| Bus, no extra delay | 12 | 12 | 0 | 10 |
| Bus, two extra cycles | 12 | 12 | 0 | 10 |
| Read bursts | 8 | 8 | 0 | 8 |
| Total | 48 | 47 | 1 | 40 |

The one-entry FIFO hits all six covers but cannot satisfy `rst_n && pop && v1`, the premise of `ap_shift`. The three-entry FIFO admits writes at samples 1 and 2 and a read at sample 3. Sample 4 shows the second item moving forward.

[![For the same two writes and one read, the one-entry FIFO refuses the second item and the premise never holds. In the three-entry FIFO it holds at sample 3 and the second item becomes the head.](diagrams/vacuity-shift.svg)](diagrams/vacuity-shift.svg)

With all five configurations held in reset, only the five `ap_reset` assertions trigger. The other 43 premises and all 40 covers are unreachable. Across both modes, external tools checked 180 invariants (96 properties, 44 premises, 40 covers) and 92 traces (52 premises, 40 covers).

The pinned and [comparison builds](results.md#comparison-builds) agreed. This experiment uses upstream `informal` and external checkers. It trusts the translation from RTL to the bit-level model. Both CLI verdicts remain bounded.
