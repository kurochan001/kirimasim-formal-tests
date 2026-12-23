# A violation first visible at depth 256

[日本語](bounds.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

[Shared specification 0.2](spec.md) allows depths 2 through 256. Samples start at 0, so depth 256 ends at sample 255. A one-sample error can hide the final failure or admit an observation outside the requested interval.

```bash
python3 run.py --bounds --plan
./check.sh --bounds runs/bounds-01
```

## Derive the expectations

[timer.sv](../rtl/timer.sv) has eight one-bit registers. Each bit toggles when all lower bits are 1. Initial reset sets the value at sample 1 to 0. Without another reset, sample N holds N−1 within the tested interval. Later resets cannot speed up arrival. The [reference model](../oracle.py) uses integer addition and enumerates states including repeated resets.

On the edge from 253 to 254, the mutant assigns the low bit again, skipping to 255. After observing 253 out of reset, `ap_last` requires 254 at the **next sample**. `cp_before` and `cp_last` target 253 and 254 respectively.

| Depth | Last sample | Control | Mutant |
|---:|---:|---|---|
| 254 | 253 | Neither cover hit | Same |
| 255 | 254 | `cp_before` hit | Same. The next sample is beyond the bound. |
| 256 | 255 | `cp_last` also hit. BOUNDED_SAFE | `ap_last` fails. FAILED |

[![Samples 253, 254 and 255 hold 252, 253 and 254 in the correct circuit. Only the last value differs in the faulty one. Only depth 256 observes sample 255.](diagrams/depth-256.svg)](diagrams/depth-256.svg)

Both designs give INCONCLUSIVE at depths 254 and 255. At 256 the mutant misses `cp_last`. We read maximal witnesses from both checkers and validate all 256 samples of inputs and transitions. In four-state replay only the mutant fails at 2,555 ns. The pinned runs matched all 12 invocations, 12 witnesses and two replay pairs.

## Try other depths

Use `--depths` with any suite in `run.py`. Give one integer or an inclusive interval. Omitting the suite selects the seven initial cases. CI uses each suite's default depths.

```bash
python3 run.py --extended --depths 3 --plan
python3 run.py --reset --depths 2..4 --plan
# Set the three paths in the README. Full sweep of 2 cases x 255 depths x 2 backends.
python3 run.py --bounds --depths 2..256 --informal "$INFORMAL" --native "$NATIVE" \
  --sim "$KIRIMASIM" --out runs/bounds-full
```

Run count and storage requirements grow with the number of cases and depths. Split long intervals across fresh directories. No guarantee extends beyond the shared depth limit or through a full counter wrap.

## Reuse expectations across depths

Each checker receives a separate job for each depth. The reference model searches once per case up to the largest depth. At each requested depth it saves the verdict and earliest observations so far. At depth 255 it omits the pending result for `ap_last` triggered at sample 254. Finding a failure at depth 256 leaves the depth 255 verdict intact. A [later assumption conflict](prefix.md) also preserves earlier results.

Recheck saved runs with replay using the same suite, directory and depths. The first command reads witnesses and replay waves. The second reads only the summary and JUnit. Neither requires the checkers.

```bash
python3 audit_results.py bounds runs/bounds-full --depths 2..256
python3 audit_results.py bounds runs/bounds-full --depths 2..256 --summary-only
```
