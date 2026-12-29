# Independent proofs and kirimasim-regress

[日本語](formal-plan.ja.md) · [README](../README.md) · [Results](results.md) · [Draft 0.3](spec-0.3.md)

The [plan](../formal-plan.toml) distinguishes safety after reset for all time, bounded safety and replayed violations. Run it separately from `./check.sh --all`. Its initial 42 runs overlap the extended suite.

## Run the plan

Set `INFORMAL`, `NATIVE` and `KIRIMASIM` to absolute paths as in [the setup instructions](../README.md#use-prebuilt-tools). Install [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress/tree/33024fa04ebf0701766971a996782804075c6a15) at the [pinned revision](../versions.json) in a Python 3.11 or newer virtual environment. Run from the repository root with a fresh output path.

```bash
kirimasim-regress plan validate formal-plan.toml
kirimasim-regress run formal-plan.toml --out runs/plan-01
python3 guard_proof.py --audit runs/plan-01/runs/guard_induction/unseeded/attempt-1/out
python3 invariant_proof.py --audit runs/plan-01/runs/finite_invariants/unseeded/attempt-1/out
```

The [December 30 results](results.md#independent-proof-and-plan) include negative tests of the depth rules and evidence audit.

Read `summary.md` for the three item verdicts and `formal.observations` in `results.jsonl` for the individual checks. Each attempt writes `out/formal.json` using [kirimasim-regress.formal/1](https://github.com/kurochan001/kirimasim-regress/blob/33024fa04ebf0701766971a996782804075c6a15/docs/notes/m8-formal-proposal.md). Checks without rules remain observations.

| Test | Runs | Rules |
|---|---|---|
| `guard_induction` | Control and mutant at K = 1, 2 and 3 with one replay pair | Two rules require a proof for the control and a violation for the mutant |
| `finite_invariants` | Check 36 configurations of 13 small designs, with 22 replay pairs | Ten rules for IRQ, FIFO occupancy, the counter and both machine encodings |
| `bounded_initial` | Initial 42 IRQ and buffer runs with six replay pairs | Two bounded results through depth 3, four violations and one cover hit |

## Check native invariants

With `NATIVE` and `KIRIMASIM` set, run the experiment in a fresh directory. The second command needs only Python and the saved files.

```bash
python3 invariant_proof.py --out runs/invariants-01
python3 invariant_proof.py --audit runs/invariants-01
```

[The checker](../invariant_proof.py) gives every assertion in a design to native `--find-invariant`. The native base search examines eight samples. [The independent model](../finite.py) enumerates the entire two-state graph. Its state consists of `at_start` followed by the output registers. The initial state includes every possible register value with `at_start=1`. Reset is mandatory on the first edge. After that, the allowed inputs and transition rules are independent of time.

- A breadth-first search finds the earliest violation of each assertion. Every reachable state must have a legal successor. Both failures in `count_both` must replay, at samples 3 and 5. A successful base check on a different label in a failed joint proof does not establish an invariant for that label.
- For a successful joint proof, the checker reads the actual clauses in `invariant.json`. It checks all initial states, every legal transition from each state satisfying the candidate, and all assertions on those transitions. This includes unreachable states admitted by the candidate. An empty list of clauses admits every state.
- For table `0x4444`, either encoding copies `sel` into the low bit and clears the high bit. Flipping bit 12 changes only an unreachable row. The invariant must exclude that row. Flipping bit 4 gives an initialized failure at sample 3.

The [reviewed set](../finite.py) covers guard, IRQ, a buffer, a write register, an edge detector, sign extension, ascending indices, an adder, partial writes, a counter, FIFO occupancy and two machine encodings. The models come from [oracle.py](../oracle.py). The checker pins the RTL or generator digest and rejects unfamiliar clauses. It supports scalar state predicates and equality, plus equality and upper bounds against width-matched unsigned decimal literals. It cannot infer the semantics of arbitrary RTL.

The experimental `kirimasim-formal-tests/invariants/1` report records states, assumptions, proven labels, first failures, tool versions and evidence digests. The audit uses the same checker sources. SMT files are retained and hashed. The independent check uses enumeration. Only checked proofs and replayed violations enter `formal.json`. The bounded CLI stays at 0.2.

### Optional cross-check with Yices

After auditing both experiments, run the following on the complete plan directory with `yices-smt2` on your path. This rechecks the saved queries for the current corpus. It does not validate the conversion from RTL to SMT.

```bash
python3 - runs/plan-01 <<'PYTHON'
from pathlib import Path
import subprocess, sys
files = sorted((Path(sys.argv[1]) / "runs").rglob("*.smt2"))
if len(files) != 99:
    raise SystemExit(f"expected 99 queries, found {len(files)}")
for path in files:
    result = subprocess.run(["yices-smt2", path], capture_output=True, text=True, timeout=10, check=True)
    if result.stdout.strip() != "unsat":
        raise SystemExit(f"{path} returned {result.stdout.strip()}")
print(f"{len(files)} unsat")
PYTHON
```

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
