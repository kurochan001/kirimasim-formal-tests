# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Audit a contiguous range of completed sweep results from identical builds."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from evidence import check, unique_keys
from sweep import COUNT, designs, shortest_paths


def load(data):
    return json.loads(data, object_pairs_hook=unique_keys)


def fingerprints(summary):
    for key, names in (("sha256", {"informal", "upstream", "native", "sim"}),
                       ("sources", {"run.py", "evidence.py", "oracle.py", "machines.py", "sweep.py"})):
        hashes = summary[key]
        # Early sweeps predate the independent FIFO model.
        if key == "sources" and "fifo_model.py" in hashes:
            names = names | {"fifo_model.py"}
            if "lite_model.py" in hashes:
                names = names | {"lite_model.py"}
        check(set(hashes) == names and all(re.fullmatch("[0-9a-f]{64}", v) for v in hashes.values()),
              f"invalid {key} inventory")
    return summary["sha256"], summary["sources"]


def audit_table(record, index, counts):
    normal, mutant = designs(index)
    control, control_hits = shortest_paths(normal)
    mutation, hits = shortest_paths(mutant)
    expected = dict(index=index, table=f"{normal.table:04x}", flip=mutant.flip, control=control,
                    mutation=mutation, hits=hits, failures=0)
    # JSON numeric equality in Python would also accept true in place of 1.
    check(json.dumps(record, sort_keys=True) == json.dumps(expected, sort_keys=True),
          f"missing, reordered or inconsistent table at {index}")
    for verdict, first in ((control, control_hits), (mutation, hits)):
        counts[verdict] += 3
        counts["tests"] += 3
        counts["witnesses"] += 3 * len(first)
        counts["replay_pairs"] += 3 * int("ap_next" in first)


def audit(paths, start, stop):
    check(0 <= start < stop <= COUNT, "invalid audit range")
    shards = [(path, load((path / "summary.json").read_text())) for path in paths]
    index = start
    builds = None
    total = Counter(failures=0)
    for path, summary in sorted(shards, key=lambda item: item[1]["start"]):
        first, last, limit = (summary[k] for k in ("start", "next_index", "stop"))
        check(all(type(n) is int for n in (first, last, limit))
              and first == index and first < last <= limit <= COUNT, f"{path}: expected index {index}")
        status = "complete" if last == limit else "partial"
        check(summary["status"] == status, f"{path}: expected a settled {status} range")
        current = fingerprints(summary)
        check(builds is None or builds == current, f"{path}: mismatched binaries or sources")
        builds = current
        counts = Counter(failures=0)
        with (path / "results.jsonl").open() as log:
            for line in log:
                check(index < last, f"{path}: extra results at index {index}")
                audit_table(load(line), index, counts)
                index += 1
        check(index == last, f"{path}: missing results at index {index}")
        check(all(type(v) is int for v in summary["counts"].values())
              and dict(counts) == summary["counts"], f"{path}: incorrect totals")
        total.update(counts)
    check(index == stop, f"expected [{start}, {stop}), found [{start}, {index})")
    return dict(start=start, stop=stop, tables=stop - start, counts=dict(total),
                sha256=builds[0], sources=builds[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=COUNT)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.paths, args.start, args.stop)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
