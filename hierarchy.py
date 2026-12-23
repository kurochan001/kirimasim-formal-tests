# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Check native verdicts for hierarchical labels, and the shell evidence apart from its unsupported CLI."""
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
DEPTHS = (2, 3, 5)
SCOPE = "native kirimasim-formal/1 and informal.shell/1"
# The fork's CLI has no verdict for these labels. Its shell evidence is checked separately.
REJECTION = (3, "error: expected simple explicit label: branches.left.ap_sample")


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


def probe_shell(options, path, source, flags, depth, hits):
    """The CLI rejects the labels after the shell has already written its own evidence."""
    folder = path / "informal"
    log = path / "informal.log"
    with log.open("w") as stream:
        proc = subprocess.run([options.informal.resolve(), TOP, str(depth), path / "design.sv", folder],
                              stdout=stream, stderr=subprocess.STDOUT, timeout=45)
    check((proc.returncode, log.read_text().strip()) == REJECTION
          and not (folder / "report.json").exists(), f"informal behavior changed, inspect {log}")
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
    return dict(cli_exit_code=proc.returncode, hits=hits, witnesses=len(hits), replay_pairs=replayed)


def probe(options, path, flags, depth):
    status, hits = reference(TOP, flags, depth)
    path.mkdir()
    source = run.source_for(TOP, flags)
    (path / "design.sv").write_text(source)
    shell = probe_shell(options, path, source, flags, depth, hits)
    # The native checker returns an ordinary shared report, with instance paths in the property IDs.
    row = dict(backend="native", depth=depth, expected=status, hits=hits, replay=0)
    run.execute(options, path, TOP, flags, row)
    native = dict(cli_exit_code=row["exit_code"], status=status, hits=hits,
                  witnesses=row["witnesses"], replay_pairs=row["replay"])
    return dict(shell=shell, native=native)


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
        for depth in DEPTHS:
            path = options.out / f"{key}-d{depth}"
            try:
                row = probe(options, path, flags, depth)
            except Exception as exc:
                print(path, exc)
                row = dict(error=str(exc))
            rows.append(dict(case=key, depth=depth, **row))
    counts = dict(probes=len(rows), errors=sum("error" in row for row in rows))
    for part in ("shell", "native"):
        counts[part] = {k: sum(row[part][k] for row in rows if part in row)
                        for k in ("witnesses", "replay_pairs")}
    result = dict(scope=SCOPE, **counts, results=rows)
    (options.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Native verdicts and upstream shell evidence. No informal CLI verdicts.", counts)
    return int(bool(counts["errors"]) or counts["probes"] != len(CASES) * len(DEPTHS))


if __name__ == "__main__":
    raise SystemExit(main())
