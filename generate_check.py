# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Guard against a dropped generate branch in the InFormal adapter (issue #2)."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from evidence import check, unique_keys, vcd_rows

DEPTH = 5
CONDITION = "N inside {2, 3}"
DIAGNOSTIC = ("cannot validate generate expressions: svlang may omit a generate branch with 'inside'. "
              "Use explicit comparisons instead.")
VCD = "work/dut.ap_low.vcd"


def designs():
    source = (Path(__file__).parent / "rtl/generate_inside.sv").read_text()
    check(source.count(CONDITION) == 1, "missing or ambiguous generate condition")
    return {"inside": source, "explicit": source.replace(CONDITION, "N == 2 || N == 3")}


def run(root, informal):
    root.mkdir(parents=True)
    codes = {}
    for name, source in designs().items():
        path = root / f"{name}.sv"
        path.write_text(source)
        with (root / f"{name}.log").open("w") as log:
            proc = subprocess.run([informal.resolve(), "dut", str(DEPTH), path, root / name],
                                  stdout=log, stderr=subprocess.STDOUT, timeout=45)
        codes[name] = proc.returncode
    (root / "exit_codes.json").write_text(json.dumps(codes) + "\n")


def audit(root):
    codes = json.loads((root / "exit_codes.json").read_text(), object_pairs_hook=unique_keys)
    check(codes == {"inside": 2, "explicit": 1} and all(type(v) is int for v in codes.values()),
          f"expected inside rejection (2) and explicit violation (1), got {codes}")
    for name, source in designs().items():
        for path in (root / f"{name}.sv", root / name / "design.sv"):
            check(path.read_bytes() == source.encode(), f"wrong design: {path}")

    rejected = root / "inside"
    check(not (rejected / "report.json").exists() and not (rejected / "raw.json").exists(),
          "unsupported generate condition produced a verdict")
    for log in (root / "inside.log", rejected / "stderr.log"):
        check(log.read_text().strip() == DIAGNOSTIC, f"missing generate rejection: {log}")

    # N is 2, so the first clock edge sets q. The assertion first observes it at sample 1.
    control = root / "explicit"
    report = json.loads((control / "report.json").read_text(), object_pairs_hook=unique_keys)
    prop = dict(id="ap_low", kind="assert", sample=1, status="FAILED", vcd=VCD)
    expected = dict(schema="kirimasim-formal/1", backend="informal", top="dut", depth=DEPTH,
                    assumption_depth_raw=DEPTH - 1, assumptions=[], status="FAILED", properties=[prop])
    check(json.dumps(report, sort_keys=True) == json.dumps(expected, sort_keys=True),
          "expected only ap_low to fail at sample 1")
    wave = control / VCD
    check(wave.resolve().is_relative_to(control.resolve()), "VCD outside control directory")
    rows = vcd_rows(wave, "dut", 2, "ap_low", signals=("q",))
    check(rows == [{"q": 0}, {"q": 1}], "expected q to rise at sample 1")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--audit", type=Path)
    parser.add_argument("--informal", type=Path, default=os.getenv("INFORMAL"))
    options = parser.parse_args()
    try:
        if options.out:
            if not options.informal or not options.informal.is_file() or not os.access(options.informal, os.X_OK):
                parser.error("--informal must be an executable")
            run(options.out, options.informal)
        audit(options.out or options.audit)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"generate check failed: {exc}", file=sys.stderr)
        return 1
    print("generate: inside rejected, explicit ap_low FAILED at sample 1 (q: 0 -> 1)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
