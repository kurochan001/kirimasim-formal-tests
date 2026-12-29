# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Independently check native k-induction on the fixed guard example, outside bounded verdicts."""
import argparse
import json
import os
import subprocess
import sys
from itertools import product
from pathlib import Path

import run
from evidence import check, native_signals
from induction import TOP, graph, load
from sweep import digest

# The exhaustive reference below applies only to this reviewed RTL and its ESCAPE variant.
RTL_SHA256 = "01d85ce73e3788c7d89723f9e7085b12a9ca2aa87f92bb4ff2a90270ae87b30b"
TARGET = "ap_safe"
CASES = {"control": (), "escape": ("ESCAPE",)}
CODES = {"ALL_UNSAT": 0, "STEP_SAT": 4, "BASE_FAILED": 1}


def invariant():
    """Check initiation, preservation and implication for every legal input."""
    pairs = list(product((0, 1), repeat=2))
    accepted = {(0, 0), (0, 1)}
    for q in pairs:
        for sel in (0, 1):
            check(run.legal((), 0, (0, sel)) and not run.legal((), 0, (1, sel)), "wrong reset assumption")
            check(run.step(TOP, (), 0, (0, sel), q) in accepted, "reset does not establish invariant")
    for q in accepted:
        check(not all(q), "invariant does not imply ap_safe")
        for inputs in pairs:
            # All four input combinations are legal forever after reset.
            check(run.legal((), 1, inputs) and run.step(TOP, (), 1, inputs, q) in accepted,
                  "invariant is not closed under legal transitions")
    return dict(predicate="hi == 0", first_sample=1, states=sorted(2 * hi + lo for hi, lo in accepted),
                initiation=True, preservation=True, implication=True)


def step_failure(flags, k):
    """Enumerate every simple path with k safe states and a bad successor."""
    # A node is (at_start, hi, lo). Only the very first node may require reset.
    paths = {(q,) for q in product((0, 1), repeat=3) if not all(q[1:])}
    for t in range(k):
        extended = set()
        for path in paths:
            start, hi, lo = path[-1]
            for inputs in product((0, 1), repeat=2):
                if start and inputs[0]:
                    continue
                q = run.step(TOP, flags, t, inputs, (hi, lo))
                node = (0, *q)
                if node not in path and all(q) == (t == k - 1):
                    extended.add((*path, node))
        paths = extended
    return bool(paths)


def check_path(rows, k, flags, *, base):
    """Only a base trace starts at power-up. Step frames may start after reset."""
    check(isinstance(rows, list) and len(rows) == k + 1, "incorrect trace length")
    states = set()
    for t, row in enumerate(rows):
        check(isinstance(row, dict) and row.keys() == {*run.FIELDS[TOP], "at_start"} and
              all(type(x) is int and x in (0, 1) for x in row.values()), "invalid guard frame")
        start = row["at_start"]
        check((not start or (not t and not row["rst_n"])) and (not base or start == int(t == 0)),
              "invalid initial reset or at_start")
        q = row["hi"], row["lo"]
        if t:
            prev = rows[t - 1]
            inputs = prev["rst_n"], prev["sel"]
            check(q == run.step(TOP, flags, t - 1, inputs, (prev["hi"], prev["lo"])), "invalid guard transition")
        if not base:
            check((start, q) not in states, "repeated state in a simple path")
            states.add((start, q))
        if t or not base:
            check(all(q) == (t == k), "wrong violation sample")
    if base:
        return run.checked_frames(TOP, flags, rows, len(rows))


def inspect(data, flags, k, analysis):
    """Compare both obligations, even when the base already has a counterexample."""
    check((data["schema"], data["backend"], data["top"], data["target"], data["assumptions"]) ==
          ("kirimasim-formal/k-induction/1", "native", TOP, TARGET, ["as_initial_reset"]), "wrong proof target")
    check(type(data["k"]) is int and data["k"] == k and data["simple_path"] is True and
          type(data["first_sample"]) is int and data["first_sample"] == 1, "wrong induction parameters")
    signals = data["signals"]
    native_signals(TOP, signals)
    check("at_start" in signals and all(meta["kind"] == ("input" if name in run.INPUTS[TOP] else "state")
                                        for name, meta in signals.items()), "wrong guard signal inventory")
    bad = analysis["first_bad"]
    base_sat = bad is not None and bad <= k
    step_sat = step_failure(flags, k)
    expected = "BASE_FAILED" if base_sat else "STEP_SAT" if step_sat else "ALL_UNSAT"
    check(data["status"] == expected, f"expected {expected} at k={k}")
    checks = data["checks"]
    check(set(checks) == {"base", "step"}, "missing or extra obligation")
    frames = None
    for key, sat in (("base", base_sat), ("step", step_sat)):
        part = checks[key]
        base = key == "base"
        fields = {"status"}
        if base:
            fields.add("checked_samples")
            check(type(part["checked_samples"]) is int and part["checked_samples"] == k + 1, "wrong base depth")
        check(part["status"] == ("SAT" if sat else "UNSAT"), f"wrong {key} status")
        if sat:
            fields.add("frames")
            path = check_path(part["frames"], k, flags, base=base)
            if base:
                fields.add("sample")
                check(type(part["sample"]) is int and part["sample"] == bad == k, "wrong base sample")
                frames = path
        check(set(part) == fields, f"unexpected {key} evidence")
    if expected == "ALL_UNSAT":
        check(data["legal_paths"] == dict(status="ENDLESS", formula="continuation.smt2"),
              "missing legal continuation")
    else:
        check("legal_paths" not in data, "unexpected continuation")
    return frames


def verify(root, tools=None):
    """Run all six probes or recheck their stored evidence without executables."""
    check(digest(run.ROOT / "rtl/guard.sv") == RTL_SHA256, "review guard RTL before reusing its proof")
    checker = {name: digest(run.ROOT / name) for name in
               ("guard_proof.py", "induction.py", "oracle.py", "run.py", "evidence.py")}
    report = dict(schema="kirimasim-formal-tests/guard/1", top=TOP, target=TARGET,
                  assumptions=["as_initial_reset"], method="k-induction", checker=checker, results={})
    files = []
    for case, flags in CASES.items():
        folder = root / case
        source = folder / "design.sv"
        rtl = run.source_for(TOP, flags)
        if tools:
            folder.mkdir()
            source.write_text(rtl)
        check(source.read_bytes() == rtl.encode(), "wrong RTL")
        files.append(source)
        analysis = graph(bool(flags))
        check(analysis["first_bad"] == (3 if flags else None) and analysis["unreachable_step1_starts"] == [2]
              and bool(analysis["step2_failures"]) == bool(flags), "wrong guard reachability")
        outcomes = {}
        for k in (1, 2, 3):
            dest = folder / f"k{k}"
            raw = dest / "k-induction.json"
            if tools:
                proc = subprocess.run([tools.native, "--k-induct", TARGET, TOP, str(k), source, dest],
                                      capture_output=True, text=True, timeout=45)
                check(proc.stdout.strip() in CODES and CODES[proc.stdout.strip()] == proc.returncode,
                      f"{case} k={k} exit {proc.returncode}: {proc.stderr}")
            data = load(raw)
            frames = inspect(data, flags, k, analysis)
            versions = data["versions"]
            check(all(isinstance(versions[key], str) and versions[key]
                      for key in ("native", "slang", "slang_revision", "z3")), "missing version")
            check(report.setdefault("versions", versions) == versions, "mixed native versions")
            if tools:
                check(proc.stdout.strip() == data["status"], "stdout disagrees with proof")
            files.append(raw)
            outcomes[f"k{k}"] = data["status"]
            if data["status"] == "ALL_UNSAT":
                formula = dest / "continuation.smt2"
                check(formula.stat().st_size > 0, "empty continuation formula")
                files.append(formula)
            if frames:
                if tools:
                    run.replay(tools.sim, dest, rtl, TOP, frames, TARGET, flags)
                run.audit_replay(dest, TOP, flags, TARGET, frames)
                files.extend(dest / variant / name for variant in ("mutant", "control")
                             for name in ("dut.sv", "tb.sv", "sim.log", "trace.vcd"))
        result = dict(design=f"{case}/design.sv", obligations=outcomes, reachable=analysis["reachable"])
        if flags:
            result.update(status="FAILED", sample=analysis["first_bad"], trace="escape/k3/mutant/trace.vcd")
        else:
            result.update(status="PROVEN", proof=invariant())
        report["results"][case] = result
    report["sha256"] = {p.relative_to(root).as_posix(): digest(p) for p in files}
    return report


def manifest(report):
    control, escape = (report["results"][case] for case in CASES)
    check(control["status"] == "PROVEN" and escape["status"] == "FAILED", "incomplete guard results")
    return dict(schema="kirimasim-regress.formal/1",
                tools=[dict(name="guard_proof.py", version=report["checker"]["guard_proof.py"]),
                       dict(name="kirimasim-formal-native", version=report["versions"]["native"])],
                checks=[dict(name=f"control/{TARGET}", kind="assert", mode="prove", status="proven",
                             engine="native k-induction and exhaustive guard invariant"),
                        dict(name=f"escape/{TARGET}", kind="assert", mode="prove", status="violated",
                             engine="native k-induction base", trace=escape["trace"])])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--out", type=Path)
    where.add_argument("--audit", type=Path)
    parser.add_argument("--native", type=Path, default=os.environ.get("NATIVE"))
    parser.add_argument("--sim", type=Path, default=os.environ.get("KIRIMASIM"))
    args = parser.parse_args()
    try:
        root = args.out or args.audit
        if args.out:
            if not args.native or not args.sim:
                parser.error("supply --native and --sim or set NATIVE and KIRIMASIM")
            args.native, args.sim = (path.resolve(strict=True) for path in (args.native, args.sim))
            root.mkdir(parents=True)
        report = verify(root, args if args.out else None)
        for name, data in (("report.json", report), ("formal.json", manifest(report))):
            path = root / name
            if args.out:
                path.write_text(json.dumps(data, indent=2) + "\n")
            else:
                check(json.dumps(load(path), sort_keys=True) == json.dumps(data, sort_keys=True),
                      f"{name} disagrees with evidence")
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f"guard proof failed: {exc}", file=sys.stderr)
        return 1
    print("guard.ap_safe: control PROVEN, escape FAILED at sample 3, six native checks and one replay pair")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
