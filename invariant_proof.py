# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check native invariant certificates by enumeration and replay initialized failures."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import finite
import machines
import run
from evidence import check, native_rows, native_signals
from induction import load
from sweep import digest

DEPTH = 8  # Native base search only. The independent graph has no depth cutoff.


def query(name):
    return dict(status="UNSAT", formula=f"{name}.smt2")


def inspect(data, top, flags):
    """Check every target, including all base traces when a joint proof fails."""
    graph = finite.transitions(top, flags)
    distances, failures = finite.reachable(graph)
    check((data["schema"], data["backend"], data["top"], sorted(data["assumptions"])) ==
          ("kirimasim-formal/invariant/1", "native", top, sorted(run.assumptions(flags))), "wrong proof target")
    check(type(data["depth"]) is int and data["depth"] == DEPTH, "wrong base depth")
    expected = "FAILED" if failures else "INVARIANT_FOUND"
    check(data["status"] == expected, f"expected {expected} for {top}")
    fields = {"schema", "backend", "top", "assumptions", "depth", "targets", "status", "budget", "versions", "signals"}
    if not failures:
        fields.update(("search", "invariant", "checks", "legal_paths"))
    check(set(data) == fields, "missing or unexpected proof fields")
    signals = data["signals"]
    native_signals(top, signals)
    check("at_start" in signals and all(meta["kind"] == ("input" if name in run.INPUTS[top] else "state")
                                        for name, meta in signals.items()), "wrong signal kind or missing at_start")
    targets = data["targets"]
    check(tuple(item["id"] for item in targets) == run.ASSERTS[top], "wrong assertion inventory")
    result = dict(top=top, assumptions=data["assumptions"], state_order=("at_start", *run.OUTPUTS[top]),
                  reachable=sorted(distances), failures=failures)
    traces, formulas = {}, []
    for i, item in enumerate(targets):
        check(set(item) == {"id", "checks"}, "unexpected target fields")
        key, checks = item["id"], item["checks"]
        base = checks["base"]
        sample = failures.get(key)
        n = DEPTH if sample is None else sample + 1
        check(type(base["checked_samples"]) is int and base["checked_samples"] == n <= DEPTH,
              f"wrong checked samples for {key}")
        if sample is None:
            check(base == dict(checked_samples=DEPTH, status="UNSAT"), f"wrong base for {key}")
        else:
            check(set(base) == {"status", "sample", "checked_samples", "frames"} and
                  base["status"] == "SAT" and type(base["sample"]) is int and base["sample"] == sample,
                  f"wrong failure sample for {key}")
            rows = native_rows(top, base["frames"], signals)
            check(all(isinstance(row, dict) and row.keys() == signals.keys() for row in rows), "wrong frame fields")
            frames = run.checked_frames(top, flags, rows, n)
            check(key in run.failures_at_end(top, flags, frames), f"false failure for {key}")
            traces[key] = frames
        if failures:
            check(set(checks) == {"base"}, "unexpected exclusion on failed proof")
        else:
            exclusion = query(f"exclusion-{i}")
            check(checks == dict(base=base, exclusion=exclusion), f"wrong exclusion for {key}")
            formulas.append(exclusion["formula"])
    if not failures:
        check(data["search"]["status"] == "INVARIANT" and
              data["checks"] == {name: query(name) for name in ("initiation", "closure")} and
              data["legal_paths"] == dict(status="ENDLESS", formula="continuation.smt2"),
              "incomplete invariant checks")
        formulas.extend(("initiation.smt2", "closure.smt2", "continuation.smt2"))
        result["proof"] = finite.prove(top, graph, data["invariant"])
        result["proven"] = run.ASSERTS[top]
    return result, traces, formulas


def verify(root, tools=None):
    for top, expected in finite.RTL.items():
        check(digest(run.ROOT / f"rtl/{top}.sv") == expected, f"review {top} before reusing its proof")
    check(digest(run.ROOT / "machines.py") == finite.GENERATOR, "review machine generator")
    checker = {name: digest(run.ROOT / name) for name in
               ("invariant_proof.py", "finite.py", "oracle.py", "machines.py", "run.py", "evidence.py",
                "induction.py", "sweep.py")}
    report = dict(schema="kirimasim-formal-tests/invariants/1", method="finite enumeration",
                  base_depth=DEPTH, checker=checker, results={})
    files = []
    for case, (top, flags) in finite.CASES.items():
        folder = root / case
        source, dest = folder / "design.sv", folder / "native"
        raw = dest / "invariant.json"
        rtl = run.source_for(top, flags)
        if tools:
            folder.mkdir()
            source.write_text(rtl)
            targets = [arg for key in run.ASSERTS[top] for arg in ("--find-invariant", key)]
            proc = subprocess.run([tools.native, *targets, top, source, dest],
                                  capture_output=True, text=True, timeout=45)
            check(proc.returncode in (0, 1), f"{case}: exit {proc.returncode}: {proc.stderr}")
        check(source.read_bytes() == rtl.encode(), f"{case}: wrong RTL")
        files.extend((source, raw))
        data = load(raw)
        result, traces, formulas = inspect(data, top, flags)
        if tools:
            check(proc.stdout.strip() == data["status"] and proc.returncode == int(bool(traces)),
                  f"{case}: inconsistent native status")
        versions = data["versions"]
        check(all(isinstance(versions[key], str) and versions[key]
                  for key in ("native", "slang", "slang_revision", "z3")), "missing version")
        check(report.setdefault("versions", versions) == versions, "mixed native versions")
        for name in formulas:
            check((dest / name).stat().st_size > 0, f"{case}: empty {name}")
            files.append(dest / name)
        for key, frames in traces.items():
            replay = folder / key
            if tools:
                replay.mkdir()
                run.replay(tools.sim, replay, rtl, top, frames, key, flags)
            run.audit_replay(replay, top, flags, key, frames)
            files.extend(replay / variant / name for variant in ("mutant", "control")
                         for name in ("dut.sv", "tb.sv", "sim.log", "trace.vcd"))
        result["configuration"] = flags._asdict() if isinstance(flags, machines.Machine) else flags
        report["results"][case] = result
    report["sha256"] = {path.relative_to(root).as_posix(): digest(path) for path in files}
    return report


def manifest(report):
    checks = []
    for case, result in report["results"].items():
        for key in result.get("proven", ()):
            checks.append(dict(name=f"{case}/{key}", kind="assert", mode="prove", status="proven",
                               engine="native invariant and finite enumeration"))
        for key in sorted(result["failures"]):
            checks.append(dict(name=f"{case}/{key}", kind="assert", mode="prove", status="violated",
                               engine="native base and replay", trace=f"{case}/{key}/mutant/trace.vcd"))
    return dict(schema="kirimasim-regress.formal/1",
                tools=[dict(name=name, version=report["checker"][name]) for name in ("finite.py", "invariant_proof.py")]
                + [dict(name="kirimasim-formal-native", version=report["versions"]["native"])], checks=checks)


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
        formal = manifest(report)
        for name, data in (("report.json", report), ("formal.json", formal)):
            path = root / name
            if args.out:
                path.write_text(json.dumps(data, indent=2) + "\n")
            else:
                check(json.dumps(load(path), sort_keys=True) == json.dumps(data, sort_keys=True),
                      f"{name} disagrees with evidence")
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as exc:
        print(f"invariant check failed: {exc}", file=sys.stderr)
        return 1
    proven = sum(item["status"] == "proven" for item in formal["checks"])
    print(f"{len(report['results'])} cases, {proven} proven assertions, {len(formal['checks']) - proven} replay pairs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
