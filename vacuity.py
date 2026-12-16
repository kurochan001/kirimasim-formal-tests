# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check IC3 invariants, antecedent reachability and covers for the queue and bus controls."""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from types import SimpleNamespace

import induction
import run
from evidence import check, vcd_rows
from sweep import digest

DEPTH = 12
CASES = {name: spec for suite in ("fifo", "bus", "burst")
         for name, spec in run.MATRICES[suite][0].items() if name.endswith(("_ok", "_locked"))}


def triggers(top, flags, row):
    """Antecedents on the edge before the consequent of each non-overlapping implication."""
    r = SimpleNamespace(**row)
    if not r.rst_n:
        return {"ap_reset"}
    if top == "fifo_data":
        full = r.v0 if "ONE_SLOT" in flags else r.v2
        conditions = dict(count=True, valid=True, hold=not (r.pop and r.v0), data=r.pop and r.v0,
                          shift=r.pop and r.v1, keep=not r.pop, write=r.push and not full)
    elif top == "lite":
        due = r.have_a and r.have_w and ("DELAY2" not in flags or r.b2)
        conditions = dict(pair=True, bvalid=True, pending=True, rvalid=True, delay=True,
                          latch=r.w and not (r.bvalid or r.have_w), retain=r.have_w and not due,
                          write=due and r.mask, keep=not (due and r.mask),
                          snapshot=r.ar and not (r.pending or r.rvalid),
                          stable=r.pending or (r.rvalid and not r.rready))
    elif top == "burst":
        leave = r.rready and r.rlast
        take = r.ar and not r.queued
        conditions = dict(count=True, accept=take and (not r.rvalid or leave),
                          wait=r.rvalid and not r.rready, beat=r.rvalid and r.rready and not r.rlast,
                          enqueue=take and r.rvalid and not leave,
                          retain=r.queued and not leave, promote=r.queued and leave)
    else:
        raise ValueError(top)
    return {"ap_" + name for name, active in conditions.items() if active}


def vacuous_labels(top, flags):
    if "HOLD_RESET" in flags:
        return set(run.ASSERTS[top]) - {"ap_reset"}
    return {"ap_shift"} if top == "fifo_data" and "ONE_SLOT" in flags else set()


def inspect_report(top, flags, raw, log):
    assumptions = run.assumptions(flags)
    labels = (*run.ASSERTS[top], *run.COVERS[top])
    names = [f"{top}.{key}" for key in (*assumptions, *labels)]
    check([s.split()[1:] for s in log if s.startswith("KF_ALL ")] == [names], "wrong label order")
    check([s for s in log if s.startswith("KF_LEGAL ")] == [f"KF_LEGAL {DEPTH - 1}"],
          "inconsistent assumptions")
    props = {p["name"]: p for p in raw["properties"]}
    check(raw["schema"] == "informal.shell/1" and raw["top"] == top
          and len(props) == len(raw["properties"]) == len(labels)
          and set(props) == set(names[len(assumptions):]), "wrong property inventory")
    vacuous = vacuous_labels(top, flags)
    locked = "HOLD_RESET" in flags
    required, traces = {}, {}
    bindings = []

    def require(label, model, invariant):
        suffix = ".cert.aig (invariant, for certifaiger)" if invariant else ".trace (trace, for aigsim)"
        bindings.append(f"informal: {label}: certificate: {model}{suffix}")
        required[model] = invariant

    totals = Counter(total=len(labels))
    for i, label in enumerate(labels, len(assumptions)):
        name = names[i]
        prop = props[name]
        check(prop["engine"] == induction.IC3, f"wrong engine for {name}")
        if label in run.ASSERTS[top]:
            vacuity = "vacuous" if label in vacuous else "nonvacuous"
            check((prop["kind"], prop["status"], prop["vacuity"]) == ("assert", "proven", vacuity),
                  f"wrong proof or vacuity for {name}")
            require(name, f"prop_{i}.btor2", True)
            require(name + ":precondition", f"prop_{i}.precondition.btor2", label in vacuous)
            if label not in vacuous:
                traces[label] = None
        else:
            status = "unreachable" if locked else "covered"
            check((prop["kind"], prop["status"]) == ("cover", status), f"wrong cover for {name}")
            require(name, f"prop_{i}.btor2", locked)
            if not locked:
                check(type(prop["depth"]) is int and prop["depth"] >= 1, f"bad depth for {name}")
                traces[label] = prop["depth"]
        if label not in run.COVERS[top] or locked:
            check("depth" not in prop, f"unexpected depth for {name}")
        totals[prop["status"]] += 1
    check(sorted(s for s in log if s.startswith("informal: ") and ": certificate: " in s)
          == sorted(bindings), "wrong certificate binding")
    check(all(raw["summary"].get(k) == n for k, n in totals.items())
          and all(type(v) is int and v == totals[k] for k, v in raw["summary"].items()), "wrong totals")
    return required, traces


def check_waves(path, top, flags, traces):
    status, first = run.reference(top, flags, DEPTH)
    covered = {key for key, depth in traces.items() if depth is not None}
    check(status == ("INCONCLUSIVE" if "HOLD_RESET" in flags else "BOUNDED_SAFE")
          and covered == set(first), "reference disagrees on cover reachability")
    samples = {}
    for label, depth in traces.items():
        suffix = "_precondition" if depth is None else ""
        file = f"work/{top}.{label}{suffix}.vcd"
        header = (path / file).read_text().splitlines()[0]
        match = re.search(r": ([0-9]+) cycles \$end$", header)
        check(match is not None, f"missing waveform length for {label}")
        length = int(match[1])
        if depth is None:
            rows = vcd_rows(path / file, top, length, label + ":precondition")
            run.checked_frames(top, flags, rows, length)
            check(length >= 2 and label in triggers(top, flags, rows[-2]), f"false trigger for {label}")
            samples[label] = length - 2
        else:
            check(first[label] < length <= depth + 1, f"wrong RTL depth for {label}")
            run.witness(path, "informal", dict(id=label, kind="cover", sample=length - 1, vcd=file), top, flags)
            samples[label] = length - 1
    return samples


def exercise(path, top, flags, options, tools):
    path.mkdir()
    (path / "design.sv").write_text(run.source_for(top, flags))
    (path / "run.tcl").write_text(induction.shell_script(top, induction.IC3, DEPTH))
    command = [options.shell, "shell", "run.tcl", "--report-json", "raw.json",
               "--workdir", "work", "--certificate", "cert"]
    with (path / "shell.log").open("w") as log:
        subprocess.run(command, cwd=path, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=45)
    raw = induction.load(path / "raw.json")
    log = (path / "shell.log").read_text().splitlines()
    required, traces = inspect_report(top, flags, raw, log)
    expected = induction.check_certificates(path, required, induction.IC3)
    induction.external_check(path, expected, options.driver, tools)
    samples = check_waves(path, top, flags, traces)
    return dict(top=top, assertions=len(run.ASSERTS[top]), vacuous=sorted(vacuous_labels(top, flags)),
                covered=raw["summary"]["covered"], unreachable=raw["summary"]["unreachable"],
                rtl_samples=samples, invariants=sum(required.values()), traces=len(traces),
                sha256={str(p.relative_to(path)): digest(p) for p in sorted(path.rglob("*")) if p.is_file()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    induction.add_proof_options(parser)
    options = parser.parse_args()
    tools, hashes = induction.prepare(parser, options)
    options.out.mkdir(parents=True)
    report = dict(schema="kirimasim-formal-tests/vacuity/1", engine=induction.IC3, passed=False,
                  programs_sha256=hashes, checker_sources=induction.source_revisions(options.proof_tools),
                  results={})
    try:
        for name, (top, flags) in CASES.items():
            row = exercise(options.out / name, top, flags, options, tools)
            report["results"][name] = row
            print(name, row["assertions"], "assertions,", len(row["vacuous"]), "vacuous,",
                  row["invariants"], "invariants,", row["traces"], "traces", flush=True)
        report["passed"] = True
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        report["error"] = f"{name}: {exc}"
        print(report["error"], file=sys.stderr)
    (options.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
