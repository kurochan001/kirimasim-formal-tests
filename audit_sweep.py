# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Audit a contiguous range of completed sweep results from identical builds."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from evidence import check, unique_keys
from machines import GOALS, Machine
from sweep import COUNT, SOURCES, designs, shortest_paths


def load(data):
    return json.loads(data, object_pairs_hook=unique_keys)


def fingerprints(summary):
    # Older runs predate some models. Only accept the inventories in release order.
    inventories = [set(SOURCES[:n]) for n in (5, 6, 7, len(SOURCES))]
    for key, allowed in (("sha256", [{"informal", "upstream", "native", "sim"}]),
                         ("sources", inventories)):
        hashes = summary[key]
        check(set(hashes) in allowed and all(re.fullmatch("[0-9a-f]{64}", v) for v in hashes.values()),
              f"invalid {key} inventory")
    return summary["sha256"], summary["sources"]


def mutation_result(table, bit, control_hits):
    # A flipped destination makes another *ordinary* table for cover purposes.
    # Its first wrong transition can be taken one edge after reaching the
    # source in the original table, irrespective of the new destination.
    verdict, hits = shortest_paths(Machine(table ^ (1 << bit)))
    source = GOALS[bit // 4]
    if source in control_hits:
        hits["ap_next"] = control_hits[source] + 1
        verdict = "FAILED"
    return verdict, hits


def fault_effect(control, hits):
    """Classify each fault once, regardless of how many backends replay it."""
    if "ap_next" not in hits:
        check(control == hits, "unreachable fault changed a cover")
        return "unreachable_source"
    covers = {key: hits[key] for key in GOALS if key in hits}
    if control.keys() != covers.keys():
        return "changed_states"
    return "changed_samples_only" if control != covers else "unchanged_covers"


def audit_table(record, index, counts, all_flips, effects):
    normal, selected = designs(index)
    control, control_hits = shortest_paths(normal)
    changes = []
    for bit in (range(16) if all_flips else (selected.flip,)):
        verdict, hits = mutation_result(normal.table, bit, control_hits)
        changes.append(dict(flip=bit, mutation=verdict, hits=hits))
    expected = dict(index=index, table=f"{normal.table:04x}", control=control, failures=0)
    if all_flips:
        expected["mutations"] = changes
    else:
        expected.update(changes[0])
    # JSON numeric equality in Python would also accept true in place of 1.
    check(json.dumps(record, sort_keys=True) == json.dumps(expected, sort_keys=True),
          f"missing, reordered or inconsistent table at {index}")
    effects.update(fault_effect(control_hits, change["hits"]) for change in changes)
    for verdict, first in [(control, control_hits)] + [(c["mutation"], c["hits"]) for c in changes]:
        counts[verdict] += 3
        counts["tests"] += 3
        counts["witnesses"] += 3 * len(first)
        counts["replay_pairs"] += 3 * int("ap_next" in first)


def audit(paths, start, stop, *, all_flips=False):
    check(0 <= start < stop <= COUNT, "invalid audit range")
    shards = [(path, load((path / "summary.json").read_text())) for path in paths]
    index = start
    builds = None
    total = Counter(failures=0)
    effects = Counter(unreachable_source=0, changed_states=0, changed_samples_only=0, unchanged_covers=0)
    for path, summary in sorted(shards, key=lambda item: item[1]["start"]):
        check(summary.get("all_flips", False) is all_flips, f"{path}: wrong fault selection")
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
                audit_table(load(line), index, counts, all_flips, effects)
                index += 1
        check(index == last, f"{path}: missing results at index {index}")
        check(all(type(v) is int for v in summary["counts"].values())
              and dict(counts) == summary["counts"], f"{path}: incorrect totals")
        total.update(counts)
    check(index == stop, f"expected [{start}, {stop}), found [{start}, {index})")
    check(sum(effects.values()) == (stop - start) * (16 if all_flips else 1)
          and 3 * (sum(effects.values()) - effects["unreachable_source"]) == total["replay_pairs"],
          "fault and replay counts disagree")
    return dict(start=start, stop=stop, tables=stop - start, all_flips=all_flips, counts=dict(total),
                fault_effects=dict(effects), sha256=builds[0], sources=builds[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=COUNT)
    parser.add_argument("--all-flips", action="store_true", help="require all 16 single-bit faults per table")
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.paths, args.start, args.stop, all_flips=args.all_flips)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
