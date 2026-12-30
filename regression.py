# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Run the CI selection locally and reconcile its inventories and replay counts."""
import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import audit_sweep
import budget
import hierarchy
import run
import sweep
from evidence import check, unique_keys

SUITES = {
    "extended": ("run.py", "--extended"),
    "fifo": ("run.py", "--fifo"),
    "bus": ("run.py", "--bus"),
    "burst": ("run.py", "--burst"),
    "reset": ("run.py", "--reset"),
    "bounds": ("run.py", "--bounds"),
    "prefix": ("run.py", "--prefix"),
    "vectors-both": ("run.py", "--vectors-both"),
    "operators": ("run.py", "--operators"),
    "properties": ("run.py", "--properties"),
    "machines": ("sweep.py", "--stop", "8"),
    "hierarchy-both": ("hierarchy.py", "--both"),
    "budget": ("budget.py",),
}


def verify_matrix(name, path, data, depths=None, *, legacy_native=False):
    """The original 42 runs are already in the extended suite."""
    plan = run.matrix(name, depths)
    rows = data["results"]
    run.check_inventory(plan, rows)
    expected = run.expectations(plan)
    designs = {case: (top, flags) for case, _, top, flags in plan}
    refused = {case for case, _, top, flags in plan
               if run.rejects(name, "native", top, flags, legacy_native=legacy_native)}
    for key in ("tests", "failures", "witnesses", "replay_pairs"):
        check(type(data[key]) is int, f"invalid count for {key}")
    junit = ET.parse(path / "junit.xml").getroot()
    cases = junit.findall("testcase")
    check(junit.tag == "testsuite" and junit.get("tests") == str(len(rows)) and junit.get("failures") == "0"
          and all(not list(case) for case in cases), "incomplete or failing JUnit results")
    inventory = Counter((case.get("classname"), case.get("name")) for case in cases)
    totals = Counter(bounded=0, rejections=0, witnesses=0, replay_pairs=0)
    for row in rows:
        case, depth, backend = row["case"], row["depth"], row["backend"]
        reject = backend == "native" and case in refused
        label = "native.reject" if reject else backend
        check(inventory.pop((case, f"{label}.d{depth}"), 0) == 1, f"JUnit mismatch for {case} {label}")
        status, hits = ("UNSUPPORTED", {}) if reject else run.outcome(
            backend, *designs[case], depth, expected[case, depth])
        pairs = len(run.replay_goals(*designs[case], hits))
        check(all(type(row[key]) is int for key in ("depth", "exit_code", "witnesses", "replay"))
              and isinstance(row["hits"], dict) and all(type(t) is int for t in row["hits"].values())
              and row["passed"] is True and "error" not in row and row["expected"] == status
              and row["exit_code"] == (2 if reject else run.RC[status])
              and row["hits"] == hits and row["witnesses"] == len(hits) and row["replay"] == pairs,
              f"incomplete result for {case} d{depth} {backend}")
        totals["rejections" if reject else "bounded"] += 1
        totals["witnesses"] += len(hits)
        totals["replay_pairs"] += pairs
    check(not inventory and data["tests"] == len(rows) and data["failures"] == 0 and
          data["witnesses"] == totals["witnesses"] and data["replay_pairs"] == totals["replay_pairs"],
          "inconsistent totals")
    if name == "properties":
        check(data["late_fork_results"] == run.late_results(plan, expected), "incorrect count of late fork results")
    if name in run.COUNT_REJECTIONS:
        check(type(data["bounded_tests"]) is int and type(data["rejection_tests"]) is int
              and data["bounded_tests"] == totals["bounded"] and data["rejection_tests"] == totals["rejections"],
              "incorrect rejection count")
    return dict(totals)


# Keep the summary-only entry point for callers with archived results.
verify_hierarchy = hierarchy.verify_summary


def verify(name, path):
    if name in ("hierarchy", "hierarchy-both"):
        return hierarchy.audit(path, both=name == "hierarchy-both")
    if name == "budget":
        return budget.audit(path)
    if name == "machines":
        counts = audit_sweep.audit([path], 0, 8)["counts"]
        return dict(bounded=counts["tests"], witnesses=counts["witnesses"], replay_pairs=counts["replay_pairs"])
    data = json.loads((path / "summary.json").read_text(), object_pairs_hook=unique_keys)
    return verify_matrix(name, path, data)


def markdown(suites):
    lines = ["## Formal regression", "",
             "| Suite | Result | Bounded | Draft 0.3 | Rejections | Shell probes | Witnesses | Replay pairs |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for name, row in suites.items():
        counts = row.get("verified", {})
        status = "pass" if row["passed"] else "fail"
        values = [str(counts.get(k, "—")) for k in
                  ("bounded", "details", "rejections", "shell_probes", "witnesses", "replay_pairs")]
        lines.append("| " + " | ".join([name, status, *values]) + " |")
    note = ("Both CLIs report instance-qualified verdicts. Each witness is counted once."
            if "hierarchy-both" in suites else
            "Hierarchy results combine native verdicts with separate upstream shell evidence. "
            "The legacy InFormal CLI rejects hierarchical labels.")
    lines.extend(["", note, "",
                  "Draft 0.3 counts reports with search limits and reasons, outside the shared 0.2 verdicts."])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("out", "informal", "native", "sim"):
        parser.add_argument("--" + key, type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hierarchy-both", dest="legacy_shell", action="store_false",
                      help="require both CLIs to report hierarchical verdicts (default)")
    mode.add_argument("--hierarchy-shell", dest="legacy_shell", action="store_true",
                      help="check the legacy fork 97fcdeb rejection and separate shell evidence")
    parser.set_defaults(legacy_shell=False)
    options = parser.parse_args()
    binaries = dict(informal=options.informal, native=options.native, sim=options.sim)
    args = [arg for key, exe in binaries.items() for arg in ("--" + key, str(exe))]
    binaries["upstream"] = options.informal.resolve().with_name("informal")
    for key, exe in binaries.items():
        if not exe.is_file() or not os.access(exe, os.X_OK):
            parser.error(f"{key} requires an executable, got {exe}")
    if options.out.exists():
        parser.error(f"output already exists: {options.out}")
    options.out.mkdir(parents=True)
    suites = {}
    summary = dict(sha256={key: sweep.digest(exe) for key, exe in binaries.items()}, suites=suites)
    for name, (script, *flags) in SUITES.items():
        if name == "hierarchy-both" and options.legacy_shell:
            name, flags = "hierarchy", []
        path = options.out / name
        row = suites[name] = dict(passed=False)
        print(f"Running {name}", flush=True)
        try:
            command = [sys.executable, str(run.ROOT / script), *flags, *args, "--out", str(path)]
            row["exit_code"] = subprocess.run(command).returncode
            check(row["exit_code"] == 0, f"exit {row['exit_code']}")
            row["verified"] = verify(name, path)
            row["passed"] = True
        except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as exc:
            row["error"] = str(exc)
            print(f"{name} failed: {exc}", file=sys.stderr)
    summary["passed"] = all(row["passed"] for row in suites.values())
    report = markdown(suites)
    (options.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (options.out / "summary.md").write_text(report)
    print(report)
    return int(not summary["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
