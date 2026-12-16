# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Differential sweep of 4-state, 1-input synchronous machines and single-bit faults."""
import argparse
import hashlib
import json
import os
import shutil
import tempfile
import time
from datetime import datetime, timezone
from collections import Counter, deque
from pathlib import Path

import machines
import run


DEPTH = 6
COUNT = 4 ** 8
SOURCES = ("run.py", "evidence.py", "oracle.py", "machines.py", "sweep.py",
           "fifo_model.py", "lite_model.py", "burst_model.py")


def designs(index, all_flips=False):
    # An odd multiplier permutes the 16-bit tables and mixes early prefixes.
    table = (index * 0x9E37) % COUNT
    bits = range(16) if all_flips else ((index ^ (index >> 8)) % 16,)
    return (machines.Machine(table), *(machines.Machine(table, bit) for bit in bits))


def shortest_paths(spec):
    """A graph check independent of the time-expanded model. Reset reaches state 0 at t=1."""
    queue = deque([(0, 1)])
    hits = {}
    while queue:
        state, sample = queue.popleft()
        key = machines.GOALS[state]
        if key in hits:
            continue
        hits[key] = sample
        for sel in (0, 1):
            row = 2 * state + sel
            dest = (spec.table // 4 ** row) % 4
            if spec.flip is not None and spec.flip // 2 == row:
                hits.setdefault("ap_next", sample + 1)
                dest ^= 2 ** (spec.flip % 2)
            queue.append((dest, sample + 1))
    if "ap_next" in hits:
        return "FAILED", hits
    return ("BOUNDED_SAFE" if len(hits) == 4 else "INCONCLUSIVE"), hits


def exercise(options, root, specs):
    rows = []
    for spec in specs:
        expected = shortest_paths(spec)
        for top in machines.TOPS:
            run.check(run.reference(top, spec, DEPTH) == expected, f"reference disagrees for {spec}")
            case = top + ("-ok" if spec.flip is None else "-flip")
            if options.all_flips and spec.flip is not None:
                case += f"-{spec.flip:02d}"
            parent = root / case
            parent.mkdir()
            (parent / "design.sv").write_text(run.source_for(top, spec))
            # The packed RTL is checked by InFormal. Both engines see the split RTL.
            for backend in (("informal",) if top == "packed_fsm" else run.BACKENDS):
                row = dict(case=case, backend=backend, depth=DEPTH, expected=expected[0],
                           hits=expected[1], replay=0, passed=False)
                try:
                    run.execute(options, parent, top, spec, row)
                except Exception as exc:
                    row["passed"] = False
                    row["error"] = str(exc)
                rows.append(row)
    run.check(len(rows) == 3 * len(specs), "incomplete sweep case")
    return rows


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0, help="first index (inclusive)")
    parser.add_argument("--stop", type=int, default=8, help=f"exclusive end, at most {COUNT}")
    parser.add_argument("--all-flips", action="store_true", help="test each of the 16 single-bit faults per table")
    parser.add_argument("--seconds", type=int, help="finish the current index when the time budget expires")
    parser.add_argument("--out", type=Path, required=True)
    for arg, env in [("informal", "INFORMAL"), ("native", "NATIVE"), ("sim", "KIRIMASIM")]:
        parser.add_argument("--" + arg, type=Path, default=os.getenv(env), help=f"executable (or {env})")
    options = parser.parse_args()
    if not 0 <= options.start < options.stop <= COUNT:
        parser.error(f"require 0 <= start < stop <= {COUNT}")
    if options.seconds is not None and options.seconds <= 0:
        parser.error("--seconds must be positive")
    for name in ("informal", "native", "sim"):
        exe = getattr(options, name)
        if not exe or not exe.is_file() or not os.access(exe, os.X_OK):
            parser.error(f"--{name} must be an executable")
    if options.out.exists():
        parser.error(f"output already exists: {options.out}")
    return options


def main():
    options = arguments()
    started = time.monotonic()
    root = options.out
    binaries = dict(informal=options.informal, upstream=options.informal.resolve().with_name("informal"),
                    native=options.native, sim=options.sim)
    summary = dict(start=options.start, stop=options.stop, seconds=options.seconds,
                   started_utc=datetime.now(timezone.utc).isoformat(),
                   sha256={k: digest(path) for k, path in binaries.items()},
                   sources={name: digest(run.ROOT / name) for name in SOURCES})
    if options.all_flips:
        summary["all_flips"] = True
    root.mkdir(parents=True)
    counts = Counter()
    next_index = options.start

    def save(status):
        summary.update(status=status, next_index=next_index, elapsed_s=round(time.monotonic() - started, 2),
                       updated_utc=datetime.now(timezone.utc).isoformat(),
                       counts=dict(counts))
        tmp = root / "summary.tmp"
        tmp.write_text(json.dumps(summary, indent=2) + "\n")
        tmp.replace(root / "summary.json")

    save("running")
    try:
        with (root / "results.jsonl").open("x") as log:
            for index in range(options.start, options.stop):
                if options.seconds and time.monotonic() - started >= options.seconds:
                    save("partial")
                    return 2
                specs = designs(index, options.all_flips)
                item = dict(index=index, table=f"{specs[0].table:04x}")
                with tempfile.TemporaryDirectory(dir=root) as tmp:
                    path = Path(tmp)
                    rows = exercise(options, path, specs)
                    failed = [row for row in rows if not row["passed"]]
                    item.update(control=rows[0]["expected"], failures=len(failed))
                    changes = [dict(flip=spec.flip, mutation=row["expected"], hits=row["hits"])
                               for spec, row in zip(specs[1:], rows[3::3], strict=True)]
                    if options.all_flips:
                        item["mutations"] = changes
                    else:
                        item.update(changes[0])
                    if failed:
                        dest = root / f"failure-{index}"
                        shutil.copytree(path, dest)
                        (dest / "results.json").write_text(json.dumps(dict(item, results=rows), indent=2) + "\n")
                        print(dest, failed, flush=True)
                    for row in rows:
                        counts["tests"] += 1
                        counts["failures"] += int(not row["passed"])
                        counts["witnesses"] += row.get("witnesses", 0)
                        counts["replay_pairs"] += row["replay"]
                        counts[row["expected"]] += 1
                    log.write(json.dumps(item) + "\n")
                    log.flush()
                next_index = index + 1
                if failed:
                    save("failed")
                    return 1
                save("running")
    except BaseException:
        save("interrupted")
        raise
    save("complete")
    print(json.dumps(summary["counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
