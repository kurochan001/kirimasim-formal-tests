# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Verify hierarchical labels against two CLI verdicts (--both) or the legacy shell."""
import argparse
import json
import os
import subprocess
import sys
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
BOTH_SCOPE = "informal and native kirimasim-formal/1"
# The legacy fork's CLI has no verdict for these labels. Its shell evidence is checked separately.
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


def check_shell(path, flags, depth, hits, *, both):
    folder = path / "informal"
    check((folder / "design.sv").read_bytes() == run.source_for(TOP, flags).encode(), "wrong shell RTL")
    if not both:
        log = path / "informal.log"
        check(log.read_text().strip() == REJECTION[1] and not (folder / "report.json").exists(),
              f"informal behavior changed, inspect {log}")
    check_inventory((folder / "stdout.log").read_text(), flags, depth)
    raw = json.loads((folder / "raw.json").read_text(), object_pairs_hook=unique_keys)
    check_raw(raw, depth, hits)


def shell_traces(path, flags, hits):
    """The legacy CLI rejected the labels after the shell wrote the named VCDs."""
    for key, sample in hits.items():
        kind = "assert" if key in ASSERTS[TOP] else "cover"
        prop = dict(id=key, kind=kind, sample=sample, vcd=f"work/{TOP}.{key}.vcd")
        frames = run.witness(path / "informal", "informal", prop, TOP, flags)
        if kind == "assert":
            yield key, frames


def probe_shell(options, path, source, flags, depth, hits):
    log = path / "informal.log"
    with log.open("w") as stream:
        proc = subprocess.run([options.informal.resolve(), TOP, str(depth), path / "design.sv", path / "informal"],
                              stdout=stream, stderr=subprocess.STDOUT, timeout=45)
    check(proc.returncode == REJECTION[0], f"informal behavior changed, inspect {log}")
    check_shell(path, flags, depth, hits, both=False)
    replayed = 0
    for key, frames in shell_traces(path, flags, hits):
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
    results = {}
    if not options.both:
        results["shell"] = probe_shell(options, path, source, flags, depth, hits)
    for backend in run.BACKENDS if options.both else ("native",):
        row = dict(backend=backend, depth=depth, expected=status, hits=hits, replay=0)
        run.execute(options, path, TOP, flags, row)
        if backend == "informal":
            check_shell(path, flags, depth, hits, both=True)
        results[backend] = dict(cli_exit_code=row["exit_code"], status=status, hits=hits,
                                witnesses=row["witnesses"], replay_pairs=row["replay"])
    return results


def verify_summary(data, *, both=False):
    """Require exactly the selected contract, even when the other mode would pass."""
    def same(actual, expected):
        # JSON text distinguishes booleans from integers.
        return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)

    expected = {(case, d): reference(TOP, flags, d)
                for case, flags in CASES.items() for d in DEPTHS}
    probes = len(expected)
    fork = "informal" if both else "shell"
    totals = Counter(witnesses=0, replay_pairs=0)
    check(set(data) == {"scope", "probes", "errors", fork, "native", "results"}
          and data["scope"] == (BOTH_SCOPE if both else SCOPE)
          and type(data["errors"]) is int and data["errors"] == 0
          and type(data["probes"]) is int and data["probes"] == probes, "invalid hierarchy summary")
    for row in data["results"]:
        key = (row["case"], row["depth"])
        check(type(key[1]) is int and key in expected, f"duplicate or unexpected hierarchy result: {key}")
        status, hits = expected.pop(key)
        counts = dict(witnesses=len(hits), replay_pairs=sum(k in ASSERTS[TOP] for k in hits))
        cli = dict(cli_exit_code=run.RC[status], status=status, hits=hits, **counts)
        other = cli if both else dict(cli_exit_code=REJECTION[0], hits=hits, **counts)
        wanted = {"case": key[0], "depth": key[1], fork: other, "native": cli}
        check(same(row, wanted), f"incomplete hierarchy probe: {key}")
        totals.update(counts)
    check(not expected and all(same(data[part], totals) for part in (fork, "native")),
          "incomplete hierarchy results")
    paths = dict(bounded=2 * probes) if both else dict(bounded=probes, shell_probes=probes)
    return dict(**paths, **{k: 2 * n for k, n in totals.items()})


def audit(root, *, both=False):
    data = json.loads((root / "summary.json").read_text(), object_pairs_hook=unique_keys)
    totals = verify_summary(data, both=both)
    for case, flags in CASES.items():
        for depth in DEPTHS:
            path = root / f"{case}-d{depth}"
            status, hits = reference(TOP, flags, depth)
            try:
                check((path / "design.sv").read_text() == run.source_for(TOP, flags), "wrong design")
                check_shell(path, flags, depth, hits, both=both)
                if not both:
                    for key, frames in shell_traces(path, flags, hits):
                        run.audit_replay(path / key, TOP, flags, key, frames)
                for backend in run.BACKENDS if both else ("native",):
                    folder = path / backend
                    traces = run.inspect(folder, backend, TOP, flags, depth, status, hits)
                    for key, dest in run.replay_cases(folder, TOP, flags, traces):
                        run.audit_replay(dest, TOP, flags, key, traces[key])
            except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
                raise ValueError(f"{path}: {exc}") from exc
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--audit", type=Path, help="recheck a saved run without any executables")
    parser.add_argument("--both", action="store_true", help="require common reports from both CLIs")
    for name, env in (("informal", "INFORMAL"), ("native", "NATIVE"), ("sim", "KIRIMASIM")):
        parser.add_argument("--" + name, type=Path, default=os.getenv(env))
    options = parser.parse_args()
    if options.audit:
        try:
            print(json.dumps(audit(options.audit, both=options.both)))
        except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            print(f"hierarchy audit failed: {exc}", file=sys.stderr)
            return 1
        return 0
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
    for part in ("informal" if options.both else "shell", "native"):
        counts[part] = {k: sum(row[part][k] for row in rows if part in row)
                        for k in ("witnesses", "replay_pairs")}
    result = dict(scope=BOTH_SCOPE if options.both else SCOPE, **counts, results=rows)
    (options.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result["scope"], counts)
    return int(bool(counts["errors"]) or counts["probes"] != len(CASES) * len(DEPTHS))


if __name__ == "__main__":
    raise SystemExit(main())
