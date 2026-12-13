# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Two independent engines vs a small, exhaustive Boolean reference."""
import argparse
import itertools
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = {
    "irq_ok": ("irq", ()),
    "irq_bug": ("irq", ("CLEAR_FIRST",)),
    "irq_masked": ("irq", ("CLEAR_FIRST", "EXCLUDE_BOTH")),
    "irq_locked": ("irq", ("CLEAR_FIRST", "HOLD_RESET")),
    "irq_conflict": ("irq", ("CONTRADICT",)),
    "buffer_ok": ("buffer1", ()),
    "buffer_drop": ("buffer1", ("DROP_STALL",)),
}
FIELDS = {"irq": ("rst_n", "event_i", "w1c", "pending"),
          "buffer1": ("rst_n", "push", "pop", "valid")}
ASSERTS = {"irq": ("ap_reset", "ap_set", "ap_clear", "ap_hold"),
           "buffer1": ("ap_reset", "ap_enqueue", "ap_stall", "ap_pop")}
COVER = {"irq": "cp_both", "buffer1": "cp_stall"}
RC = {"BOUNDED_SAFE": 0, "FAILED": 1, "INCONSISTENT": 2, "INCONCLUSIVE": 4}


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def legal(flags, t, r, a, b):
    return not ((t == 0 and r) or ("CONTRADICT" in flags and not r)
                or ("HOLD_RESET" in flags and r) or ("EXCLUDE_BOTH" in flags and r and a and b))


def step(flags, r, a, b, state):
    if not r:
        return 0
    if "DROP_STALL" in flags:
        return a
    if "CLEAR_FIRST" in flags and b:
        return 0
    return 1 if a else (0 if b else state)


def violations(top, row, new):
    r, a, b, old = row
    if not r:
        return {"ap_reset"} if new else set()
    if top == "irq":
        if a:
            return set() if new else {"ap_set"}
        if b:
            return {"ap_clear"} if new else set()
        return {"ap_hold"} if new != old else set()
    return {k for k, bad in (("ap_enqueue", a and not new),
                             ("ap_stall", old and not b and not new),
                             ("ap_pop", not a and b and new)) if bad}


def hit(top, r, a, b, state):
    return r and (a and b if top == "irq" else state and not a and not b)


def reference(top, flags, depth):
    # Exhaustive on the reachable state set. Each obligation looks at at most one edge.
    states = {0, 1}
    first = {}
    for t in range(depth):
        following = set()
        for q, r, a, b in itertools.product(states, (0, 1), (0, 1), (0, 1)):
            if not legal(flags, t, r, a, b):
                continue
            if hit(top, r, a, b, q):
                first.setdefault(COVER[top], t)
            new = step(flags, r, a, b, q)
            following.add(new)
            if t+1 < depth:
                for goal in violations(top, (r, a, b, q), new):
                    first.setdefault(goal, t+1)
        if not following:
            return "INCONSISTENT", first
        states = following
    if any(p in first for p in ASSERTS[top]):
        return "FAILED", first
    return ("BOUNDED_SAFE" if COVER[top] in first else "INCONCLUSIVE"), first


def vcd_rows(path, top, length):
    # Restricted to the scalar VCD dialect produced by the pinned InFormal version.
    symbols, values, rows = {}, {}, {}
    active = []
    now = None
    for line in path.read_text().splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "$scope":
            active.append(fields[2])
        elif fields[0] == "$upscope":
            active.pop()
        elif fields[0] == "$var" and active == [top] and fields[4] in FIELDS[top]:
            check(fields[4] not in symbols.values(), "duplicate VCD field")
            symbols[fields[3]] = fields[4]
        elif line.startswith("#"):
            if now is not None:
                rows[now] = values.copy()
            now = int(line[1:])
        elif line[1:] in symbols:
            check(line[0] in "01", "nonconcrete witness")
            values[symbols[line[1:]]] = int(line[0])
    if now is not None:
        rows[now] = values
    check(set(symbols.values()) == set(FIELDS[top]), "incomplete VCD")
    return [rows[10*t] for t in range(length)]


def witness(folder, backend, p, top, flags):
    n = p["sample"] + 1
    if backend == "native":
        rows = p["trace"]
    else:
        check(p["vcd"] == f"work/{top}.{p['id']}.vcd", "incorrect witness link")
        rows = vcd_rows(folder / p["vcd"], top, n)
    check(len(rows) == n, "trace length")
    frames = [tuple(row[f] for f in FIELDS[top]) for row in rows]
    for t, (r, a, b, state) in enumerate(frames):
        check(all(v in (0, 1) for v in frames[t]), "non-Boolean frame")
        check(legal(flags, t, r, a, b), "illegal inputs")
        if t:
            check(step(flags, *frames[t-1]) == state, "wrong transition")
    if p["kind"] == "assert":
        check(n > 1 and p["id"] in violations(top, frames[-2], frames[-1][-1]), "false failure")
    else:
        check(hit(top, *frames[-1]), "false cover")
    return frames


def inspect(folder, backend, top, flags, depth, status, first):
    result = json.loads((folder / "report.json").read_text())
    check((result["schema"], result["backend"], result["top"], result["depth"], result["status"])
          == ("kirimasim-formal/1", backend, top, depth, status), "report header or verdict")
    assumption_ids = ["as_initial_reset"] + [
        name for flag, name in [("CONTRADICT", "as_no_reset"), ("HOLD_RESET", "as_lock"),
                                ("EXCLUDE_BOTH", "as_mutex")] if flag in flags]
    check(sorted(result["assumptions"]) == sorted(assumption_ids), "assumption inventory")
    props = result["properties"]
    check(sorted(p["id"] for p in props) == sorted((*ASSERTS[top], COVER[top])), "property inventory")
    traces = {}
    for p in props:
        key = p["id"]
        cover = key == COVER[top]
        check(p["kind"] == ("cover" if cover else "assert"), "property kind")
        if key in first:
            expected = "COVERED" if cover else "FAILED"
            check((p["status"], p["sample"]) == (expected, first[key]), "bad sample for " + key)
            traces[key] = witness(folder, backend, p, top, flags)
        else:
            expected = "INCONCLUSIVE" if status == "INCONSISTENT" else (
                ("NOT_REACHED" if backend == "native" else "INCONCLUSIVE") if cover else "BOUNDED_SAFE")
            check(p["status"] == expected and "sample" not in p, "unexpected result for " + key)
    return traces


def replay(sim, parent, source, top, frames, sample):
    # Exercise the original SVA on the four-state simulator, with a clean control.
    fields = FIELDS[top]
    for name, content, code in (("mutant", source, 1), ("control", (ROOT/"rtl"/(top+".sv")).read_text(), 0)):
        where = parent / name
        where.mkdir()
        (where/"dut.sv").write_text(content)
        tb = [chr(96)+"timescale 1ns/1ps", "module tb;", "logic clk, " + ", ".join(fields[:3])+";",
              "wire "+fields[-1]+";", top+" dut(.*);", "initial begin", "clk = 0;"]
        for row in frames:
            tb.extend(f"{sig} = {val};" for sig, val in zip(fields[:3], row[:3]))
            tb.append("#5; clk = 1; #5; clk = 0;")
        tb.extend(["$finish;", "end", "endmodule"])
        (where/"tb.sv").write_text("\n".join(tb)+"\n")
        res = subprocess.run([sim, "--top=tb", "--state=4", "--fail-on-error", "--wave=trace.vcd",
                              "dut.sv", "tb.sv"], cwd=where, capture_output=True, timeout=30, text=True)
        (where/"sim.log").write_text(res.stdout+res.stderr)
        check(res.returncode == code, "simulator status in "+str(where))
        if code:
            check("Assertion failed" in res.stderr and f"@ {sample*10000+5000}ps" in res.stderr,
                  "wrong assertion time")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("informal", "native", "out"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--sim", type=Path, help="kirimasim executable for extra counterexample replay")
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=False)
    suite = ET.Element("testsuite", name="kirimasim-formal-cross")
    results = []
    bad = 0
    for case, (top, flags) in CASES.items():
        source = "".join(chr(96)+"define "+flag+" 1\n" for flag in flags)
        source += (ROOT / "rtl" / (top+".sv")).read_text()
        for depth in (2, 3, 5):
            parent = options.out / f"{case}-d{depth}"
            parent.mkdir()
            sv = parent / "design.sv"
            sv.write_text(source)
            status, first = reference(top, flags, depth)
            for backend in ("informal", "native"):
                test = ET.SubElement(suite, "testcase", classname=case, name=f"{backend}.d{depth}")
                folder = parent / backend
                row = dict(case=case, backend=backend, depth=depth, expected=status, hits=first,
                           replay=0, passed=False)
                try:
                    proc = subprocess.run([getattr(options, backend).resolve(), top, str(depth), sv, folder],
                                          capture_output=True, text=True, timeout=45)
                    (parent/(backend+".log")).write_text(proc.stdout+proc.stderr)
                    check(proc.returncode == RC[status], f"exit {proc.returncode}, expected {RC[status]}")
                    traces = inspect(folder, backend, top, flags, depth, status, first)
                    row["witnesses"] = len(traces)
                    if options.sim and status == "FAILED":
                        for key in ASSERTS[top]:
                            if key in traces:
                                replay(options.sim.resolve(), folder, source, top, traces[key], first[key])
                                row["replay"] += 1
                    row["passed"] = True
                except Exception as ex:
                    row["error"] = str(ex)
                    ET.SubElement(test, "failure", message=str(ex))
                    print(parent.name, backend, ex, file=sys.stderr)
                    bad += 1
                results.append(row)
    suite.set("tests", str(len(results)))
    suite.set("failures", str(bad))
    ET.ElementTree(suite).write(options.out/"junit.xml", encoding="utf-8", xml_declaration=True)
    summary = dict(tests=len(results), failures=bad, witnesses=sum(r.get("witnesses", 0) for r in results),
                   replay_pairs=sum(r["replay"] for r in results), results=results)
    (options.out/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(f"{len(results)-bad}/{len(results)} expectations met, {summary['witnesses']} witnesses checked, "
          f"{summary['replay_pairs']} mutant/control simulation pairs")
    return int(bool(bad) or len(results) != 42)


if __name__ == "__main__":
    sys.exit(main())
