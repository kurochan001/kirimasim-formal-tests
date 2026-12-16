# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Cross-check two bounded checkers against an exhaustive scalar reference."""
import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from oracle import (ASSERTS, CASES, COVERS, EXTRA_CASES, FIELDS, INPUTS, OUTPUTS,
                    assertions, assumptions, covers, legal, reference, step, violations)

ROOT = Path(__file__).resolve().parent
BACKENDS = ("informal", "native")
RC = {"BOUNDED_SAFE": 0, "COVERED": 0, "FAILED": 1, "INCONSISTENT": 2, "INCONCLUSIVE": 4}


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def vcd_rows(path, top, length):
    # Fixed InFormal scalar dialect. A final empty timestamp is not a sample.
    symbols, values, rows = {}, {}, []
    active = []
    now = None
    for line in path.read_text().splitlines():
        line = line.strip()
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "$scope":
            active.append(fields[2])
        elif fields[0] == "$upscope":
            check(active, "unmatched VCD upscope")
            active.pop()
        elif fields[0] == "$var" and active == [top] and fields[4] in (*FIELDS[top], "at_start"):
            check(now is None and fields[2] == "1" and fields[5:] == ["$end"], "expected scalar VCD field")
            check(fields[3] not in symbols and fields[4] not in symbols.values(), "duplicate VCD field")
            symbols[fields[3]] = fields[4]
        elif line.startswith("#"):
            if now is not None and now % 10 == 0:
                rows.append(values.copy())
            stamp = int(line[1:])
            check(stamp == (0 if now is None else now + 5), f"unexpected VCD timestamp {stamp}")
            now = stamp
        elif line[0] in "bBrR" and fields[-1] in symbols:
            raise ValueError("vector value for scalar VCD field")
        elif line[1:] in symbols:
            check(now is not None and now % 10 == 0 and now < 10 * length, "off-sample VCD update")
            check(line[0] in "01", "nonconcrete witness")
            values[symbols[line[1:]]] = int(line[0])
    check(not active and set(FIELDS[top]) <= set(symbols.values()), "incomplete VCD")
    check(now == 10 * length and len(rows) == length, "wrong VCD duration")
    return rows


def witness(folder, backend, p, top, flags):
    n = p["sample"] + 1
    if backend == "native":
        check("vcd" not in p, "unexpected VCD in native report")
        rows = p["trace"]
    else:
        check("trace" not in p, "unexpected trace in informal report")
        check(p["vcd"] == f"work/{top}.{p['id']}.vcd", "incorrect witness link")
        path = folder / p["vcd"]
        check(path.resolve().is_relative_to(folder.resolve()), "VCD outside result directory")
        rows = vcd_rows(path, top, n)
    check(isinstance(rows, list) and len(rows) == n, "trace length")
    frames = []
    width = len(INPUTS[top])
    for t, row in enumerate(rows):
        check(isinstance(row, dict) and set(FIELDS[top]) <= row.keys(), f"missing signal at sample {t}")
        frame = tuple(row[f] for f in FIELDS[top])
        check(all(type(v) is int and v in (0, 1) for v in frame), f"non-Boolean frame at sample {t}")
        if "at_start" in row:
            check(type(row["at_start"]) is int and row["at_start"] == int(t == 0), "wrong at_start")
        check(legal(flags, t, frame[:width]), f"illegal inputs at sample {t}")
        if t:
            prev = frames[-1]
            expected = step(top, flags, t - 1, prev[:width], prev[width:])
            check(expected == frame[width:], f"wrong transition at sample {t}")
        frames.append(frame)
    if p["kind"] == "assert":
        check(n > 1 and p["id"] in violations(top, frames[-2][:width], frames[-2][width:],
                                              frames[-1][width:]), "false failure")
    else:
        check(p["id"] in covers(top, n - 1, frames[-1][:width], frames[-1][width:]), "false cover")
    return frames


def inspect(folder, backend, top, flags, depth, status, first):
    result = json.loads((folder / "report.json").read_text(), object_pairs_hook=unique_keys)
    check(type(result["depth"]) is int and
          (result["schema"], result["backend"], result["top"], result["depth"], result["status"])
          == ("kirimasim-formal/1", backend, top, depth, status),
          f"report header or verdict (expected {status}, got {result.get('status')})")
    check(sorted(result["assumptions"]) == sorted(assumptions(flags)), "assumption inventory")
    # The only inconsistent case in these suites contradicts the initial reset.
    if backend == "informal":
        last = result["assumption_depth_raw"]
        check(type(last) is int and last == (0 if status == "INCONSISTENT" else depth - 1),
              "incorrect assumption depth")
    elif status == "INCONSISTENT":
        check(type(result["first_illegal"]) is int and result["first_illegal"] == 0, "wrong first_illegal")
    else:
        check("first_illegal" not in result, "unexpected first_illegal")
    props = result["properties"]
    expected_ids = (*assertions(top, flags), *COVERS[top])
    check(sorted(p["id"] for p in props) == sorted(expected_ids), "property inventory")
    traces = {}
    for p in props:
        key = p["id"]
        cover = key in COVERS[top]
        check(p["kind"] == ("cover" if cover else "assert"), "property kind for " + key)
        if key in first:
            expected = "COVERED" if cover else "FAILED"
            check(type(p["sample"]) is int and (p["status"], p["sample"]) == (expected, first[key]),
                  "bad result or sample for " + key)
            traces[key] = witness(folder, backend, p, top, flags)
        else:
            expected = "INCONCLUSIVE" if status == "INCONSISTENT" else (
                ("NOT_REACHED" if backend == "native" else "INCONCLUSIVE") if cover else "BOUNDED_SAFE")
            check(p["status"] == expected and not {"sample", "trace", "vcd"}.intersection(p),
                  "unexpected result for " + key)
    return traces


def check_failures(stderr, source, top, frames, goal):
    """Match each simulator diagnostic to its labeled assertion and sampling edge."""
    width = len(INPUTS[top])
    expected = []
    for sample, (prev, row) in enumerate(zip(frames, frames[1:]), 1):
        for label in violations(top, prev[:width], prev[width:], row[width:]):
            expected.append((label, sample * 10000 + 5000))
    check((goal, (len(frames) - 1) * 10000 + 5000) in expected, "missing target violation")
    lines = source.splitlines()
    actual = []
    for line in stderr.splitlines():
        if "Assertion failed" not in line:
            continue
        match = re.fullmatch(r"(?:.*/)?dut\.sv:(\d+):(?:\d+:)? error: Assertion failed "
                             r"\[tb\.dut @ (\d+)ps\]", line)
        check(match is not None, f"unrecognized assertion diagnostic: {line}")
        lineno, time = map(int, match.groups())
        check(1 <= lineno <= len(lines), f"invalid assertion line {lineno}")
        label = re.match(r"\s*(\w+)\s*:\s*assert\s+property\b", lines[lineno - 1])
        check(label is not None, f"missing assertion label at line {lineno}")
        actual.append((label[1], time))
    check(sorted(actual) == sorted(expected), f"expected violations {expected}, got {actual}")


def replay(sim, parent, source, top, frames, goal):
    # Exercise the original SVA on the four-state simulator, with a clean control.
    inputs = INPUTS[top]
    for name, content, code in (("mutant", source, 1), ("control", (ROOT/"rtl"/(top+".sv")).read_text(), 0)):
        where = parent / name
        where.mkdir()
        (where/"dut.sv").write_text(content)
        tb = ["`timescale 1ns/1ps", "module tb;", f"logic clk, {', '.join(inputs)};",
              f"wire {', '.join(OUTPUTS[top])};", f"{top} dut(.*);", "initial begin", "clk = 0;"]
        for row in frames:
            tb.extend(f"{sig} = {val};" for sig, val in zip(inputs, row))
            tb.append("#5; clk = 1; #5; clk = 0;")
        tb.extend(["$finish;", "end", "endmodule"])
        (where/"tb.sv").write_text("\n".join(tb)+"\n")
        res = subprocess.run([sim, "--top=tb", "--state=4", "--fail-on-error", "--wave=trace.vcd",
                              "dut.sv", "tb.sv"], cwd=where, capture_output=True, timeout=30, text=True)
        (where/"sim.log").write_text(res.stdout+res.stderr)
        check(res.returncode == code, "simulator status in "+str(where))
        if code:
            check_failures(res.stderr, content, top, frames, goal)
        else:
            check("Assertion failed" not in res.stderr, "unexpected control failure")


def matrix(extended):
    cases = CASES | EXTRA_CASES if extended else CASES
    depths = (2, 3, 4, 5) if extended else (2, 3, 5)
    return [(name, depth, top, flags) for name, (top, flags) in cases.items() for depth in depths]


def source_for(top, flags):
    return "".join(f"`define {flag} 1\n" for flag in flags) + (ROOT / "rtl" / (top + ".sv")).read_text()


def print_plan(plan):
    print("Expected results only (no checker executed)")
    print("case            depth  status          first sample per property")
    for name, depth, top, flags in plan:
        status, first = reference(top, flags, depth)
        hits = " ".join(f"{key}={t}" for key, t in sorted(first.items()))
        print(f"{name:<16}{depth:>3}    {status:<16}{hits or '-'}")
    print(f"{len(plan)} inputs x {len(BACKENDS)} backends = {len(plan) * len(BACKENDS)} planned runs")


def check_inventory(plan, results):
    expected = {(case, depth, backend) for case, depth, _, _ in plan for backend in BACKENDS}
    actual = {(row["case"], row["depth"], row["backend"]) for row in results}
    check(expected and len(expected) == len(plan) * len(BACKENDS), "empty or duplicate test plan")
    check(actual == expected and len(results) == len(expected), "missing, extra or duplicate results")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extended", action="store_true", help="add depth 4 and register/edge cases")
    parser.add_argument("--plan", action="store_true", help="show expected results without running checkers")
    for key in (*BACKENDS, "out"):
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--sim", type=Path, help="kirimasim executable for extra counterexample replay")
    options = parser.parse_args()
    plan = matrix(options.extended)
    if options.plan:
        if options.out or options.sim or options.informal or options.native:
            parser.error("--plan cannot be combined with execution options")
        print_plan(plan)
        return 0
    if not options.out:
        parser.error("--out is required")
    executables = [*BACKENDS, "sim"] if options.sim else BACKENDS
    for key in executables:
        path = getattr(options, key)
        if not path or not path.is_file() or not os.access(path, os.X_OK):
            parser.error(f"--{key} requires an executable, got {path}")
    if options.out.exists():
        parser.error(f"output already exists: {options.out}")
    options.out.mkdir(parents=True, exist_ok=False)
    suite = ET.Element("testsuite", name="kirimasim-formal-cross")
    results = []
    bad = 0
    for case, depth, top, flags in plan:
        source = source_for(top, flags)
        parent = options.out / f"{case}-d{depth}"
        parent.mkdir()
        sv = parent / "design.sv"
        sv.write_text(source)
        status, first = reference(top, flags, depth)
        for backend in BACKENDS:
            test = ET.SubElement(suite, "testcase", classname=case, name=f"{backend}.d{depth}")
            folder = parent / backend
            row = dict(case=case, backend=backend, depth=depth, expected=status, hits=first,
                       replay=0, passed=False)
            try:
                with (parent / (backend + ".log")).open("w") as log:
                    proc = subprocess.run([getattr(options, backend).resolve(), top, str(depth), sv, folder],
                                          stdout=log, stderr=subprocess.STDOUT, timeout=45)
                row["exit_code"] = proc.returncode
                check(proc.returncode == RC[status], f"exit {proc.returncode}, expected {RC[status]}")
                traces = inspect(folder, backend, top, flags, depth, status, first)
                row["witnesses"] = len(traces)
                if options.sim and status == "FAILED":
                    failures = [key for key in assertions(top, flags) if key in traces]
                    for key in failures:
                        dest = folder if len(failures) == 1 else folder / key
                        if dest != folder:
                            dest.mkdir()
                        replay(options.sim.resolve(), dest, source, top, traces[key], key)
                        row["replay"] += 1
                row["passed"] = True
            except Exception as ex:
                row["error"] = str(ex)
                ET.SubElement(test, "failure", message=str(ex))
                print(parent.name, backend, ex, file=sys.stderr)
                bad += 1
            results.append(row)
    check_inventory(plan, results)
    suite.set("tests", str(len(results)))
    suite.set("failures", str(bad))
    ET.ElementTree(suite).write(options.out/"junit.xml", encoding="utf-8", xml_declaration=True)
    summary = dict(tests=len(results), failures=bad, witnesses=sum(r.get("witnesses", 0) for r in results),
                   replay_pairs=sum(r["replay"] for r in results), results=results)
    (options.out/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(f"{len(results)-bad}/{len(results)} expectations met, {summary['witnesses']} witnesses checked, "
          f"{summary['replay_pairs']} mutant/control simulation pairs")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
