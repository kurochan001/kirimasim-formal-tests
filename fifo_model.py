# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""A linear queue as the specification for the shift-register FIFO."""
from typing import NamedTuple


class State(NamedTuple):
    v0: int
    v1: int
    v2: int
    d0: int
    d1: int
    d2: int
    valid: int
    data: int
    flushed: int
    seen1: int
    seen2: int
    seen3: int

    @property
    def count(self):
        return self.v0 + self.v1 + self.v2

    @property
    def items(self):
        return self[3:3 + self.count]


INPUTS = ("rst_n", "push", "pop", "d")
ASSERTS = ("ap_reset", "ap_count", "ap_valid", "ap_hold", "ap_data",
           "ap_shift", "ap_keep", "ap_write")
COVERS = ("cp_empty", "cp_full", "cp_both", "cp_flush", "cp_after", "cp_repeat")
CASES = {}
for depth, flags in [(1, ("ONE_SLOT",)), (3, ())]:
    for suffix, extra in [("ok", ()), ("flip", ("FLIP_READ",)), ("full", ("ACCEPT_REPLACE",)),
                          ("reset", ("IGNORE_FLUSH",)), ("locked", ("HOLD_RESET",))]:
        CASES[f"queue{depth}_{suffix}"] = ("fifo_data", flags + extra)
CASES["queue3_order"] = ("fifo_data", ("READ_SECOND",))


def capacity(flags):
    return 1 if "ONE_SLOT" in flags else 3


def step(flags, t, inputs, state):
    old = State(*state)
    rst_n, push, pop, data = inputs
    if not rst_n:
        nonempty = t > 0 and old.v0
        if nonempty and "IGNORE_FLUSH" in flags:
            return old._replace(flushed=1)
        return State(0, 0, 0, 0, 0, 0, 0, 0, int(t > 0 and (old.flushed or nonempty)), 0, 0, 0)
    queue = list(old.items)
    # Both decisions use the old length. Reset and data faults affect the DUT only.
    read = bool(pop and queue)
    write = push and (len(queue) < capacity(flags) or (read and "ACCEPT_REPLACE" in flags))
    result = old.data
    reads = old.seen1 + old.seen2 + old.seen3
    if read:
        result = queue.pop(0)
        reads += 1
        if "FLIP_READ" in flags:
            result ^= 1
        if "READ_SECOND" in flags and queue:
            result = queue[0]
    if write:
        queue.append(data)
    valid = [int(i < len(queue)) for i in range(3)]
    values = queue + [0] * (3 - len(queue))
    return State(*valid, *values, int(read), result, old.flushed,
                 int(reads >= 1), int(reads >= 2), int(reads >= 3))


def violations(flags, inputs, state, new):
    old, after = State(*state), State(*new)
    rst_n, push, pop, data = inputs
    if not rst_n:
        return {"ap_reset"} if after.count or after.valid or after.data else set()
    read = pop and old.count != 0
    write = push and old.count < capacity(flags)
    expected = old.count + write - read
    errors = set()
    if after[:3] != tuple(int(expected > i) for i in range(3)):
        errors.add("ap_count")
    if after.valid != read:
        errors.add("ap_valid")
    if after.data != (old.d0 if read else old.data):
        errors.add("ap_data" if read else "ap_hold")
    retained = old.items[int(read):]
    if retained != after[3:3 + len(retained)]:
        errors.add("ap_shift" if read else "ap_keep")
    if write and (not after.items or after.items[-1] != data):
        errors.add("ap_write")
    return errors


def covers(flags, t, inputs, state):
    old = State(*state)
    rst_n, push, pop, _ = inputs
    if not rst_n:
        if t and old.v0:
            yield "cp_flush"
        return
    if old.count == 0:
        yield "cp_empty"
    if old.count == capacity(flags):
        yield "cp_full"
    if push and pop:
        yield "cp_both"
    if pop and old.count:
        if old.flushed:
            yield "cp_after"
        if old.seen3:
            yield "cp_repeat"
