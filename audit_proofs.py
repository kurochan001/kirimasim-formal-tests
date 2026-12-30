# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Validate a partition of IC3 cover archives, optionally checking the certificates again."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import induction
import machines
import proof_sweep
import run
import sweep
from evidence import check, unique_keys


def decode(data):
    return json.loads(data, object_pairs_hook=unique_keys)


def verify_bundle(bundle, index, row, scratch, checker):
    spec, _ = sweep.designs(index)
    top = proof_sweep.TOP
    shortest = sweep.shortest_paths(spec)[1]
    check(len(set(bundle.namelist())) == len(bundle.namelist()), "duplicate archive entry")
    check(bundle.read("design.sv").decode() == run.source_for(top, spec), "wrong RTL")
    check(bundle.read("run.tcl").decode() == proof_sweep.SCRIPT, "wrong proof script")
    raw = decode(bundle.read("raw.json"))
    log = bundle.read("shell.log").decode().splitlines()
    depths, required = proof_sweep.check_cover_report(raw, log, shortest)
    (scratch / "cert").mkdir()
    (scratch / "work").mkdir()
    expected = []
    # Only write specific, locally constructed names to the temporary directory.
    # The original absolute model path is an identifier, never an input path.
    for stem, proof in sorted(required.items()):
        name = stem + ".cert.json"
        data = decode(bundle.read("cert/" + name))
        check(Path(data["model"]).parts[-3:] == (f"table-{index:05d}", "work", stem), "wrong model")
        method, verdict, tool, suffix = (("invariant", "safe", "certifaiger", ".cert.aig")
                                         if proof else ("trace", "unsafe", "aigsim", ".trace"))
        check(data["engine"] == induction.IC3 and data["checker"] == tool and "k" not in data
              and data["evidence"] == method and data["verdict"] == verdict
              and data["file"] == stem + suffix and data["bit_level_model"] == stem + ".model.aig"
              and type(data["informal_certificate"]) is int and data["informal_certificate"] == 1,
              "wrong certificate metadata")
        check(bundle.getinfo("work/" + stem).file_size > 0, "missing BTOR2 model")
        for item in (name, stem + suffix, stem + ".model.aig"):
            content = bundle.read("cert/" + item)
            check(content, "empty certificate or model")
            (scratch / "cert" / item).write_bytes(content)
        expected.append(dict(model=data["model"], engine=induction.IC3, verdict=verdict,
                             evidence=method, result="valid", detail=""))
    check(decode(bundle.read("checked.json")) == expected, "unconfirmed archived verdict")
    for key in depths:
        member = f"work/{top}.{key}.vcd"
        (scratch / member).write_bytes(bundle.read(member))
    samples = proof_sweep.check_traces(scratch, spec, shortest, depths)
    record = dict(index=index, table=f"{spec.table:04x}", depths=depths, rtl_samples=samples,
                  sha256=row["sha256"])
    check(json.dumps(row, sort_keys=True) == json.dumps(record, sort_keys=True), "wrong cover record")
    if checker:
        induction.external_check(scratch, expected, *checker)
    return Counter(tables=1, covered=len(shortest), unreachable=4 - len(shortest),
                   longer_than_shortest=sum(depths[k] > t for k, t in shortest.items()),
                   different_lengths=sum(samples[k] != n for k, n in depths.items()))


def audit(paths, start, stop, checker=None):
    check(0 <= start < stop <= sweep.COUNT, "invalid audit range")
    shards = [(p, induction.load(p / "summary.json")) for p in paths]
    index, builds = start, None
    total = Counter()
    for path, meta in sorted(shards, key=lambda item: item[1]["start"]):
        first, last, limit = (meta[k] for k in ("start", "next_index", "stop"))
        check(all(type(n) is int for n in (first, last, limit)) and first == index
              and first < last <= limit <= sweep.COUNT, f"expected range starting at {index}")
        check(meta["schema"] == "kirimasim-formal-tests/ic3-covers/1" and meta["engine"] == induction.IC3
              and meta["status"] == ("complete" if last == limit else "partial"), "unsettled IC3 results")
        current = (meta["sources"], meta["programs_sha256"])
        # The first IC3 sweeps predate burst_model.py.
        sources = set(proof_sweep.SOURCES)
        check(set(current[0]) in (sources, sources - {"burst_model.py"})
              and set(current[1]) == {"informal", "shell", "driver", *induction.TOOLS}
              and all(re.fullmatch("[a-f0-9]{64}", h) for group in current for h in group.values())
              and current[1]["driver"] in (induction.DRIVER_SHA256, induction.LEGACY_DRIVER_SHA256),
              "wrong fingerprint inventory")
        check(builds is None or builds == current, "mixed builds")
        builds = current
        counts = Counter()
        with (path / "results.jsonl").open() as stream:
            for line in stream:
                check(index < last, f"extra record at {index}")
                row = decode(line)
                archive = path / "certificates" / f"{index:05d}.zip"
                check(row["index"] == index and sweep.digest(archive) == row["sha256"],
                      f"wrong archive or index at {index}")
                try:
                    with ZipFile(archive) as bundle, tempfile.TemporaryDirectory() as tmp:
                        counts.update(verify_bundle(bundle, index, row, Path(tmp), checker))
                except (OSError, ValueError, KeyError, TypeError, IndexError, BadZipFile,
                        subprocess.SubprocessError) as exc:
                    raise ValueError(f"{archive}: {exc}") from exc
                index += 1
        check(index == last and json.dumps(meta["counts"], sort_keys=True) == json.dumps(counts, sort_keys=True),
              f"incomplete or inconsistent records in {path}")
        total.update(counts)
    check(index == stop, f"expected endpoint {stop}, got {index}")
    return dict(start=start, stop=stop, rechecked=checker is not None, counts=dict(total))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=sweep.COUNT)
    parser.add_argument("--recheck", action="store_true", help="run external proof and trace checkers again")
    parser.add_argument("--driver", type=Path, default=os.getenv("CERT_CHECK"))
    parser.add_argument("--proof-tools", type=Path, default=os.getenv("PROOF_TOOLS"))
    args = parser.parse_args()
    checker = None
    if args.recheck:
        if not args.driver or not args.driver.is_file() or sweep.digest(args.driver) != induction.DRIVER_SHA256:
            parser.error("need the pinned certificate driver")
        if not args.proof_tools:
            parser.error("need --proof-tools or PROOF_TOOLS")
        tools = {k: (args.proof_tools / v).resolve() for k, v in induction.TOOLS.items()}
        if not all(p.is_file() and os.access(p, os.X_OK) for p in tools.values()):
            parser.error("incomplete proof tools")
        checker = args.driver.resolve(), tools
    try:
        print(json.dumps(audit(args.paths, args.start, args.stop, checker)))
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        print(f"audit failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
