# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Diagnose delayed fork results and check fixed-length rewrites on the same waveforms."""
import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import audit_results
import properties as pr
import run
from evidence import check
from induction import load
from properties import A, B, C, DEPTH
from property_model import ONE, decisions, delay, either, implies, inv, lead, span
from sweep import digest


def split(name):
    """Conjoin the assertions and take the union of cover hits across fixed-end branches."""
    if name in ("if_range", "first_match"):
        # A later first match is possible only when the earlier b was false.
        second = delay(delay(A, inv(B)), B) if name == "first_match" else delay(A, B, 2)
        return [(implies(seq, C), delay(seq, C, 0)) for seq in (delay(A, B), second)]
    parts = {
        "seq": (A, implies(ONE, lead(B, 1))),
        "seq_gap2": (either(A, B), implies(ONE, lead(either(B, C), 2))),
        "then_seq": (implies(A, B), implies(A, C, False)),
        "then_three": (implies(A, B), implies(A, C, False), implies(A, lead(B, 2))),
        "if_else": (implies(A, B), implies(inv(A), C, False)),
    }
    return [(piece, pr.goal(name)) for piece in parts[name]]


def differences(flags):
    """Classify each changed first observation by following the original attempts."""
    _, correct = pr.reference(flags, DEPTH)
    _, reported = pr.reference(run.view("informal", flags), DEPTH)
    check(reported.keys() <= correct.keys(), "unexpected fork event")
    for key, sample in sorted(correct.items()):
        if reported.get(key) == sample:
            continue
        cover = key in pr.COVERS
        form = flags.forms()[int(cover)]
        lane = (pr.COVERS if cover else pr.ASSERTS).index(key)
        starts = [start for start, t, value in decisions(form, flags.wave(lane), pr.CANCEL if flags.disable else None)
                  if t == sample and value == cover]
        length = span(form)
        check(starts and length is not None, "unexplained difference")
        end = min(starts) + length
        if key in reported:
            check(reported[key] > sample, "unexpected early result")
            reason = "late"
        elif end >= DEPTH:
            reason = "horizon"
        else:
            check(flags.disable and "0" in flags.reset[sample + 1:end + 1], "unexplained lost event")
            reason = "disable"
        yield dict(label=key, kind="cover" if cover else "assert", sample=sample,
                   reported=reported.get(key), reason=reason, start=min(starts), end=end)


def probe(parent, flags, tools):
    """The fork must report each part at its actual deciding sample, with a valid VCD."""
    expected = pr.reference(flags, DEPTH)
    check(pr.reference(run.view("informal", flags), DEPTH) == expected, f"still delayed: {flags.forms()}")
    status, hits = expected
    source = parent / "design.sv"
    rtl = pr.source(flags)
    if tools:
        parent.mkdir()
        source.write_text(rtl)
        row = dict(backend="informal", expected=status, depth=DEPTH, hits=hits)
        run.execute(tools, parent, "waves", flags, row)
    check(source.read_bytes() == rtl.encode(), f"wrong split design: {source}")
    folder = parent / "informal"
    traces = run.inspect(folder, "informal", "waves", flags, DEPTH, status, hits)
    files = [source, folder / "report.json", *(folder / f"work/waves.{key}.vcd" for key in traces)]
    return {key: len(frames) - 1 for key, frames in traces.items()}, files


def verify(original, root, tools=None):
    # First bind all expected differences to audited reports from both tools.
    audit_results.audit("properties", original)
    changes, files, parts = [], [], {}
    cases = pr.catalog()
    for case, (_, flags) in cases.items():
        changes.extend(dict(case=case, **item) for item in differences(flags))
    affected = {cases[item["case"]][1].form for item in changes if item["reason"] == "disable"}
    check(affected, "no disable losses found; review the fork pin and regression model")
    for case, (_, flags) in cases.items():
        if not flags.disable or flags.form not in affected:
            continue
        found = {}
        for i, replacement in enumerate(split(flags.form)):
            name = f"{case}-part{i}"
            samples, evidence = probe(root / name, flags._replace(replacement=replacement), tools)
            files.extend(evidence)
            parts[name] = dict(assertion=str(replacement[0]), cover=str(replacement[1]), hits=samples)
            for key, t in samples.items():
                found[key] = min(t, found.get(key, t))
        check(found == pr.reference(flags, DEPTH)[1], f"{case}: split differs from original property")
    counts = Counter(f"{item['reason']}_{item['kind']}" for item in changes)
    return dict(schema="kirimasim-formal-tests/disable/1", depth=DEPTH, counts=dict(counts),
                original_summary=digest(original / "summary.json"), differences=changes, parts=parts,
                sha256={p.relative_to(root).as_posix(): digest(p) for p in files})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--out", type=Path)
    where.add_argument("--audit", type=Path)
    parser.add_argument("--properties", required=True, type=Path, help="original properties suite directory")
    parser.add_argument("--informal", type=Path, default=os.environ.get("INFORMAL"))
    args = parser.parse_args()
    try:
        root = args.out or args.audit
        if args.out:
            if not args.informal:
                parser.error("supply --informal or set INFORMAL")
            args.informal = args.informal.resolve(strict=True)
            args.sim = None  # Original witnesses and both simulator waves are audited separately.
            root.mkdir(parents=True)
        report = verify(args.properties, root, args if args.out else None)
        path = root / "report.json"
        if args.out:
            path.write_text(json.dumps(report, indent=2) + "\n")
        else:
            check(json.dumps(load(path), sort_keys=True) == json.dumps(report, sort_keys=True),
                  "report.json disagrees with evidence")
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as exc:
        print(f"disable check failed: {exc}", file=sys.stderr)
        return 1
    print(f"{len(report['parts'])} split probes match the reference. Original differences: {report['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
