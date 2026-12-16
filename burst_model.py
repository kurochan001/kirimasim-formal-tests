# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""In-order read requests. Queue entries hold an ID and the number of remaining beats."""
from typing import NamedTuple


class State(NamedTuple):
    rvalid: int
    rid: int
    rlast: int
    queued: int
    qid: int
    qlast: int


RESET = State(0, 0, 0, 0, 0, 0)
INPUTS = ("rst_n", "ar", "arid", "pair", "rready")
ASSERTS = ("ap_reset", "ap_count", "ap_accept", "ap_wait", "ap_beat",
           "ap_enqueue", "ap_retain", "ap_promote")
COVERS = ("cp_first", "cp_wait_last", "cp_two", "cp_full", "cp_turn",
          "cp_promote", "cp_overlap", "cp_reset_two")
CASES = {
    "burst_ok": ("burst", ()),
    "burst_last": ("burst", ("EARLY_LAST",)),
    "burst_wait": ("burst", ("FLIP_WAIT",)),
    "burst_order": ("burst", ("BAD_ID",)),
    "burst_overwrite": ("burst", ("OVERWRITE",)),
    "burst_loss": ("burst", ("DROP_TAIL",)),
    "burst_locked": ("burst", ("HOLD_RESET",)),
}


def step(flags, inputs, state):
    rst_n, ar, arid, pair, ready = inputs
    if not rst_n:
        return RESET
    old = State(*state)
    queue = [(tag, 2 - last) for valid, tag, last in (old[:3], old[3:]) if valid]
    free = len(queue) < 2  # No lookahead when a full queue retires a request.
    first_beat = old.rvalid and ready and not old.rlast
    if queue:
        tag, remaining = queue[0]
        if ready:
            if remaining == 2:
                queue[0] = (tag, 1)
            else:
                queue.pop(0)
                if queue and "BAD_ID" in flags:
                    queue[0] = (queue[0][0] ^ 1, queue[0][1])
        elif "FLIP_WAIT" in flags:
            queue[0] = (tag ^ 1, remaining)
    if ar and free and not (first_beat and "DROP_TAIL" in flags):
        beats = 1 if not queue and "EARLY_LAST" in flags else 1 + pair
        queue.append((arid, beats))
    elif ar and len(queue) == 2 and "OVERWRITE" in flags:
        queue[1] = (arid, 1 + pair)
    fields = [bit for tag, remaining in queue for bit in (1, tag, 2 - remaining)]
    return State(*(fields + [0] * (6 - len(fields))))


def violations(flags, inputs, state, new):
    rst_n, ar, arid, pair, ready = inputs
    if not rst_n:
        return {"ap_reset"} if any(new) else set()
    old, after = State(*state), State(*new)
    leave = old.rvalid and ready and old.rlast
    take = ar and not old.queued
    count = old.rvalid + old.queued + take - leave
    errors = set()
    if (after.rvalid, after.queued) != (count > 0, count == 2):
        errors.add("ap_count")
    if take:
        direct = not old.rvalid or leave
        if (after[1:3] if direct else after[4:]) != (arid, 1 - pair):
            errors.add("ap_accept" if direct else "ap_enqueue")
    if old.rvalid and not ready and after[1:3] != old[1:3]:
        errors.add("ap_wait")
    if old.rvalid and ready and not old.rlast and after[1:3] != (old.rid, 1):
        errors.add("ap_beat")
    if old.queued and (after[1:3] if leave else after[4:]) != old[4:]:
        errors.add("ap_promote" if leave else "ap_retain")
    return errors


def covers(flags, t, inputs, state):
    rst_n, ar, arid, pair, ready = inputs
    old = State(*state)
    if not rst_n:
        if t and old.queued:
            yield "cp_reset_two"
        return
    if old.rvalid and not old.rlast and ready:
        yield "cp_first"
        if ar and not old.queued and pair:
            yield "cp_overlap"
    if old.rvalid and old.rlast and not ready:
        yield "cp_wait_last"
    if old.queued:
        yield "cp_two"
        if ar and not ready:
            yield "cp_full"
        if old.rlast and ready and old.rid != old.qid:
            yield "cp_promote"
    elif old.rvalid and old.rlast and ready and ar and arid != old.rid:
        yield "cp_turn"
