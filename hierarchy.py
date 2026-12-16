# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Probe the pinned shell's hierarchical labels separately from both unsupported CLIs."""
import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

import run
from evidence import check, unique_keys
from oracle import ASSERTS, COVERS, assumptions, reference

TOP = "branches"
CASES = {"ok": (), "left": ("LEFT_BAD",), "right": ("RIGHT_BAD",),
         "both": ("LEFT_BAD", "RIGHT_BAD")}
DIAGNOSTICS = {
    "informal": (3, "error: expected simple explicit label: branches.left.ap_sample"),
    "native": (2, "invalid or unsupported: unsupported module member: left"),
}


def check_inventory(log, flags, depth):
    """The same leaf name is intentionally present in two instances."""
    labels = {"KF_ASSERT": ASSERTS[TOP], "KF_COVER": COVERS[TOP], "KF_ASSUME": assumptions(flags)}
    labels["KF_ALL"] = [key for group in labels.values() for key in group]
    for tag, keys in labels.items():
        found = [line.split()[1:] for line in log.splitlines() if line.startswith(tag + " ")]
        expected = sorted(f"{TOP}.{key}" for key in keys)
        check(len(found) == 1 and sorted(found[0]) == expected, f"incorrect {tag} inventory")
    legal = [line for line in log.splitlines() if line.startswith("KF_LEGAL ")]
    check(legal == [f"KF_LEGAL {depth - 1}"], "incorrect hierarchy horizon")


def check_raw(raw, depth, hits):
    """Compare the shell data without manufacturing an adapter report."""
    check(raw["schema"] == "informal.shell/1" and raw["top"] == TOP, "wrong raw header")
    goals = {key: "assert" for key in ASSERTS[TOP]} | {key: "cover" for key in COVERS[TOP]}
    counts = Counter()
    for prop in raw["properties"]:
        name = prop["name"]
        check(name.startswith(TOP + "."), f"wrong property path: {name}")
        key = name[len(TOP) + 1:]
        kind = goals.pop(key, None)
        check(kind and kind == prop["kind"], f"unexpected or duplicate label: {name}")
        if key in hits:
            status = "cex" if kind == "assert" else "covered"
            sample = hits[key]
        elif kind == "assert":
            status, sample = "bounded_proven", depth - 1
        else:
            status, sample = "undetermined", None
        check(prop["status"] == status, f"incorrect result: {name}")
        if sample is None:
            check("depth" not in prop, f"unexpected depth: {name}")
        else:
            check(prop["engine"] == "informal-bmc" and type(prop["depth"]) is int
                  and prop["depth"] == sample, f"incorrect bound or witness: {name}")
        counts[status] += 1
    check(not goals, f"missing properties: {sorted(goals)}")
    counts["total"] = len(raw["properties"])
    check(all(type(raw["summary"].get(k)) is int and raw["summary"][k] == v for k, v in counts.items())
          and all(type(v) is int and v == counts[k] for k, v in raw["summary"].items()),
          "incorrect raw summary")


def probe(options, path, flags, depth):
    _, hits = reference(TOP, flags, depth)
    path.mkdir()
    sv = path / "design.sv"
    source = run.source_for(TOP, flags)
    sv.write_text(source)
    codes = {}
    for backend, (code, diagnostic) in DIAGNOSTICS.items():
        folder = path / backend
        log = path / f"{backend}.log"
        with log.open("w") as stream:
            proc = subprocess.run([getattr(options, backend).resolve(), TOP, str(depth), sv, folder],
                                  stdout=stream, stderr=subprocess.STDOUT, timeout=45)
        codes[backend] = proc.returncode
        check(proc.returncode == code and log.read_text().strip() == diagnostic
              and not (folder / "report.json").exists(), f"{backend} behavior changed, inspect {log}")

    folder = path / "informal"
    check_inventory((folder / "stdout.log").read_text(), flags, depth)
    raw = json.loads((folder / "raw.json").read_text(), object_pairs_hook=unique_keys)
    check_raw(raw, depth, hits)
    replayed = 0
    for key, sample in hits.items():
        kind = "assert" if key in ASSERTS[TOP] else "cover"
        prop = dict(id=key, kind=kind, sample=sample, vcd=f"work/{TOP}.{key}.vcd")
        frames = run.witness(folder, "informal", prop, TOP, flags)
        if kind == "assert":
            dest = path / key
            dest.mkdir()
            run.replay(options.sim.resolve(), dest, source, TOP, frames, key, flags)
            replayed += 1
    return dict(cli_exit_codes=codes, shell_hits=hits, witnesses=len(hits), replay_pairs=replayed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    for name, env in (("informal", "INFORMAL"), ("native", "NATIVE"), ("sim", "KIRIMASIM")):
        parser.add_argument("--" + name, type=Path, default=os.getenv(env))
    options = parser.parse_args()
    for name in ("informal", "native", "sim"):
        exe = getattr(options, name)
        if not exe or not exe.is_file() or not os.access(exe, os.X_OK):
            parser.error(f"--{name} must be an executable")
    if options.out.exists():
        parser.error(f"output already exists: {options.out}")
    options.out.mkdir(parents=True)
    rows = []
    for key, flags in CASES.items():
        for depth in (2, 3, 5):
            path = options.out / f"{key}-d{depth}"
            try:
                row = probe(options, path, flags, depth)
            except Exception as exc:
                print(path, exc)
                row = dict(error=str(exc))
            rows.append(dict(case=key, depth=depth, **row))
    totals = {k: sum(row.get(k, 0) for row in rows) for k in ("witnesses", "replay_pairs")}
    counts = dict(probes=len(rows), errors=sum("error" in row for row in rows), **totals)
    result = dict(scope="informal.shell/1 only", **counts, results=rows)
    (options.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Upstream shell only. No CLI verdicts.", counts)
    return int(bool(counts["errors"]) or counts["probes"] != 12)


if __name__ == "__main__":
    raise SystemExit(main())
