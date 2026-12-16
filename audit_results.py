# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Recheck a saved matrix, including formal evidence and both simulator waves, without rerunning tools."""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import regression
import run
from evidence import check, unique_keys


def audit_replay(parent, top, flags, goal, frames):
    bench = run.testbench(top, frames)
    for name, config in (("mutant", flags), ("control", run.control_flags(flags))):
        where = parent / name
        content = run.source_for(top, config)
        check((where / "dut.sv").read_text() == content, f"wrong {name} RTL")
        check((where / "tb.sv").read_text() == bench, f"wrong {name} testbench")
        log = (where / "sim.log").read_text()
        finish = f"kirimasim: info: finish at {len(frames) * 10} ns"
        check(finish in log.splitlines(), f"incomplete {name} log")
        run.check_replay(where, log, content, top, frames, goal, flags, mutant=name == "mutant")


def audit(suite, path, depths=None, *, summary_only=False):
    data = json.loads((path / "summary.json").read_text(), object_pairs_hook=unique_keys)
    totals = regression.verify_matrix(suite, path, data, depths)
    if summary_only:
        return totals
    designs = {(case, depth): (top, flags) for case, depth, top, flags in run.matrix(suite, depths)}
    for row in data["results"]:
        case, depth, backend = row["case"], row["depth"], row["backend"]
        top, flags = designs[case, depth]
        parent = path / f"{case}-d{depth}"
        folder = parent / backend
        try:
            check((parent / "design.sv").read_text() == run.source_for(top, flags), "wrong design")
            if row["expected"] == "UNSUPPORTED":
                run.check_rejection(top, folder, parent / (backend + ".log"), row["exit_code"])
                continue
            # The expected status and all samples were recomputed by verify_matrix.
            traces = run.inspect(folder, backend, top, flags, depth, row["expected"], row["hits"])
            for key, dest in run.replay_cases(folder, top, flags, traces):
                audit_replay(dest, top, flags, key, traces[key])
        except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            raise ValueError(f"{folder}: {exc}") from exc
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=(*run.MATRICES, "vectors-both"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--depths", type=run.depth_range, help="match the saved run's N or FIRST..LAST")
    parser.add_argument("--summary-only", action="store_true", help="only verify summary.json and junit.xml")
    args = parser.parse_args()
    try:
        totals = audit(args.suite, args.directory, args.depths, summary_only=args.summary_only)
    except (OSError, ValueError, TypeError, KeyError, IndexError, ET.ParseError) as exc:
        print(f"audit failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(dict(suite=args.suite, summary_only=args.summary_only, **totals)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
