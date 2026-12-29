# Independent induction checks and kirimasim-regress

[日本語](formal-plan.ja.md) · [README](../README.md) · [Results](results.md) · [Draft 0.3](spec-0.3.md)

The [plan](../formal-plan.toml) distinguishes safety after reset for all time, bounded safety and replayed violations. Run it separately from `./check.sh --all`. Its initial 42 runs overlap the extended suite.

## Run the plan

Set `INFORMAL`, `NATIVE` and `KIRIMASIM` to absolute paths as in [the setup instructions](../README.md#use-prebuilt-tools). Install [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/tree/33024fa04ebf0701766971a996782804075c6a15) at the [pinned revision](../versions.json) in a Python 3.11 or newer virtual environment. Run from the repository root with a fresh output path.

```bash
kirimasim-regress plan validate formal-plan.toml
kirimasim-regress run formal-plan.toml --out runs/plan-01
python3 guard_proof.py --audit runs/plan-01/runs/guard_induction/unseeded/attempt-1/out
```

The [December 30 results](results.md#independent-proof-and-plan) include negative tests of the depth rules and evidence audit.

Read `summary.md` for the two item verdicts and `formal.observations` in `results.jsonl` for the individual checks. Each attempt writes `out/formal.json` using [kirimasim-regress.formal/1](https://github.com/kurochan001/kirimasim-regress/blob/33024fa04ebf0701766971a996782804075c6a15/docs/notes/m8-formal-proposal.md). Checks without rules remain observations.

| Test | Runs | Rules |
|---|---|---|
| `guard_induction` | Control and mutant at K = 1, 2 and 3 with one replay pair | Two rules require a proof for the control and a violation for the mutant |
| `bounded_initial` | Initial 42 IRQ and buffer runs with six replay pairs | Two bounded results through depth 3, four violations and one cover hit |

## Inspect the guard proof alone

Set `NATIVE` and `KIRIMASIM`. The offline audit needs only Python.

```bash
python3 guard_proof.py --out runs/guard-01
python3 guard_proof.py --audit runs/guard-01
```

In [guard.sv](../rtl/guard.sv), `ap_safe` requires that `hi` and `lo` never both equal 1 from sample 1 onward. Only the initial reset is mandatory. The [independent checker](../guard_proof.py) checks the initialized base and the arbitrary-state induction step separately for each K.

| K | Control | Mutant (`ESCAPE`) |
|---:|---|---|
| 1 | `STEP_SAT` | `STEP_SAT` |
| 2 | `ALL_UNSAT` | `STEP_SAT` |
| 3 | `ALL_UNSAT` | `BASE_FAILED` at sample 3 |

The one-step failure on the control starts at `10` and ends at `11`. Only `00` and `01` are reachable after reset. The checker compares all four states of the [transition table](../induction.py) with the reference model and checks three obligations over all inputs.

1. Reset establishes `hi == 0` from every initial register assignment.
2. All transitions from states with `hi == 0` preserve it. Every such state has legal continuations.
3. The invariant `hi == 0` implies `ap_safe`.

For the mutant the initialized inputs must take the design through `00 → 01 → 11`. The runner replays them on both versions, verifies the diagnostic's time and label and checks both waveforms.

The experimental `kirimasim-formal-tests/guard/1` report in `report.json` records the design, assumptions, target, outcomes by K and SHA-256 hashes of checker sources and evidence. Only this circuit's exhaustive check supports `PROVEN`. The correspondence between the RTL and the hand-written model relies on review. A changed RTL hash stops the check. The runner archives `continuation.smt2` and checks legal continuations directly in Python. Recheck trusted archives with the same checker sources. The shared 0.2 bounded verdicts stay unchanged.

## Export another bounded suite

```bash
python3 regress_bounded.py --suite operators --out runs/expr-01
```

The [bounded runner](../regress_bounded.py) runs a JUnit suite and writes `formal.json` only after the [offline evidence audit](../audit_results.py) passes. Names such as `irq_bug-d3/native/ap_set` identify the case, depth, backend and property.

- Rules accepting `bounded` or `unreached` require `min_depth`. Inconclusive properties and [known fork differences](properties.md#how-the-forks-differences-are-handled) in the first sample become `unknown`.
- Each `violated` or `reached` check carries a relative evidence path. The fork provides VCD. Native violations use the replay VCD, and native cover hits link to the inline traces in `report.json`.
- JUnit and the suite summary record rejections. A rejected input supplies no property verdict.
