# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check each reachable state by trace and each unreachable state by a certified IC3 invariant."""
import argparse
import json
import re
import shutil
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import induction
import machines
import run
import sweep
from evidence import check


TOP = "split_fsm"
GOALS = " ".join(f"{TOP}.{key}" for key in machines.GOALS)
SCRIPT = f"""analyze -sv12 design.sv
elaborate -top {TOP} -disable_auto_bbox
clock clk
reset -none
set_engines {induction.IC3}
set_prove_cache off
puts "KF_ALL [get_property_list]"
puts "KF_LEGAL [check_assumptions -depth {sweep.DEPTH - 1}]"
prove -property {{{GOALS}}} -time_limit 3s -total_time_limit 20s
report -detail
"""
SOURCES = ("proof_sweep.py", "induction.py", "sweep.py", "machines.py", "run.py", "evidence.py",
           "oracle.py", "fifo_model.py", "lite_model.py")


def check_cover_report(raw, log, shortest):
    """The shell can produce a longer witness than the BFS minimum."""
    names = (*run.ASSERTS[TOP], *machines.GOALS)
    labels = [line.split()[1:] for line in log if line.startswith("KF_ALL ")]
    inventory = sorted(f"{TOP}.{k}" for k in ("as_initial_reset", *names))
    check(len(labels) == 1 and sorted(labels[0]) == inventory, "wrong shell inventory")
    check([line for line in log if line.startswith("KF_LEGAL ")] == [f"KF_LEGAL {sweep.DEPTH - 1}"],
          "wrong assumption horizon")
    check(raw["schema"] == "informal.shell/1" and raw["top"] == TOP, "wrong shell report")
    props = {p["name"]: p for p in raw["properties"]}
    check(len(props) == len(raw["properties"]) and set(props) == {f"{TOP}.{k}" for k in names},
          "wrong property inventory")
    depths, certificates = {}, {}
    for index, key in enumerate(names, 1):
        name = f"{TOP}.{key}"
        prop = props[name]
        if key in run.ASSERTS[TOP]:
            check(prop["kind"] == "assert" and prop["status"] == "unprocessed",
                  f"unexpected assertion verdict for {name}")
            continue
        proof = key not in shortest
        expected = "unreachable" if proof else "covered"
        check((prop["kind"], prop["engine"], prop["status"]) == ("cover", induction.IC3, expected),
              f"wrong cover verdict for {name}")
        if proof:
            check("depth" not in prop, f"unexpected depth for {name}")
        else:
            check(type(prop["depth"]) is int and prop["depth"] >= shortest[key], f"impossible depth for {name}")
            depths[key] = prop["depth"]
        stem = f"prop_{index}.btor2"
        certificates[stem] = proof
        suffix = ".cert.aig (invariant, for certifaiger)" if proof else ".trace (trace, for aigsim)"
        prefix = f"informal: {name}: certificate: "
        check([s for s in log if s.startswith(prefix)] == [prefix + stem + suffix],
              f"wrong certificate binding for {name}")
    expected = Counter(total=len(names), unprocessed=len(run.ASSERTS[TOP]), covered=len(shortest),
                       unreachable=len(machines.GOALS) - len(shortest))
    check(all(raw["summary"].get(k) == n for k, n in expected.items()) and
          all(type(v) is int and v == expected[k] for k, v in raw["summary"].items()), "wrong shell totals")
    return depths, certificates


def check_traces(path, spec, shortest, actual):
    # IC3's bit-level witness and the separately generated RTL waveform
    # may reach the same goal by different paths. Check each length.
    samples = {}
    for i, key in enumerate(machines.GOALS, 3):
        if key not in actual:
            continue
        trace = (path / f"cert/prop_{i}.btor2.trace").read_text().splitlines()
        check(trace[:2] == ["1", "b0"] and trace[-1:] == ["."] and len(trace[3:-1]) == actual[key] + 1,
              f"wrong bit-level trace depth for {key}")
        file = f"work/{TOP}.{key}.vcd"
        header = (path / file).read_text().splitlines()[0]
        match = re.fullmatch(rf"\$comment informal trace of {TOP}\.{key}: ([0-9]+) cycles \$end", header)
        check(match is not None, f"wrong waveform identity for {key}")
        depth = int(match[1]) - 1
        check(shortest[key] <= depth <= actual[key], f"unexpected RTL depth for {key}")
        prop = dict(id=key, kind="cover", sample=depth, vcd=file)
        run.witness(path, "informal", prop, TOP, spec)
        samples[key] = depth
    return samples


def exercise(index, path, options, tools):
    spec, _ = sweep.designs(index)
    status, shortest = sweep.shortest_paths(spec)
    check(run.reference(TOP, spec, sweep.DEPTH) == (status, shortest), "inconsistent reference")
    (path / "design.sv").write_text(run.source_for(TOP, spec))
    (path / "run.tcl").write_text(SCRIPT)
    with (path / "shell.log").open("w") as stream:
        subprocess.run([options.shell, "shell", "run.tcl", "--report-json", "raw.json",
                        "--workdir", "work", "--certificate", "cert"],
                       cwd=path, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=45)
    raw = induction.load(path / "raw.json")
    actual, required = check_cover_report(raw, (path / "shell.log").read_text().splitlines(), shortest)
    samples = check_traces(path, spec, shortest, actual)
    expected = induction.check_certificates(path, required, induction.IC3)
    induction.external_check(path, expected, options.driver, tools)
    return dict(index=index, table=f"{spec.table:04x}", depths=actual, rtl_samples=samples)


def archive(path, output):
    """One compressed file per table, retaining the actual proof inputs and results."""
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=3) as bundle:
        for p in sorted(path.rglob("*")):
            if p.is_file() and p.suffix != ".fst":
                bundle.write(p, p.relative_to(path))
    return sweep.digest(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    induction.add_proof_options(parser)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=8, help="exclusive upper index, maximum 65536")
    parser.add_argument("--seconds", type=int, help="finish the current table before stopping")
    options = parser.parse_args()
    if not 0 <= options.start < options.stop <= sweep.COUNT:
        parser.error("invalid range")
    if options.seconds is not None and options.seconds < 1:
        parser.error("--seconds must be positive")
    tools, hashes = induction.prepare(parser, options)
    root = options.out
    root.mkdir(parents=True)
    bundles = root / "certificates"
    bundles.mkdir()
    counts = Counter(tables=0, covered=0, unreachable=0, longer_than_shortest=0, different_lengths=0)
    summary = dict(schema="kirimasim-formal-tests/ic3-covers/1", start=options.start, stop=options.stop,
                   engine=induction.IC3, programs_sha256=hashes,
                   sources={src: sweep.digest(run.ROOT / src) for src in SOURCES},
                   checker_sources=induction.source_revisions(options.proof_tools),
                   started_utc=datetime.now(timezone.utc).isoformat())
    started = time.monotonic()

    def save(status):
        summary.update(status=status, counts=dict(counts), next_index=options.start + counts["tables"],
                       elapsed_s=round(time.monotonic() - started, 2), updated_utc=datetime.now(timezone.utc).isoformat())
        tmp = root / "summary.tmp"
        tmp.write_text(json.dumps(summary, indent=2) + "\n")
        tmp.replace(root / "summary.json")

    save("running")
    case = root
    try:
        with (root / "results.jsonl").open("x") as log:
            for index in range(options.start, options.stop):
                if options.seconds and time.monotonic() - started >= options.seconds:
                    save("partial")
                    return 2
                case = root / f"table-{index:05d}"
                case.mkdir()
                row = exercise(index, case, options, tools)
                row["sha256"] = archive(case, bundles / f"{index:05d}.zip")
                log.write(json.dumps(row) + "\n")
                log.flush()
                shortest = sweep.shortest_paths(sweep.designs(index)[0])[1]
                counts["tables"] += 1
                counts["covered"] += len(shortest)
                counts["unreachable"] += len(machines.GOALS) - len(shortest)
                counts["longer_than_shortest"] += sum(n > shortest[k] for k, n in row["depths"].items())
                counts["different_lengths"] += sum(n != row["rtl_samples"][k] for k, n in row["depths"].items())
                save("running")
                shutil.rmtree(case)
    except Exception as exc:
        summary["error"] = str(exc)
        save("failed")
        print(case, exc)
        return 1
    except BaseException:
        save("interrupted")
        raise
    save("complete")
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
