# Claude Code handoff for vectors, unbounded proofs and equivalence

[日本語](claude-code-handoff-2026-12-14.ja.md) · [README](../../README.md) · [Documentation guide](../README.md) · [Getting started](../getting-started.md)

December 14, 2026 · At `bd45d8b` · Original note by Claude (Fable 5.2) at the maintainer's request · [Developer handoff](../../HANDOFF.md) · [Shared specification](../spec.md)

**Historical scope.** This note summarizes the work relevant to this repository from a review of practical SoC verification needs across the kirimasim series. The author worked in a cloud environment without running either checker or the simulator. The specification and expectations were unchanged. Where this record conflicts with the [developer handoff](../../HANDOFF.md), follow the latter.

## Four review topics

| Item | Goal | Work here |
|---|---|---|
| A1 | Extend verified series coverage to vector designs and unbounded proofs | Start here as owner of the shared specification. See below. |
| A2 | Include equivalence checks in verification plans and report them alongside simulation | Depends on the fork investigation. See below. |
| A3 | Multi-clock assertions in kirimasim | None |
| A4 | Include simulator coverage in reports and count expression and FSM coverage | None |

Each affected repository has notes for this date. Look under `docs/notes/claude-code-handoff-2026-12-14` in kirimasim, kirimasim-regress, kirimasim-unr and kirimasim-formal-native. The fork uses `kirima/handoff-2026-12-14.ja.md`.

## Working agreements at the time

- After investigation and a written proposal, ask the maintainer before changing the shared specification, expectations or [baseline.json](../baseline.json).
- Derive expectations by enumerating the specification and replaying with kirimasim. Keep them independent of checker output.
- Wait for the maintainer on new tools or dependencies. Check versions and licenses at the official source. Flag unconfirmed items and describe how to verify them.
- Clone other repositories outside this one and pass paths to commands. Keep their files separate.
- Use the commit trailer `Assisted-by: <tool>:<model>` and omit `Co-Authored-By`. The maintainer standardized this across the series on December 14, 2026. Leave pushed history intact.
- Report actions, outputs, skipped work and unverified items.

## A1. Vectors and unbounded proofs

### Status at the time of the review

- Shared specification 0.2 guarantees bounded model checking with a single clock and one-bit ports and registers. Vectors, unbounded proofs, complex SVA and multiple clocks are outside that scope.
- The fork's added CLI launches upstream `informal` as a subprocess and selects only `informal-bmc`. It does not itself restrict input width. The series had yet to verify vector behavior.
- The upstream README for InFormal v0.2.1 lists vector RTL, k-induction, IC3/PDR, word-level engines and certificate output. Upstream describes itself as pre-release. This review verified none of those features.
- The native checker supports single bits only. Its plan lists P1.2, P1.3, P4a and P2 in that order. Decide D2 (budget arguments and report fields) and D4 (vector `trace` representation) jointly with this repository first.
- At this revision, `reference` in [run.py](../../run.py) handles one-bit state, `witness` accepts only 0 and 1, and `vcd_rows` reads only scalar waves.
- The U2b path in kirimasim-unr checks upstream shell certificates with pinned checkers, setting a precedent for accepting unbounded verdicts.

### Step 1. Investigate without changing code

1. Reproduce the 42 runs using the handoff. If the environment cannot reproduce them, report what is missing and stop.
2. Write three small vector designs outside this repository. Use a two-bit adder, a synchronous counter with reset, hold and wraparound, and occupancy for one- and three-entry synchronous FIFOs.
3. Pass each to the existing fork CLI. Record exit code, `report.json` verdict, VCD bit order and vector representation in upstream `raw.json` and the Tcl inventory.
4. Give the same designs to the native checker and confirm rejection with exit code 2. Report accidental acceptance as the highest priority.
5. Derive expectations independently by enumerating each design's specification.

### Step 2. Propose shared specification 0.3

- Propose D2 and D4, starting with the native plan's recommendation of numbers at width 1, binary strings at greater widths and a signal table declaring widths.
- Explain how to report features supported by just one engine. See the first maintainer question below.
- Start acceptance with a two-bit adder and counter, then synchronous FIFO control at capacities 1 and 3 (P2), then comparable bounded examples from lsi-verification-handbook. For immediate assertions, write new concurrent property versions here as proposed in native plan D5.
- Test vector `witness` and `vcd_rows` handling of declared width, range direction, leading zeros, unknowns and missing signals.
- Accept unbounded `PROVEN` only after a separate check (certificate checker or independent native induction) and a `report.json` record of the verdict, evidence file and checking revision.
- Map the proposal to kirimasim-unr requirements F1, F2, F4, F7, N1 and N2.

The original assignment called for pausing after the proposal to consult the maintainer.

### Questions for the maintainer

1. How should fork-only vector results be treated until the native checker catches up?
   - (a) Check against enumeration and kirimasim replay, recording the absence of independent checker confirmation in `report.json` and the documentation (recommended).
   - (b) Leave them outside the guarantee until native support arrives.
   - (c) Add SBY as an external third comparison, bringing P7 forward and requiring availability and license checks.
2. Which handbook examples should come third in the acceptance sequence? The recommended order is `local-fifo-formal`, `local-bus-formal` and `local-axi4-formal`.

## A2. Contract for equivalence results

Specification 0.2 has no equivalence result contract. The native plan excludes equivalence checking. Upstream documents sequential and combinational equivalence commands, but the series had yet to run them. The fork's note requests an investigation and a recommendation on adding a CLI entry point.

Only if the fork recommends adding it should this repository propose a chapter on equivalence.

- Distinguish proven equivalence, inequivalence with a counterexample, no difference through depth N and unresolved checks. Keep bounded agreement separate from equivalence.
- For small designs, determine expected equivalence independently by enumeration. Create inequivalent cases by mutating one location.
- Replay identical inputs on both designs with kirimasim and compare the first sample where outputs differ.
- Use external SBY as the independent comparison, routed through kirimasim-regress `formal.json`, since the native checker excludes this task.

Ask the maintainer whether this chapter belongs in 0.3 or a later revision. The recommendation was to defer until the A1 vector work was available.

## Outside the note

The handoff and specification list scheduled GitHub Actions and revision registration in kirima-meta as later tasks. This review ranked both below A1 and A2.
