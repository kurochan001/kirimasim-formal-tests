# Shared specification 0.3 proposal for vector witnesses and search scope

[日本語](spec-0.3.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Getting started](getting-started.md) · [Glossary](glossary.md) · [FAQ](faq.md)

December 16, 2026. These extensions follow [0.2](spec.md). The pinned CLIs and [initial 42 runs](baseline.json) remain usable. Progress differs between proposals and checkers.

## Implementation status

This table reflects the [pinned revisions](../versions.json) on December 30, 2026.

| Proposal | Fork CLI | Native checker | Checked by this suite |
|---|---|---|---|
| [Signal table and vector values](#2-signal-table-and-value-encoding-d4) | Values in VCD. No `signals` table | Supported | [Vector cases](vectors.md) on both checkers |
| [Time budgets](#3-time-budgets-and-reasons-for-missing-goals-d2-f1-f2-n1) | No option. Fixed at 3 s per query and 25 s in total | Set with `--query-timeout-ms` and `--total-timeout-s` | [Budget suite](budget.md) on the native checker |
| `reason` for unresolved results | No | Written with `--details` or a budget option | Same as above |
| [Unbounded `PROVEN` verdict](#4-accepting-unbounded-verdicts-f4-f7-n2) | No | No. Experimental induction modes write separate JSON | [Independent enumeration for 13 designs](formal-plan.md) in a separate schema and optional [upstream certificates](induction.md) |

## 1. Verification sequence

1. Start on the fork with a synchronous two-bit adder, a counter and occupancy for one- and three-entry FIFOs. Exercise reset, hold, overflow, writes when full, simultaneous requests and repeated reset. The counter wraps from 3 to 0. A full FIFO rejects a lone write. An empty FIFO with both requests accepts only the write.
2. Compute expected results in advance by enumeration. Check the fork's verdicts, first samples and actual VCDs. Use kirimasim to replay each counterexample on the mutant and control. Native rejection for a width error with exit code 2 is a separate negative test. A conflict, syntax error or arbitrary exit code 2 cannot satisfy it.
3. Mark native vector verification as unconfirmed until the checker accepts the same RTL. Show the scope in the summary and leave the original reports intact. When the checker starts accepting the design the rejection test must fail. Then require witnesses from both.
4. Add signedness, partial updates, unusual index ranges, parameters and hierarchy in sequence. Candidate exercises are `local-fifo-formal`, `local-bus-formal` and `local-axi4-formal`, in that order. Document the original observation points and initial conditions before writing independent concurrent properties. Equivalence results belong in a later revision.

## 2. Signal table and value encoding (D4)

Retain scalar output under `kirimasim-formal/1`. A native vector trace adds a top-level `signals` object to `report.json`, keyed by signal name in the top module. Here is a counter excerpt.

```json
{
  "signals": {
    "rst_n": {"width": 1, "signed": false, "left": 0, "right": 0},
    "en":    {"width": 1, "signed": false, "left": 0, "right": 0},
    "count": {"width": 2, "signed": false, "left": 1, "right": 0}
  },
  "properties": [
    {"id": "cp_hold", "kind": "cover", "status": "COVERED", "sample": 3,
     "trace": [
       {"rst_n": 0, "en": 0, "count": "11"},
       {"rst_n": 1, "en": 1, "count": "00"},
       {"rst_n": 1, "en": 1, "count": "01"},
       {"rst_n": 1, "en": 0, "count": "10"}
     ]}
  ]
}
```

- Include all inputs and state at each sample. Omit `clk` because sampling fixes its value. If present, declare the auxiliary register `at_start` in the table and set it to 1 only at the first sample.
- `width` is a positive integer equal to `abs(left - right) + 1`. `signed` is a JSON Boolean. Indices are integers, with the left index denoting the most significant bit. Scalars have both indices set to 0.
- Width 1 uses the integer 0 or 1. Wider signals use exactly `width` binary digits as a string, including leading zeros. Keep raw bits for signed values too. For example, `"10"` at width 2 means −2 signed or 2 unsigned. Omit signs and radix prefixes.
- For the pinned fork, check declarations and values directly under the top in the VCD. Start with descending `[1:0]`. If an unusual range is normalized to `[width−1:0]`, independently verify the index mapping first. Reject X/Z, width mismatch, missing signals, symbol collisions and reversed ranges.
- The checkers may find different legal inputs. Verify the assumptions, transitions, final label and time independently for each. Do not assume that simulation restored arbitrary initial values before reset.

## 3. Time budgets and reasons for missing goals (D2, F1, F2, N1)

Keep the four positional arguments. Proposed options are `--query-timeout-ms` per query in milliseconds and `--total-timeout-s` for the whole run in seconds. Accept only positive integers. Reject zero, negative, duplicate, out-of-range or unenforceable settings with exit code 2. Record effective values including engine defaults in `budget.query_timeout_ms` and `budget.total_timeout_s`. Use null only for unlimited items. Measure elapsed time from checker startup. Each query is also capped by the time remaining. Forced termination by the outer runner is an execution failure.

Record the basis for each property in `reason`.

| Reason | Interpretation |
|---|---|
| `witness` | Verifiable evidence of a violation or cover hit |
| `bound_exhausted` | Completed the search through every requested sample. Assertions give BOUNDED_SAFE and missed covers give NOT_REACHED. |
| `query_timeout`, `total_timeout` | The corresponding budget expired. Unchecked portions are INCONCLUSIVE. |
| `unknown` | Includes an upstream search whose completion cannot be established. INCONCLUSIVE. |
| `inconsistent` | Conflicting assumptions prevented reaching the required range and no corresponding witness exists. |

Keep partial evidence. Without a violation or conflict, any outstanding mandatory cover leaves the overall result INCONCLUSIVE. Never infer a completion reason from a legacy `undetermined`.

## 4. Accepting unbounded verdicts (F4, F7, N2)

The proposal permits `PROVEN` only when both conditions below hold. The current bounded runner rejects this status.

- Verify the certificate with a separate checker or independently elaborate and check initiation, preservation by transitions and implication of the goal. Separate the base and inductive step in k-induction. An inductive step failure starting from an unreachable state is insufficient for a real counterexample.
- Record the design, assumptions, property ID, verdict, proof method, evidence file and hash, plus the independent checker's name, version and result in `report.json`. Use a symbol table to map bit-level states and indices back to RTL. A display based on guessed conversion order cannot justify a verdict.

Withhold an unbounded conclusion if evidence or check records are inadequate. Retain verified bounded results and their depths.
