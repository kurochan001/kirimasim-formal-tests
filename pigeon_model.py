# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""A search that is slow to finish although the pigeonhole principle gives the answer."""
from typing import NamedTuple

PIGEONS, HOLES = 12, 11
INPUTS = ("rst_n", "go", "seat")
ASSERTS = ("ap_reset", "ap_busy", "ap_fit")
COVERS = ("cp_busy",)
CASES = {
    "pigeons_ok": ("pigeons", ()),
    "pigeons_busy": ("pigeons", ("STUCK_BUSY",)),
}
# Only placed() reads the seats, and no seating satisfies it. One seating therefore
# represents all 2**132 of them when computing states, violations and covers.
STIMULI = tuple((rst_n, go, 0) for rst_n in (0, 1) for go in (0, 1))
# ap_fit first depends on the seats here: go at 1, busy at 2, full at 3.
HARD_SAMPLE = 3


class State(NamedTuple):
    busy: int
    full: int


def placed(seat, pigeons=PIGEONS, holes=HOLES):
    """Count pigeons per hole. The RTL compares each pair of pigeons instead."""
    rows = [seat >> holes * p & (1 << holes) - 1 for p in range(pigeons)]
    return all(rows) and all(sum(row >> h & 1 for row in rows) <= 1 for h in range(holes))


def step(flags, inputs, state):
    rst_n, go, seat = inputs
    if not rst_n:
        return State(0, 0)
    return State(1 if "STUCK_BUSY" in flags else go, int(state[0] and placed(seat)))


def violations(inputs, state, new):
    rst_n, go, _ = inputs
    if not rst_n:
        return {"ap_reset"} if any(new) else set()
    failed = {"ap_busy"} if new[0] != go else set()
    if state[0] and new[1]:
        failed.add("ap_fit")
    return failed


def covers(inputs, state):
    if inputs[0] and state[0]:
        yield "cp_busy"
