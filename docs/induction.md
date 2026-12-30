# Distinguishing an induction failure from a reachable bug

[日本語](induction.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

[guard.sv](../rtl/guard.sv) is a two-bit state machine. We ask whether it can enter `11` after its initial synchronous reset. At sample 0, just before reset, the state is unrestricted.

## One step versus two

States are written in `hi, lo` order. With `rst_n=0` every state returns to `00`. Out of reset the transitions are as follows.

| Current | Control sel = 0 | Control sel = 1 | Mutant sel = 0 | Mutant sel = 1 |
|---|---|---|---|---|
| 00 | 00 | 01 | 00 | 01 |
| 01 | 00 | 01 | 00 | **11** |
| 10 | 11 | 11 | 11 | 11 |
| 11 | 11 | 11 | 11 | 11 |

[![The correct circuit reaches only 00 and 01. The one-step failure goes from unreachable 10 to 11. The faulty circuit runs 00, 01, 11 and fails at sample 3.](diagrams/induction-states.svg)](diagrams/induction-states.svg)

1. **Base case.** Initial reset gives `00` at sample 1. Sample 2 is either `00` or `01`. Both satisfy the property.
2. **One-step induction.** Starting from any state satisfying the property permits `10 → 11` even on the control. State `10` is unreachable after reset, so this path is excluded from real counterexamples.
3. **Two-step induction.** Look for two consecutive good states followed by `11`. No predecessor enters `10`, ruling out such a path on the control. Independently check every transition to confirm the high bit stays 0 when it starts at 0.
4. **Real counterexample.** After reset, two consecutive `sel=1` inputs take the mutant along `00 → 01 → 11`. The first violation occurs at sample 3. Replay each counterexample from the two CLIs and upstream shell and check that only the mutant fails at 35 ns.

[induction.py](../induction.py) derives the base, step and reachable set separately from the table. It compares every state and input with the [bit-level reference model](../oracle.py). The report's `graph` encodes states as integers 0–3.

## Reproduce the experiment

[Configure the standard three executables](../README.md#use-prebuilt-tools). This example assumes sibling checkouts of the [pinned fork](../versions.json) and the [kirimasim-unr build script](https://github.com/kurochan001/kirimasim-unr/blob/e371ef27611cb7da0e1b5b29e99c6d020c7ecc3f/tools/build-proof-tools.sh). The first build needs Git, make, C and C++23 compilers and network access. If the checkers are already built, set `PROOF_TOOLS` to that location and skip the build command.

```bash
export PROOF_TOOLS="$PWD/../proof-tools"
bash ../kirimasim-unr/tools/build-proof-tools.sh "$PROOF_TOOLS"
export CERT_CHECK="$PWD/../kirimasim-formal/scripts/certificate_check.py"
python3 induction.py --out runs/induction-01
python3 induction.py --engine informal-ic3 --out runs/ic3-01
```

Local experiments and CI source setup verify the SHA-256 of the [pinned checking script](https://github.com/kurochan001/kirimasim-formal/blob/38d1670b5aa557b4c9f68290efcdef2e4614a5ba/scripts/certificate_check.py). This repository does not include the additional sources or executables.

On December 30 we checked both commands on macOS arm64 with the script from fork `38d1670`. Each run passed four bounded checks, three replay pairs and external validation of a proof and two traces. Only local experiments invoke the external checkers.

| Tested tool, revision and license | Role |
|---|---|
| [Certifaiger 10.4.1, b540f0c, MIT](https://github.com/Froleyks/certifaiger/blob/b540f0c595f07fc4e66c2f7e12de9ad97ce56888/LICENSE) | Generate obligations for the certificate |
| [AIGER 039ec1a, MIT-style terms for the parts used](https://github.com/arminbiere/aiger/blob/039ec1a2cc37d3093ac35c4b6df65336b346f409/LICENSE) | Split and convert obligations with `aigsplit` and `aigtocnf`. Validate counterexamples and premise reachability with `aigsim`. The experiment omits `bliftoaig`, which has separate terms. |
| [Kissat 4.0.4, 8af8e56, MIT-style terms](https://github.com/arminbiere/kissat/blob/8af8e56f174b778aef3aa45af9f739b2a5f492c2/LICENSE) | Check that no counterexample exists to each obligation |

## Compare native k-induction

The [guard runner](formal-plan.md) checks all six results below, validates the control invariant independently and replays the one initialized counterexample. Its proof applies only to the reviewed RTL.

The [pinned](../versions.json) native checker has an experimental `--k-induct` mode. It shows the effect of the step count on the same circuit without the upstream shell or external checkers.

```bash
"$NATIVE" --k-induct ap_safe guard 2 rtl/guard.sv runs/native-k2
python3 -m json.tool runs/native-k2/k-induction.json
```

| Steps K | Control | Mutant (`ESCAPE`) |
|---:|---|---|
| 1 | `STEP_SAT`, exit 4. Fails on `10 → 11` | `STEP_SAT`, exit 4 |
| 2 | `ALL_UNSAT`, exit 0 | `STEP_SAT`, exit 4 |
| 3 | `ALL_UNSAT`, exit 0 | `BASE_FAILED`, exit 1. Real counterexample at sample 3 |

The base case covers K observations starting at sample 1. The mutant fails at sample 3, so K = 2 does not yet give a real counterexample. The native checker's [own test](https://github.com/kurochan001/kirimasim-formal-native/blob/2d85e596ca637f499e7e535cded0478d2c674e9c/tests/k_induction.py) compares these six results with expectations derived by [induction.py](../induction.py). The mode writes no certificate, so it does not count as required evidence below.

## Required evidence and scope

The output `report.json` uses experimental schema `kirimasim-formal-tests/induction/1`. Per design, `bounded` records both CLIs, `shell_result` holds the upstream result and `checked_evidence` identifies externally verified evidence. We keep hashes of programs, designs, Tcl, models, evidence and check results, plus checker source revisions where available.

- For the control, require a certificate in `control/cert/` and a trace reaching the assertion premise. Default `informal-kind` checks a k = 2 induction certificate. `informal-ic3` checks an invariant certificate. IC3 has no induction step count. For premise checks, `unsafe` means the premise is reachable.
- For the mutant, check the violation trace in `escape/cert/`. Each `checked.json` must mark every expected model and evidence type `valid`. Skipped checks, timeouts and missing evidence fail the experiment.
- External checks apply to the bit-level model produced upstream. We trust the RTL translation. Both CLIs report BOUNDED_SAFE or FAILED at depth 6. The [draft 0.3](spec-0.3.md) verdict PROVEN remains outside the shared contract.

On December 16, 2026, each command on macOS arm64 with pinned tools matched four bounded checks, three replay pairs and three external checks. Both commands run the same four bounded jobs. Pairing the control's induction certificate with the mutant's bit-level model exposed a counterexample to the transition obligation. The script rejected this negative test with exit code 1.
