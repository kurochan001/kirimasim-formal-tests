# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Run a bounded suite, audit its evidence and export property results for kirimasim-regress."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import audit_results
import run
from evidence import check
from induction import load
from sweep import digest

STATUS = {"BOUNDED_SAFE": "bounded", "FAILED": "violated", "COVERED": "reached",
          "NOT_REACHED": "unreached", "INCONCLUSIVE": "unknown"}


def observations(root, row, top, flags, hits):
    backend, depth = row["backend"], row["depth"]
    folder = Path(f"{row['case']}-d{depth}", backend)
    data = load(root / folder / "report.json")
    for prop in data["properties"]:
        key, kind = prop["id"], prop["kind"]
        status = STATUS[prop["status"]]
        # Regression accepts specific late or lost fork results. A plan must
        # never use one of these discrepancies to satisfy a verification rule.
        if prop.get("sample") != hits.get(key):
            status = "unknown"
        entry = dict(name=f"{folder.as_posix()}/{key}", engine=backend, depth=depth, kind=kind,
                     mode="cover" if kind == "cover" else "bmc", status=status)
        if status in ("violated", "reached"):
            if backend == "informal":
                trace = folder / prop["vcd"]
            elif kind == "cover":
                # Native stores the trace inline in this property's JSON.
                trace = folder / "report.json"
            else:
                goals = run.replay_goals(top, flags, row["hits"])
                replay = folder if len(goals) == 1 else folder / key
                trace = replay / "mutant/trace.vcd"
            check((root / trace).is_file(), f"missing trace for {key}")
            entry["trace"] = trace.as_posix()
        yield entry


def manifest(suite, root, binaries):
    audit_results.audit(suite, root)
    plan = run.matrix(suite)
    expected = run.expectations(plan)
    designs = {case: (top, flags) for case, _, top, flags in plan}
    checks = []
    for row in load(root / "summary.json")["results"]:
        if row["expected"] == "UNSUPPORTED":
            continue
        case, depth = row["case"], row["depth"]
        checks.extend(observations(root, row, *designs[case], expected[case, depth][1]))
    check(checks and len({item["name"] for item in checks}) == len(checks), "empty or duplicate checks")
    tools = [dict(name=name, version="sha256:" + digest(path)) for name, path in binaries.items()]
    return dict(schema="kirimasim-regress.formal/1", tools=tools, checks=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=(*run.MATRICES, "vectors-both"), default="initial")
    parser.add_argument("--out", type=Path, required=True)
    cfg = {"informal": "INFORMAL", "native": "NATIVE", "sim": "KIRIMASIM"}
    for name, env in cfg.items():
        parser.add_argument("--" + name, type=Path, default=os.environ.get(env))
    args = parser.parse_args()
    binaries = {name: getattr(args, name) for name in cfg}
    if not all(binaries.values()):
        parser.error("supply --informal, --native and --sim or set INFORMAL, NATIVE and KIRIMASIM")
    command = [sys.executable, run.ROOT / "run.py", "--out", args.out]
    if args.suite != "initial":
        command.append("--" + args.suite)
    for key, path in binaries.items():
        command.extend(["--" + key, path])
    subprocess.run(command, check=True)
    binaries["upstream"] = args.informal.resolve().with_name("informal")
    data = manifest(args.suite, args.out, binaries)
    (args.out / "formal.json").write_text(json.dumps(data, indent=2) + "\n")
    print(f"{len(data['checks'])} property checks exported to formal.json")


if __name__ == "__main__":
    main()
