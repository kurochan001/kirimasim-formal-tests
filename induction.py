# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Optional k-induction and IC3 experiments. Both public CLI verdicts stay bounded."""
import argparse
import json
import os
import subprocess
import sys
from itertools import product
from pathlib import Path

import run
from evidence import check, unique_keys, vcd_rows
from sweep import digest

TOP = "guard"
DEPTH = 6
KIND = "informal-kind"
IC3 = "informal-ic3"
EVIDENCE = {KIND: "k-induction", IC3: "invariant"}
DRIVER_SHA256 = "997fcfc76a0f5884ec7b7a65301023de9e28b8b39c61a79bbf3da216b9cf9145"
# Only recognize this digest in archive metadata. New executions require the current driver.
LEGACY_DRIVER_SHA256 = "cef20e2d3e408209a741c99d6afc4e87e5321c6b6ff76f56d514c707e4bb1b65"
TOOLS = {"CERTIFAIGER": "certifaiger/bin/certifaiger", "KISSAT": "kissat/build/kissat",
         "AIGSIM": "aiger/aigsim", "AIGSPLIT": "aiger/aigsplit", "AIGTOCNF": "aiger/aigtocnf"}


def shell_script(top, engine, depth):
    return f"""analyze -sv12 design.sv
elaborate -top {top} -disable_auto_bbox
clock clk
reset -none
set_engines {engine}
set_prove_cache off
puts "KF_ALL [get_property_list]"
puts "KF_LEGAL [check_assumptions -depth {depth - 1}]"
prove -all -time_limit 3s -total_time_limit 20s
report -detail
"""


def graph(mutant):
    """Check base, step and reachability separately with a four-state transition table."""
    # Index = 2*hi + lo. Each row lists successors for sel=0 and sel=1.
    table = ((0, 1), (0, 3 if mutant else 1), (3, 3), (3, 3))
    flags = ("ESCAPE",) if mutant else ()
    for q, r, sel in product(range(4), range(2), range(2)):
        dest = table[q][sel] if r else 0
        check(run.step(TOP, flags, 1, (r, sel), divmod(q, 2)) == divmod(dest, 2),
              f"transition mismatch at state {q}, rst_n={r}, sel={sel}")
    edges = [sorted({0, *row}) for row in table]
    # The mandatory first reset establishes state 00 at sample 1.
    base = [[0], edges[0]]
    reached = {0: 1}
    queue = [0]
    for q in queue:
        for dest in edges[q]:
            if dest not in reached:
                reached[dest] = reached[q] + 1
                queue.append(dest)
    safe = range(3)
    k1 = [[a, 3] for a in safe if 3 in edges[a]]
    k2 = [[a, b, 3] for a in safe for b in edges[a] if b in safe and 3 in edges[b]]
    return dict(base=base, reachable=sorted(reached), first_bad=reached.get(3),
                step1_failures=k1, step2_failures=k2,
                unreachable_step1_starts=[a for a, _ in k1 if a not in reached],
                high_bit_stays_clear=all(n < 2 for q in (0, 1) for n in edges[q]))


def load(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_keys)


def check_shell(path, mutant, engine):
    log = (path / "shell.log").read_text().splitlines()
    labels = [s.split()[1:] for s in log if s.startswith("KF_ALL ")]
    check(len(labels) == 1 and sorted(labels[0]) == ["guard.ap_safe", "guard.as_initial_reset"],
          "unexpected shell inventory")
    check([s for s in log if s.startswith("KF_LEGAL ")] == [f"KF_LEGAL {DEPTH - 1}"],
          "inconsistent assumption horizon")
    raw = load(path / "raw.json")
    check(raw["schema"] == "informal.shell/1" and raw["top"] == TOP and len(raw["properties"]) == 1,
          "unexpected shell report")
    prop = raw["properties"][0]
    status = "cex" if mutant else "proven"
    check((prop["kind"], prop["name"], prop["engine"], prop["status"]) ==
          ("assert", "guard.ap_safe", engine, status), "wrong shell result")
    counts = raw["summary"]
    check(counts["total"] == counts[status] == 1 and
          all(type(v) is int and v == int(k in ("total", status)) for k, v in counts.items()),
          "incorrect shell totals")
    if mutant:
        check(type(prop["depth"]) is int and prop["depth"] == 3, "wrong counterexample depth")
    else:
        check(prop["vacuity"] == "nonvacuous", "vacuous proof")
        rows = vcd_rows(path / "work/guard.ap_safe_precondition.vcd", TOP, 2, "ap_safe:precondition")
        check(rows[0]["rst_n"] == 0 and rows[1]["hi"] == rows[1]["lo"] == 0,
              "wrong reset in precondition trace")
    return status


def certificates(path, mutant, engine):
    required = {"prop_1.btor2": not mutant}
    if not mutant:
        required["prop_1.precondition.btor2"] = False
    return check_certificates(path, required, engine)


def check_certificates(path, required, engine):
    """Bind each result to the corresponding model and evidence in this fresh run."""
    directory = path / "cert"
    check(required and {p.name for p in directory.glob("*.cert.json")} == {s + ".cert.json" for s in required},
          "missing or extra certificates")
    expected = []
    for stem, proof in sorted(required.items()):
        verdict, evidence, checker, suffix = (("safe", EVIDENCE[engine], "certifaiger", ".cert.aig")
                                              if proof else ("unsafe", "trace", "aigsim", ".trace"))
        data = load(directory / (stem + ".cert.json"))
        model = (path / "work" / stem).resolve()
        check(model.is_file() and Path(data["model"]).resolve() == model, "wrong model path")
        check(type(data["informal_certificate"]) is int and data["informal_certificate"] == 1
              and data["engine"] == engine and data["verdict"] == verdict and data["evidence"] == evidence
              and data["checker"] == checker and data["file"] == stem + suffix
              and data["bit_level_model"] == stem + ".model.aig", "incorrect certificate metadata")
        if proof and engine == KIND:
            check(type(data["k"]) is int and data["k"] == 2, "unexpected induction depth")
        else:
            check("k" not in data, "unexpected k outside k-induction")
        for key in ("file", "bit_level_model"):
            item = directory / data[key]
            check(item.is_file() and item.stat().st_size > 0, f"missing {item.name}")
        expected.append(dict(model=data["model"], engine=engine, verdict=verdict, evidence=evidence,
                             result="valid", detail=""))
    return expected


def external_check(path, expected, driver, tools):
    kinds = ",".join(sorted({item["evidence"] for item in expected}))
    command = [sys.executable, "-I", driver, "cert", "--strict", "--timeout", "15",
               "--expect", kinds, "--report", "checked.json"]
    env = dict(os.environ, **{k: str(exe) for k, exe in tools.items()})
    with (path / "checker.log").open("w") as log:
        subprocess.run(command, cwd=path, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=90)
    check(load(path / "checked.json") == expected, "incomplete or unconfirmed external results")


def exercise(options, path, mutant, tools):
    path.mkdir()
    flags = ("ESCAPE",) if mutant else ()
    analysis = graph(mutant)
    status, hits = run.reference(TOP, flags, DEPTH)
    check(analysis["first_bad"] == hits.get("ap_safe") == (3 if mutant else None),
          "earliest reachable violation disagrees")
    check(analysis["base"] == [[0], [0, 1]] and analysis["unreachable_step1_starts"] == [2]
          and bool(analysis["step2_failures"]) == mutant
          and analysis["high_bit_stays_clear"] != mutant, "unexpected induction obligations")
    source = run.source_for(TOP, flags)
    (path / "design.sv").write_text(source)
    bounded = []
    for backend in run.BACKENDS:
        row = dict(backend=backend, depth=DEPTH, expected=status, hits=hits, replay=0)
        run.execute(options, path, TOP, flags, row)
        bounded.append(row)

    (path / "run.tcl").write_text(shell_script(TOP, options.engine, DEPTH))
    command = [options.shell, "shell", "run.tcl", "--report-json", "raw.json",
               "--workdir", "work", "--certificate", "cert"]
    with (path / "shell.log").open("w") as log:
        subprocess.run(command, cwd=path, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=45)
    result = check_shell(path, mutant, options.engine)
    expected = certificates(path, mutant, options.engine)
    external_check(path, expected, options.driver, tools)
    if mutant:
        prop = dict(id="ap_safe", kind="assert", sample=3, vcd="work/guard.ap_safe.vcd")
        frames = run.witness(path, "informal", prop, TOP, flags)
        run.replay(options.sim, path, source, TOP, frames, "ap_safe", flags)
    files = [path / name for name in ("design.sv", "run.tcl", "raw.json", "checked.json")]
    files += sorted((path / "cert").glob("*")) + sorted((path / "work").glob("*.btor2"))
    files += sorted((path / "work").glob("*.vcd"))
    return dict(bounded=bounded, graph=analysis, shell_result=result, confirmed=len(expected),
                induction_depth=2 if not mutant and options.engine == KIND else None,
                checked_evidence=[item["evidence"] for item in expected],
                sha256={str(p.relative_to(path)): digest(p) for p in files})


def source_revisions(root):
    """Record the checkers' source revisions when built by the documented helper."""
    revisions = {}
    for name in ("aiger", "certifaiger", "kissat"):
        folder = root / name
        if not (folder / ".git").exists():
            continue
        try:
            revisions[name] = subprocess.check_output(
                ["git", "-C", folder, "rev-parse", "HEAD"], text=True, timeout=10).strip()
        except (OSError, subprocess.SubprocessError):
            continue
    return revisions


def add_proof_options(parser):
    for key, env in (("informal", "INFORMAL"), ("proof-tools", "PROOF_TOOLS"), ("driver", "CERT_CHECK")):
        parser.add_argument("--" + key, type=Path, default=os.getenv(env), help=f"path or ${env}")
    parser.add_argument("--out", type=Path, required=True)


def prepare(parser, options):
    if not all((options.informal, options.proof_tools, options.driver)):
        parser.error("require informal, proof tools and certificate driver")
    options.shell = options.informal.resolve().with_name("informal")
    options.driver = options.driver.resolve()
    tools = {name: (options.proof_tools / rel).resolve() for name, rel in TOOLS.items()}
    programs = {key: getattr(options, key) for key in ("informal", "native", "sim", "shell")
                if hasattr(options, key)} | tools
    for exe in programs.values():
        if not exe.is_file() or not os.access(exe, os.X_OK):
            parser.error(f"missing executable {exe}")
    if not options.driver.is_file() or digest(options.driver) != DRIVER_SHA256:
        parser.error("require scripts/certificate_check.py from the pinned fork")
    if options.out.exists():
        parser.error(f"output already exists: {options.out}")
    return tools, {k: digest(p) for k, p in programs.items()} | {"driver": DRIVER_SHA256}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=tuple(EVIDENCE), default=KIND)
    add_proof_options(parser)
    parser.add_argument("--native", type=Path, default=os.getenv("NATIVE"))
    parser.add_argument("--sim", type=Path, default=os.getenv("KIRIMASIM"))
    options = parser.parse_args()
    if not options.native or not options.sim:
        parser.error("require native and simulator")
    options.sim = options.sim.resolve()
    tools, hashes = prepare(parser, options)
    options.out.mkdir(parents=True)
    report = dict(schema="kirimasim-formal-tests/induction/1", engine=options.engine,
                  top=TOP, property="ap_safe", assumptions=["as_initial_reset"], passed=False,
                  checker_sources=source_revisions(options.proof_tools),
                  programs_sha256=hashes)
    try:
        for case, mutant in (("control", False), ("escape", True)):
            report[case] = exercise(options, options.out / case, mutant, tools)
        report["passed"] = True
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)
        print(exc, file=sys.stderr)
    (options.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    if report["passed"]:
        proof = "k=2 proof" if options.engine == KIND else "IC3 invariant"
        print(f"4 bounded checks, 3 replay pairs, externally checked {proof} and 2 traces")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
