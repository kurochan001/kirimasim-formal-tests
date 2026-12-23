# Your first counterexample

[日本語](getting-started.ja.md) · [README](../README.md) · [Documentation guide](README.md) · [Glossary](glossary.md) · [FAQ](faq.md)

**A new interrupt arrives just as software clears the previous one. Will the device remember the new interrupt?** In this design it must. Three clock edges are enough to tell whether the circuit gives priority to the right input.

## 1. Work through three clock edges

The [interrupt circuit](../rtl/irq.sv) uses one bit, `pending`, to remember that an interrupt needs attention. At each rising clock edge it applies the first applicable rule.

1. If `rst_n=0`, reset the circuit and clear the bit.
2. Otherwise, if `event_i=1`, record the new interrupt.
3. If there is no new event and `w1c=1`, clear the bit. With neither request, keep its value.

A **sample** is the set of values we read at a rising edge. We start counting at zero. The update driven by the inputs on one row becomes visible on the next row. At sample 1 both requests arrive together.

| Sample | `rst_n` | `event_i` | `w1c` | Correct `pending` | `pending` if clear wins |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | Either | Either |
| 1 | 1 | 1 | 1 | 0 | 0 |
| 2 | 1 | 0 | 0 | **1** | **0** |

Here are the same three samples as waveforms.

[![At sample 1 event_i and w1c are both 1. At sample 2 pending is 1 in the correct circuit and 0 when clear wins.](diagrams/irq-race.svg)](diagrams/irq-race.svg)

This sequence demonstrates that the faulty circuit can lose an interrupt. We call it a **counterexample**. In simulation you can drive the circuit with inputs you choose. Here a formal checker searches the allowed initial values and inputs for any sequence that breaks a rule within a given range.

## 2. Check your prediction with Python

Open a terminal on Linux or macOS. If you already have a checkout, go to the `kirimasim-formal-tests` directory. Otherwise, use Git to get a copy and enter the directory.

```bash
git clone https://github.com/kurochan001/kirimasim-formal-tests.git
cd kirimasim-formal-tests
```

The next two commands need only Python 3.10 or later and its standard library.

```bash
python3 --version
python3 run.py --depths 2..3 --plan
```

The first line should read `Expected results only (no checker executed)`. The `--plan` option calculates expectations using the [Python reference model](../oracle.py). We will run the actual checkers in the optional last step. Compare these four lines of output.

```text
irq_ok            2    BOUNDED_SAFE    cp_both=1
irq_ok            3    BOUNDED_SAFE    cp_both=1
irq_bug           2    BOUNDED_SAFE    cp_both=1
irq_bug           3    FAILED          ap_set=2 cp_both=1
```

**Depth** counts samples. At depth 2 we see rows 0 and 1. Both designs give `BOUNDED_SAFE`. At depth 3 we see row 2 and only the faulty design gives `FAILED`. In `ap_set=2`, the 2 is the first sample where the violation is visible.

## 3. Read the rules in the circuit

```systemverilog
ap_set:   assert property (@(posedge clk) rst_n && event_i |=> pending);
cp_both:  cover property (@(posedge clk) rst_n && event_i && w1c);
```

| Notation | What it means here |
|---|---|
| `@(posedge clk)` | Read the signals at the rising clock edge. |
| `assert` and `\|=>` | Whenever the left side holds, require the right side at the **next** sample. The new interrupt must be pending. |
| `cover` | Find an example that meets a condition. `cp_both=1` means both requests can occur together at sample 1. |
| `assume` | Restrict the scenarios to check. This circuit requires reset at the first sample. |

The model computes the first samples for `cp_both=1` and `ap_set=2` independently. Our table happens to illustrate both. Other properties may need different input sequences.

## 4. Try a different assumption

Look at `irq_masked` in the same output. If we forbid simultaneous requests, have we fixed the bug?

<details>
<summary>Show the answer and another case to compare</summary>

The faulty circuit still gives priority to clear. The assumption rules out the counterexample and prevents `cp_both` from being reached, so the overall result is `INCONCLUSIVE`. In `irq_conflict` one assumption requires reset initially and another forbids it. We cannot even construct the first row. The result is `INCONSISTENT`.

</details>

Now try `python3 run.py --extended --depths 3..4 --plan`. Predict when the violation in `edge_repeat` first appears, then [check your answer against the timing diagram](regression.md).

## 5. Run both checkers (optional)

For this step, [set the three executable paths](../README.md#use-prebuilt-tools) in Bash. You can also run the Python unit tests at any time with `./check.sh --self-test`.

```bash
out="runs/first-irq-$(date -u +%Y%m%dT%H%M%SZ)-$$"
./check.sh "$out" &&
  python3 audit_results.py initial "$out" &&
  python3 -m json.tool "$out/irq_bug-d3/native/report.json"
```

The initial suite has 7 cases × 3 depths × 2 checkers. The message `42/42 expectations met` means the checkers also caught the intended bugs. In the JSON printed at the end, find the property with `id` equal to `ap_set`. Check that `sample` is 2 and `pending` is 0 in the third entry of `trace`. Other inputs can differ from the table.

The [FAQ](faq.md) explains how to locate the executables and read the replay logs.
