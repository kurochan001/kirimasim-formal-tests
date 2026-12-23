# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check the draft 0.3 search limits, reasons and checked samples of the native checker.

A report that stops early still makes claims. Each witness, each checked sample and the
overall verdict must agree with the reference model, whatever the machine had time for.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import pigeon_model
import run
from evidence import check, native_signals, unique_keys
from oracle import COVERS, INPUTS, assertions, assumptions, first_illegal, reference

SCOPE = "kirimasim-formal/1 with draft 0.3 details"
DEFAULT_QUERY_MS = 3000
LAST_LIMIT = 2**31 - 1
# Parsing and writing the report are outside the budget.
GRACE_SECONDS = 15
SUITES = ("extended", "fifo", "bus", "burst", "reset", "bounds", "prefix", "vectors")
LEGACY_KEYS = {"schema", "backend", "top", "depth", "assumptions", "properties", "status"}


class Job(NamedTuple):
    mode: str
    suite: str
    case: str
    depth: int
    top: str
    flags: tuple
    backend: str
    query_ms: int | None
    total_s: int | None

    @property
    def folder(self):
        return Path(self.mode, self.suite, f"{self.case}-d{self.depth}")

    @property
    def arguments(self):
        args = ["--details"] if self.mode == "complete" else []
        for name, value in (("--query-timeout-ms", self.query_ms), ("--total-timeout-s", self.total_s)):
            if value is not None:
                args += [name, str(value)]
        return args


def plan():
    """Finish every search, then interrupt easy, long and deliberately hard ones."""
    jobs = []
    for mode, suites, query_ms, total_s in (
            ("complete", SUITES, 30000, None), ("short-query", SUITES, 1, None),
            ("short-total", ("bounds",), DEFAULT_QUERY_MS, 1)):
        for suite in suites:
            jobs += [Job(mode, suite, *row, "native", query_ms, total_s) for row in run.matrix(suite)]
    for mode, backend, query_ms, total_s in (
            ("hard-query", "native", 500, None), ("hard-total", "native", 20000, 2),
            ("hard-fixed", "informal", None, None)):
        jobs += [Job(mode, "pigeons", case, 5, top, flags, backend, query_ms, total_s)
                 for case, (top, flags) in pigeon_model.CASES.items()]
    return jobs


def option_cases():
    """The draft accepts one positive integer per limit and rejects everything else."""
    query, total = "--query-timeout-ms", "--total-timeout-s"
    accepted = [
        ((), None),
        (("--details",), (DEFAULT_QUERY_MS, None)),
        ((query, "1000"), (1000, None)),
        ((total + "=30",), (DEFAULT_QUERY_MS, 30)),
        ((total, str(LAST_LIMIT), query + f"={LAST_LIMIT}"), (LAST_LIMIT, LAST_LIMIT)),
    ]
    rejected = [("--details", "--details")]
    for option in (query, total):
        rejected += [(option,), (option + "=",), (option, "5", option, "5"), (option, "5", option + "=6")]
        rejected += [(option, value) for value in
                     ("0", "-1", "+2", "1.5", "1e3", "1ms", "0x10", str(LAST_LIMIT + 1))]
    return accepted, rejected


def read(folder):
    return json.loads((folder / "report.json").read_text(), object_pairs_hook=unique_keys)


def check_budget(report, query_ms, total_s):
    budget = report["budget"]
    # JSON text also separates true from 1, unlike Python equality.
    check(json.dumps(budget, sort_keys=True) ==
          json.dumps(dict(query_timeout_ms=query_ms, total_timeout_s=total_s), sort_keys=True),
          f"wrong effective budget: {budget}")
    versions = report["versions"]
    check(set(versions) == {"native", "slang", "slang_revision", "z3"}
          and all(isinstance(value, str) and value for value in versions.values()), "incomplete versions")


def inspect(folder, job):
    """Accept any stopping point, but no claim beyond the samples that were really clear."""
    top, flags, depth = job.top, job.flags, job.depth
    _, first = reference_for(job)
    report = read(folder)
    check(type(report["depth"]) is int and (report["schema"], report["backend"], report["top"], report["depth"])
          == ("kirimasim-formal/1", "native", top, depth), "report header")
    check(sorted(report["assumptions"]) == sorted(assumptions(flags)), "assumption inventory")
    check_budget(report, job.query_ms, job.total_s)
    signals = report["signals"]
    native_signals(top, signals)
    check(all(meta.get("kind") == ("input" if name in INPUTS[top] else "state")
              for name, meta in signals.items()), "wrong signal kind")

    limits = {"query_timeout"} | ({"total_timeout"} if job.total_s is not None else set())
    illegal = first_illegal(flags)
    conflict = illegal is not None and illegal < depth
    stopped = report.get("stop_reason")
    check(stopped is None or stopped in limits, f"unexplained stop_reason: {stopped}")
    if "first_illegal" in report:
        check(conflict and type(report["first_illegal"]) is int and report["first_illegal"] == illegal
              and stopped is None, "wrong first_illegal")
    else:
        check(stopped is not None or not conflict, "missed the assumption conflict")

    goals = assertions(top, flags)
    props = report["properties"]
    check(sorted(p["id"] for p in props) == sorted((*goals, *COVERS[top])), "property inventory")
    traces, open_goals = {}, {}
    for p in props:
        key, seen, reason = p["id"], p["checked_samples"], p["reason"]
        cover = key in COVERS[top]
        check(p["kind"] == ("cover" if cover else "assert"), f"property kind for {key}")
        check(type(seen) is int and 0 <= seen <= (illegal if conflict else depth),
              f"impossible checked_samples for {key}")
        if p["status"] == ("COVERED" if cover else "FAILED"):
            check(type(p["sample"]) is int and p["sample"] == first.get(key) and seen == p["sample"] + 1
                  and reason == "witness", f"wrong sample or reason for {key}")
            check(all(isinstance(row, dict) and row.keys() == signals.keys() for row in p["trace"]),
                  f"incomplete trace for {key}")
            traces[key] = run.witness(folder, "native", p, top, flags, signals)
            continue
        check(not {"sample", "trace", "vcd"}.intersection(p), f"unexpected evidence for {key}")
        check(seen <= first.get(key, depth), f"{key} claims sample {first.get(key)} was clear")
        if seen == depth:
            check((p["status"], reason) == ("NOT_REACHED" if cover else "BOUNDED_SAFE", "bound_exhausted"),
                  f"wrong completed result for {key}")
            continue
        check(p["status"] == "INCONCLUSIVE", f"{key} is settled after only {seen} samples")
        if reason == "inconsistent":
            check("first_illegal" in report and seen == illegal, f"{key} stopped before the conflict")
        else:
            check(reason in limits, f"unexplained reason for {key}: {reason}")
            open_goals[key] = reason, seen

    failed = any(key in traces for key in goals)
    open_search = stopped is not None or open_goals or any(key not in traces for key in COVERS[top])
    status = ("INCONSISTENT" if "first_illegal" in report else "FAILED" if failed
              else "INCONCLUSIVE" if open_search else "BOUNDED_SAFE" if goals else "COVERED")
    check(report["status"] == status, f"verdict {report['status']} does not follow from the properties")
    return status, traces, open_goals, stopped


def reference_for(job, cache={}):
    key = job.top, job.flags, job.depth
    if key not in cache:
        cache[key] = reference(*key)
    return cache[key]


def examine(root, job, code, seconds):
    """Recheck one saved job. Return its status, traces and number of open goals."""
    parent = root / job.folder
    folder = parent / job.backend
    expected, first = reference_for(job)
    check((parent / "design.sv").read_text() == run.source_for(job.top, job.flags), "wrong design")
    hard = job.mode.startswith("hard-")
    if hard and expected == "BOUNDED_SAFE":
        expected = "INCONCLUSIVE"
    if job.backend == "informal":
        # This CLI has a fixed budget and no reasons, but keeps the same evidence.
        traces = run.inspect(folder, "informal", job.top, job.flags, job.depth, expected, first, {"ap_fit"})
        check(code == run.RC[expected], f"exit {code}, expected {run.RC[expected]}")
        return expected, traces, 1
    status, traces, open_goals, stopped = inspect(folder, job)
    check(code == run.RC[status], f"exit {code} for {status}")
    if job.mode == "complete":
        check(status == expected and traces.keys() == first.keys() and not open_goals and stopped is None,
              f"incomplete search, expected {expected}, got {status}")
    if hard:
        reason = job.mode.replace("hard-", "") + "_timeout"
        check(status == expected and traces.keys() == first.keys(), "lost evidence found before the hard query")
        check(open_goals.get("ap_fit") == (reason, pigeon_model.HARD_SAMPLE), f"ap_fit did not end by {reason}")
        if reason == "query_timeout":
            check(open_goals.keys() == {"ap_fit"} and stopped is None, "one slow query stopped other goals")
        else:
            check(stopped == reason, "missing stop_reason")
        limit = job.total_s if reason == "total_timeout" else job.query_ms / 1000
        check(0.9 * limit <= seconds <= limit + GRACE_SECONDS, f"{reason} after {seconds:.2f} s, limit {limit} s")
    return status, traces, len(open_goals)


def replays(job, root, traces):
    parent = root / job.folder / job.backend
    return [(key, dest) for key, dest in run.replay_cases(parent, job.top, job.flags, traces)
            if job.mode.startswith("hard-")]


def execute(options, job):
    parent = options.out / job.folder
    parent.mkdir(parents=True)
    source = run.source_for(job.top, job.flags)
    (parent / "design.sv").write_text(source)
    row = dict(mode=job.mode, suite=job.suite, case=job.case, depth=job.depth, backend=job.backend,
               passed=False)
    try:
        with (parent / f"{job.backend}.log").open("w") as log:
            started = time.monotonic()
            proc = subprocess.run([getattr(options, job.backend).resolve(), job.top, str(job.depth),
                                   parent / "design.sv", parent / job.backend, *job.arguments],
                                  stdout=log, stderr=subprocess.STDOUT, timeout=120)
            row["seconds"] = round(time.monotonic() - started, 3)
        row["exit_code"] = proc.returncode
        status, traces, unresolved = examine(options.out, job, proc.returncode, row["seconds"])
        for key, dest in replays(job, options.out, traces):
            run.replay(options.sim.resolve(), dest, source, job.top, traces[key], key, job.flags)
        row.update(status=status, witnesses=len(traces), unresolved=unresolved, passed=True)
    except Exception as exc:
        row["error"] = str(exc)
        print(job.folder, job.backend, exc, file=sys.stderr)
    return row


def check_option(folder, log, code, arguments, budget):
    """Rejected options must not leave a result directory that looks like a run."""
    if budget is False:
        check(code == 2 and not folder.exists() and log.startswith("invalid or unsupported:"),
              f"accepted {arguments}: exit {code}")
        return
    report = read(folder)
    status, first = reference("irq", (), 2)
    check(code == run.RC[status], f"exit {code} for {arguments}")
    run.inspect(folder, "native", "irq", (), 2, status, first)
    if budget is None:
        check(set(report) == LEGACY_KEYS and
              not any({"reason", "checked_samples"}.intersection(p) for p in report["properties"]),
              "default output changed")
    else:
        check_budget(report, *budget)


def option_plan():
    accepted, rejected = option_cases()
    return [*accepted, *((arguments, False) for arguments in rejected)]


def check_options(options):
    root = options.out / "options"
    root.mkdir()
    source = root / "design.sv"
    source.write_text(run.source_for("irq", ()))
    rows = []
    for index, (arguments, budget) in enumerate(option_plan()):
        folder = root / f"{index:02}"
        row = dict(arguments=list(arguments), passed=False)
        try:
            proc = subprocess.run([options.native.resolve(), "irq", "2", source, folder, *arguments],
                                  capture_output=True, text=True, timeout=30)
            (root / f"{index:02}.log").write_text(proc.stderr)
            row["exit_code"] = proc.returncode
            check_option(folder, proc.stderr, proc.returncode, arguments, budget)
            row["passed"] = True
        except Exception as exc:
            row["error"] = str(exc)
            print("options", arguments, exc, file=sys.stderr)
        rows.append(row)
    return rows


def totals(rows, options):
    """Counts that depend on the machine are kept apart from the fixed inventory."""
    fixed = [row for row in rows if not row["mode"].startswith("short-")]
    accepted = len(option_cases()[0])
    return dict(details=len(rows) + accepted, rejections=len(options) - accepted,
                witnesses=sum(row["witnesses"] for row in fixed),
                replay_pairs=sum(row["mode"].startswith("hard-") and row["status"] == "FAILED" for row in rows))


def audit(path):
    """Recompute every expectation from the saved files without running a tool."""
    data = json.loads((path / "summary.json").read_text(), object_pairs_hook=unique_keys)
    jobs, choices = plan(), option_plan()
    rows, options = data["results"], data["options"]
    check(data["scope"] == SCOPE and type(data["failures"]) is int and data["failures"] == 0, "failed budget suite")
    check(len(rows) == len(jobs) and len(options) == len(choices), "missing or extra results")
    for job, row in zip(jobs, rows):
        try:
            check(all(row[key] == getattr(job, key) for key in ("mode", "suite", "case", "depth", "backend")),
                  "results out of order")
            check(row["passed"] is True and "error" not in row and type(row["exit_code"]) is int
                  and type(row["seconds"]) is float, "incomplete result")
            status, traces, unresolved = examine(path, job, row["exit_code"], row["seconds"])
            check((row["status"], row["witnesses"], row["unresolved"]) == (status, len(traces), unresolved),
                  "summary differs from the report")
            for key, dest in replays(job, path, traces):
                run.audit_replay(dest, job.top, job.flags, key, traces[key])
        except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            raise ValueError(f"{job.folder}: {exc}") from exc
    for index, ((arguments, budget), row) in enumerate(zip(choices, options)):
        check(row["arguments"] == list(arguments) and row["passed"] is True and "error" not in row,
              f"incomplete option check {index}")
        folder = path / "options" / f"{index:02}"
        check_option(folder, folder.with_suffix(".log").read_text(), row["exit_code"], arguments, budget)
    counts = totals(rows, options)
    check(data["counts"] == counts, "inconsistent totals")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--out", type=Path, help="new directory for a run")
    where.add_argument("--audit", type=Path, metavar="DIR", help="recheck a saved run without the tools")
    for name, env in (("informal", "INFORMAL"), ("native", "NATIVE"), ("sim", "KIRIMASIM")):
        parser.add_argument("--" + name, type=Path, default=os.getenv(env))
    options = parser.parse_args()
    if options.audit:
        try:
            print(json.dumps(audit(options.audit)))
        except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            print(f"audit failed: {exc}", file=sys.stderr)
            return 1
        return 0
    for name in ("informal", "native", "sim"):
        exe = getattr(options, name)
        if not exe or not exe.is_file() or not os.access(exe, os.X_OK):
            parser.error(f"--{name} must be an executable")
    if options.out.exists():
        parser.error(f"output already exists: {options.out}")
    options.out.mkdir(parents=True)
    jobs = plan()
    # The hard jobs measure elapsed time, so they start after the others have finished.
    rows = []
    for hard, workers in ((False, 4), (True, 2)):
        with ThreadPoolExecutor(min(workers, os.cpu_count() or 1)) as pool:
            rows += pool.map(lambda job: execute(options, job),
                             [job for job in jobs if job.mode.startswith("hard-") == hard])
    choices = check_options(options)
    failures = sum(not row["passed"] for row in rows + choices)
    result = dict(scope=SCOPE, failures=failures, counts=totals(rows, choices) if not failures else None,
                  results=rows, options=choices)
    (options.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    for mode in dict.fromkeys(row["mode"] for row in rows):
        group = [row for row in rows if row["mode"] == mode]
        print(f"{mode:<12} {len(group):>3} runs, {sum(row.get('unresolved', 0) for row in group)} open goals,",
              dict(Counter(row.get("status", "error") for row in group)))
    print(f"{len(rows) + len(choices) - failures}/{len(rows) + len(choices)} budget checks passed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
