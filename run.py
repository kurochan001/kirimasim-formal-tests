# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Cross-check bounded results and witnesses against an exhaustive reference."""
import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import burst_model
import expressions
import fifo_model
import lite_model
import machines
import properties
from evidence import check, check_sim_wave, native_rows, native_signals, unique_keys, vcd_rows
from oracle import (ASSERTS, BOUND_CASES, CASES, COVERS, EXTRA_CASES, FIELDS, INPUTS, OUTPUTS, REPLAY_INITIAL,
                    PREFIX_CASES, RESET_CASES, VECTOR_CASES, WIDTHS, assertions, assumptions, control_flags,
                    covers, first_illegal, known_start, legal, port_type, reference, reference_depths,
                    step, violations, width as bit_width)

ROOT = Path(__file__).resolve().parent
BACKENDS = ("informal", "native")
RC = {"BOUNDED_SAFE": 0, "COVERED": 0, "FAILED": 1, "INCONSISTENT": 2, "INCONCLUSIVE": 4}


def view(backend, flags):
    """The pinned fork judges some assertions late. Everything else is common to both checkers."""
    return flags._replace(late=True) if backend == "informal" and isinstance(flags, properties.Waves) else flags


def outcome(backend, top, flags, depth, expected):
    seen = view(backend, flags)
    return expected if seen == flags else reference(top, seen, depth)


def late_results(plan, expected):
    """Designs on which the pinned fork is known to differ from the reference."""
    return sum(outcome("informal", top, flags, depth, expected[case, depth]) != expected[case, depth]
               for case, depth, top, flags in plan)


def failures_at_end(top, flags, frames):
    """Assertions that fail at the last of these samples."""
    if top == "waves":
        return [key for key in properties.events(flags, len(frames) - 1) if key in ASSERTS[top]]
    width = len(INPUTS[top])
    return violations(top, frames[-2][:width], frames[-2][width:], frames[-1][width:], flags) if len(frames) > 1 else ()


def witness(folder, backend, p, top, flags, signals=None):
    n = p["sample"] + 1
    if backend == "native":
        check("vcd" not in p, "unexpected VCD in native report")
        rows = native_rows(top, p["trace"], signals)
    else:
        check("trace" not in p, "unexpected trace in informal report")
        check(p["vcd"] == f"work/{top}.{p['id']}.vcd", "incorrect witness link")
        path = folder / p["vcd"]
        check(path.resolve().is_relative_to(folder.resolve()), "VCD outside result directory")
        rows = vcd_rows(path, top, n, p["id"])
    frames = checked_frames(top, flags, rows, n)
    width = len(INPUTS[top])
    if p["kind"] == "assert":
        check(p["id"] in failures_at_end(top, flags, frames), "false failure")
    else:
        check(p["id"] in covers(top, n - 1, frames[-1][:width], frames[-1][width:], flags), "false cover")
    return frames


def checked_frames(top, flags, rows, n):
    """Validate a legal execution before checking the specific property it witnesses."""
    check(isinstance(rows, list) and len(rows) == n, "trace length")
    frames = []
    width = len(INPUTS[top])
    for t, row in enumerate(rows):
        check(isinstance(row, dict) and set(FIELDS[top]) <= row.keys(), f"missing signal at sample {t}")
        frame = tuple(row[f] for f in FIELDS[top])
        check(all(type(v) is int and 0 <= v < 1 << bit_width(top, f)
                  for f, v in zip(FIELDS[top], frame)), f"invalid value at sample {t}")
        if "at_start" in row:
            check(type(row["at_start"]) is int and row["at_start"] == int(t == 0), "wrong at_start")
        check(legal(flags, t, frame[:width]), f"illegal inputs at sample {t}")
        if not t:
            check(known_start(top, flags, frame[width:]) in (None, frame[width:]), "wrong initial state")
        else:
            prev = frames[-1]
            expected = step(top, flags, t - 1, prev[:width], prev[width:])
            check(expected == frame[width:], f"wrong transition at sample {t}")
        frames.append(frame)
    return frames


def inspect(folder, backend, top, flags, depth, status, first, unresolved=()):
    flags = view(backend, flags)
    result = json.loads((folder / "report.json").read_text(), object_pairs_hook=unique_keys)
    check(type(result["depth"]) is int and
          (result["schema"], result["backend"], result["top"], result["depth"], result["status"])
          == ("kirimasim-formal/1", backend, top, depth, status),
          f"report header or verdict (expected {status}, got {result.get('status')})")
    check(sorted(result["assumptions"]) == sorted(assumptions(flags)), "assumption inventory")
    if backend == "native" and top in WIDTHS:
        native_signals(top, result.get("signals"))
    illegal = first_illegal(flags) if status == "INCONSISTENT" else None
    if backend == "informal":
        last = result["assumption_depth_raw"]
        check(type(last) is int and last == (max(0, illegal - 1) if illegal is not None else depth - 1),
              "incorrect assumption depth")
    elif status == "INCONSISTENT":
        check(type(result["first_illegal"]) is int and result["first_illegal"] == illegal, "wrong first_illegal")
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
            traces[key] = witness(folder, backend, p, top, flags, result.get("signals"))
        else:
            expected = "INCONCLUSIVE" if status == "INCONSISTENT" or key in unresolved else (
                ("NOT_REACHED" if backend == "native" else "INCONCLUSIVE") if cover else "BOUNDED_SAFE")
            check(p["status"] == expected and not {"sample", "trace", "vcd"}.intersection(p),
                  "unexpected result for " + key)
    return traces


def check_failures(stderr, source, top, frames, goal, flags=()):
    """Match each simulator diagnostic to its labeled assertion and sampling edge."""
    # Since 0.7.5 the scope includes the assertion label. Guessing from its
    # last component could mistake an instance with the same name for a label.
    banners = [line for line in stderr.splitlines() if line.startswith("kirimasim: info: kirimasim ")]
    check(len(banners) == 1, "expected one kirimasim version banner")
    version = re.match(r"kirimasim: info: kirimasim (\d+)\.(\d+)\.(\d+)(?:[-+]\S+)?(?:\s|$)", banners[0])
    check(version is not None, "unknown kirimasim version")
    labelled = tuple(map(int, version.groups())) >= (0, 7, 5)
    expected = [(label, sample * 10000 + 5000) for sample in range(len(frames))
                for label in failures_at_end(top, flags, frames[:sample + 1])]
    # A late trace ends after the simulator has already reported the failure.
    check(any(label == goal and (top == "waves" or time == (len(frames) - 1) * 10000 + 5000)
              for label, time in expected), "missing target violation")
    lines = source.splitlines()
    actual = []
    for line in stderr.splitlines():
        if "Assertion failed" not in line:
            continue
        match = re.fullmatch(r"(?:.*/)?dut\.sv:(\d+):(?:\d+:)? error: Assertion failed "
                             r"\[tb\.dut((?:\.\w+)*) @ (\d+)ps\]", line)
        check(match is not None, f"unrecognized assertion diagnostic: {line}")
        lineno, time = int(match[1]), int(match[3])
        check(1 <= lineno <= len(lines), f"invalid assertion line {lineno}")
        label = re.match(r"\s*(\w+)\s*:\s*assert\s+property\b", lines[lineno - 1])
        check(label is not None, f"missing assertion label at line {lineno}")
        scope = match[2].lstrip(".")
        if labelled:
            check(scope.split(".")[-1] == label[1], f"scope disagrees with assertion at line {lineno}")
            actual.append((scope, time))
        else:
            actual.append((f"{scope}.{label[1]}" if scope else label[1], time))
    check(sorted(actual) == sorted(expected), f"expected violations {expected}, got {actual}")


def testbench(top, frames):
    inputs = INPUTS[top]
    tb = ["`timescale 1ns/1ps", "module tb;"]
    for kind, names in (("logic", ("clk", *inputs)), ("wire", OUTPUTS[top])):
        scalars = []
        for sig in names:
            size = bit_width(top, sig)
            if size == 1:
                scalars.append(sig)
            else:
                left, right, signed = port_type(top, sig)
                qualifier = " signed" if signed else ""
                tb.append(f"{kind}{qualifier} [{left}:{right}] {sig};")
        if scalars:
            tb.append(f"{kind} {', '.join(scalars)};")
    tb.extend([f"{top} dut(.*);", "initial begin", "clk = 0;"])
    if top in REPLAY_INITIAL:
        # Deposit the solver's concrete power-up state, releasing the
        # variables before the first edge so the DUT alone updates them.
        for sig, value in zip(OUTPUTS[top], frames[0][len(inputs):], strict=True):
            tb.append(f"force dut.{sig} = {bit_width(top, sig)}'d{value};")
        tb.extend(f"release dut.{sig};" for sig in OUTPUTS[top])
    for row in frames:
        for sig, val in zip(inputs, row):
            size = bit_width(top, sig)
            # An unsized decimal literal is limited to 32 bits.
            tb.append(f"{sig} = {val};" if size <= 32 else f"{sig} = {size}'h{val:x};")
        tb.append("#5; clk = 1; #5; clk = 0;")
    tb.extend(["$finish;", "end", "endmodule"])
    return "\n".join(tb) + "\n"


def check_replay(where, log, content, top, frames, goal, flags, *, mutant):
    if mutant:
        check_failures(log, content, top, frames, goal, flags)
    else:
        check("Assertion failed" not in log, "unexpected control failure")
    check_sim_wave(where / "trace.vcd", top, flags if mutant else control_flags(flags),
                   frames, mutant=mutant)


def replay(sim, parent, source, top, frames, goal, flags=()):
    # Exercise the original SVA on the four-state simulator, with a clean control.
    tb = testbench(top, frames)
    control = source_for(top, control_flags(flags))
    for name, content, code in (("mutant", source, 1), ("control", control, 0)):
        where = parent / name
        where.mkdir()
        (where/"dut.sv").write_text(content)
        (where/"tb.sv").write_text(tb)
        res = subprocess.run([sim, "--top=tb", "--state=4", "--fail-on-error", "--wave=trace.vcd",
                              "dut.sv", "tb.sv"], cwd=where, capture_output=True, timeout=30, text=True)
        (where/"sim.log").write_text(res.stdout+res.stderr)
        check(res.returncode == code, "simulator status in "+str(where))
        check_replay(where, res.stderr, content, top, frames, goal, flags, mutant=bool(code))


def audit_replay(parent, top, flags, goal, frames):
    bench = testbench(top, frames)
    for name, config in (("mutant", flags), ("control", control_flags(flags))):
        where = parent / name
        content = source_for(top, config)
        check((where / "dut.sv").read_text() == content, f"wrong {name} RTL")
        check((where / "tb.sv").read_text() == bench, f"wrong {name} testbench")
        log = (where / "sim.log").read_text()
        finish = f"kirimasim: info: finish at {len(frames) * 10} ns"
        check(finish in log.splitlines(), f"incomplete {name} log")
        check_replay(where, log, content, top, frames, goal, flags, mutant=name == "mutant")


def replay_goals(top, flags, last):
    """Violated assertions to replay. For fixed waveforms, last orders them by the end of their traces."""
    keys = [key for key in assertions(top, flags) if key in last]
    # Fixed waveforms differ only in length, so the longest one shows every failure.
    return [max(keys, key=last.get)] if top == "waves" and keys else keys


def replay_cases(folder, top, flags, traces):
    """One replay directory per violated assertion, even on an inconsistent task."""
    keys = replay_goals(top, flags, {key: len(frames) for key, frames in traces.items()} if top == "waves" else traces)
    for key in keys:
        yield key, folder if len(keys) == 1 else folder / key


MATRICES = {
    "initial": (CASES, (2, 3, 5)),
    "extended": (CASES | EXTRA_CASES, (2, 3, 4, 5)),
    "fifo": (fifo_model.CASES, (2, 3, 4, 5, 6, 8, 9, 10)),
    "bus": (lite_model.CASES, (3, 4, 5, 6, 7, 12)),
    "burst": (burst_model.CASES, (2, 3, 4, 5, 12)),
    "reset": (RESET_CASES, (2, 3, 4, 5)),
    "bounds": (BOUND_CASES, (254, 255, 256)),
    "prefix": (PREFIX_CASES, (2, 3, 4, 5)),
    "vectors": (VECTOR_CASES, range(2, 7)),
    "operators": (expressions.CASES, (3,)),
    "properties": (properties.catalog(), (properties.DEPTH,)),
}


COUNT_REJECTIONS = ("vectors", "vectors-both", "operators", "properties")


def matrix(suite="initial", depths=None):
    cases, defaults = MATRICES["vectors" if suite == "vectors-both" else suite]
    if depths is None:
        depths = defaults
    return [(name, depth, top, flags) for name, (top, flags) in cases.items() for depth in depths]


def expectations(plan):
    groups = {}
    for name, depth, top, flags in plan:
        groups.setdefault((name, top, flags), []).append(depth)
    expected = {}
    for (name, top, flags), depths in groups.items():
        for depth, result in reference_depths(top, flags, depths).items():
            expected[name, depth] = result
    return expected


def depth_range(value):
    """Accept a single depth or an inclusive interval of supported depths."""
    match = re.fullmatch(r"([0-9]{1,3})(?:\.\.([0-9]{1,3}))?", value)
    if match:
        first, last = int(match[1]), int(match[2] or match[1])
        if 2 <= first <= last <= 256:
            return range(first, last + 1)
    raise argparse.ArgumentTypeError("expected N or FIRST..LAST within 2..256")


def source_for(top, flags):
    if top in machines.TOPS:
        return machines.source(top, flags)
    if top == "expr":
        return expressions.source(flags)
    if top == "waves":
        return properties.source(flags)
    return "".join(f"`define {flag} 1\n" for flag in flags) + (ROOT / "rtl" / (top + ".sv")).read_text()


def rejects(suite, backend, top, flags, *, legacy_native=False):
    """Unsupported designs must be refused until the checker can really decide them."""
    if backend != "native":
        return False
    if top == "expr":
        if legacy_native:
            return expressions.uses_extended(flags.designs())
        return any(map(expressions.variable_divisor, flags.designs()))
    return suite == "vectors" or (legacy_native and top == "waves" and flags.form in properties.ADDITIONAL)


def print_plan(plan, suite):
    print("Expected results only (no checker executed)")
    print("case            depth  status          first sample per property")
    expected = expectations(plan)
    for name, depth, _, _ in plan:
        status, first = expected[name, depth]
        hits = " ".join(f"{key}={t}" for key, t in sorted(first.items()))
        print(f"{name:<16}{depth:>3}    {status:<16}{hits or '-'}")
    refused = sum(rejects(suite, "native", top, flags) for _, _, top, flags in plan)
    if refused:
        print(f"{len(plan)} informal checks + {len(plan) - refused} native checks + "
              f"{refused} native rejection tests (no native verdict)")
    else:
        print(f"{len(plan)} inputs x {len(BACKENDS)} backends = {len(plan) * len(BACKENDS)} planned runs")


def check_rejection(top, folder, log, code, *, legacy_native=False):
    check(code == 2, f"expected an unsupported design, got exit {code}")
    check(not (folder / "report.json").exists(), "unexpected verdict for unsupported design")
    if top == "expr" and not legacy_native:
        check(re.fullmatch(r"invalid or unsupported: expected a constant divisor other than 0 "
                           r"\((?:[^\n]*/)?design\.sv:\d+:\d+\)", log.read_text().strip()),
              "expected a constant divisor diagnostic with source location")
        return
    if legacy_native and top in ("expr", "waves"):
        check(re.fullmatch(r"invalid or unsupported: [^\n]+", log.read_text().strip()), "expected one diagnostic")
        return
    errors = {f"invalid or unsupported: expected scalar: {name}" for name in WIDTHS[top]}
    check(log.read_text().strip() in errors, "expected a scalar-only diagnostic naming a vector port")


def check_inventory(plan, results):
    expected = {(case, depth, backend) for case, depth, _, _ in plan for backend in BACKENDS}
    actual = {(row["case"], row["depth"], row["backend"]) for row in results}
    check(expected and len(expected) == len(plan) * len(BACKENDS), "empty or duplicate test plan")
    check(actual == expected and len(results) == len(expected), "missing, extra or duplicate results")


def execute(options, parent, top, flags, row):
    """Run one engine, retaining partial diagnostics if validation fails."""
    backend, depth = row["backend"], row["depth"]
    status, first = row["expected"], row["hits"]
    reject = status == "UNSUPPORTED"
    folder = parent / backend
    log_path = parent / (backend + ".log")
    sv = parent / "design.sv"
    with log_path.open("w") as log:
        proc = subprocess.run([getattr(options, backend).resolve(), top, str(depth), sv, folder],
                              stdout=log, stderr=subprocess.STDOUT, timeout=45)
    row["exit_code"] = proc.returncode
    if reject:
        check_rejection(top, folder, log_path, proc.returncode)
        traces = {}
    else:
        check(proc.returncode == RC[status], f"exit {proc.returncode}, expected {RC[status]}")
        traces = inspect(folder, backend, top, flags, depth, status, first)
    row["witnesses"] = len(traces)
    # Even an INCONSISTENT task can have real violations on a legal prefix.
    if options.sim and not reject:
        for key, dest in replay_cases(folder, top, flags, traces):
            if dest != folder:
                dest.mkdir()
            replay(options.sim.resolve(), dest, sv.read_text(), top, traces[key], key, flags)
            row["replay"] += 1
    row["passed"] = True


def main():
    if sys.version_info < (3, 12):
        raise SystemExit("Python 3.12 or later is required")
    parser = argparse.ArgumentParser(description=__doc__)
    suites = parser.add_mutually_exclusive_group()
    for name, help_text in (
        ("extended", "add depth 4 and register/edge cases"),
        ("fifo", "compare FIFO data and ordering"),
        ("bus", "compare write pairing, delayed responses and read snapshots"),
        ("burst", "compare read burst order, IDs, stalls and last beats"),
        ("reset", "check all power-up states and replay reset failures"),
        ("bounds", "check the last observable sample at the maximum depth"),
        ("prefix", "check earlier evidence when assumptions later conflict"),
        ("vectors", "vector BMC and native rejection tests"),
        ("vectors-both", "require vector BMC from both engines"),
        ("operators", "compare operators, widths and signedness, with native rejections"),
        ("properties", "compare assertion forms on both checkers, including late fork verdicts"),
    ):
        suites.add_argument("--" + name, dest="suite", action="store_const", const=name, help=help_text)
    parser.set_defaults(suite="initial")
    parser.add_argument("--depths", type=depth_range, help="override depths with N or FIRST..LAST inclusive")
    parser.add_argument("--plan", action="store_true", help="show expected results without running checkers")
    for key in (*BACKENDS, "out"):
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--sim", type=Path, help="kirimasim executable for extra counterexample replay")
    options = parser.parse_args()
    plan = matrix(options.suite, options.depths)
    if options.plan:
        if options.out or options.sim or options.informal or options.native:
            parser.error("--plan cannot be combined with execution options")
        print_plan(plan, options.suite)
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
    expected = expectations(plan)
    for case, depth, top, flags in plan:
        source = source_for(top, flags)
        parent = options.out / f"{case}-d{depth}"
        parent.mkdir()
        sv = parent / "design.sv"
        sv.write_text(source)
        for backend in BACKENDS:
            status, first = outcome(backend, top, flags, depth, expected[case, depth])
            reject = rejects(options.suite, backend, top, flags)
            label = f"{backend}.reject" if reject else backend
            test = ET.SubElement(suite, "testcase", classname=case, name=f"{label}.d{depth}")
            row = dict(case=case, backend=backend, depth=depth,
                       expected="UNSUPPORTED" if reject else status, hits={} if reject else first,
                       replay=0, passed=False)
            try:
                execute(options, parent, top, flags, row)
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
    if options.suite in COUNT_REJECTIONS:
        summary["bounded_tests"] = sum(row["expected"] != "UNSUPPORTED" for row in results)
        summary["rejection_tests"] = len(results) - summary["bounded_tests"]
        print(f"{summary['bounded_tests']} bounded tests, {summary['rejection_tests']} rejection tests")
    if options.suite == "properties":
        summary["late_fork_results"] = late_results(plan, expected)
        print(f"{summary['late_fork_results']} fork reports accepted with known late or lost results")
    (options.out/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(f"{len(results)-bad}/{len(results)} expectations met, {summary['witnesses']} witnesses checked, "
          f"{summary['replay_pairs']} mutant/control simulation pairs")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
