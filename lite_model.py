# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""One fixed address, two independent request queues and a read snapshot."""
from typing import NamedTuple


class State(NamedTuple):
    have_a: int
    have_w: int
    payload: int
    mask: int
    stored: int
    bvalid: int
    pending: int
    rdata: int
    rvalid: int
    b1: int
    b2: int
    r1: int
    r2: int


RESET = State(*(0,) * len(State._fields))
INPUTS = ("rst_n", "aw", "w", "wd", "strobe", "bready", "ar", "rready")
ASSERTS = ("ap_reset", "ap_pair", "ap_latch", "ap_retain", "ap_bvalid",
           "ap_write", "ap_keep", "ap_pending", "ap_rvalid", "ap_snapshot", "ap_stable", "ap_delay")
COVERS = ("cp_aw_first", "cp_w_first", "cp_together", "cp_no_write", "cp_b_wait", "cp_r_wait",
          "cp_conflict", "cp_during_read", "cp_reset_half", "cp_reset_both")
CASES = {}
for delay, config in [(0, ()), (2, ("DELAY2",))]:
    for suffix, fault in [("ok", ()), ("live", ("LIVE_DATA",)), ("mask", ("IGNORE_MASK",)),
                          ("drop", ("DROP_B",)), ("bypass", ("BYPASS",)),
                          ("unstable", ("LIVE_READ",)), ("locked", ("HOLD_RESET",))]:
        CASES[f"lite{delay}_{suffix}"] = ("lite", config + fault)


def step(flags, inputs, state):
    rst_n, aw, w, wd, strobe, bready, ar, rready = inputs
    if not rst_n:
        return RESET
    old = State(*state)
    delay = 2 if "DELAY2" in flags else 0
    write_age, read_age = old.b1 + old.b2, old.r1 + old.r2
    address = old.have_a
    data = (old.payload, old.mask) if old.have_w else None
    stored = old.stored
    ack = old.bvalid
    if ack:
        if bready or "DROP_B" in flags:
            ack = 0
    elif address and data is not None:
        if write_age < delay:
            write_age += 1
        else:
            value, enable = data
            if enable or "IGNORE_MASK" in flags:
                stored = wd if "LIVE_DATA" in flags else value
            address, data, ack, write_age = 0, None, 1, 0
    else:
        address = address or aw
        if data is None and w:
            data = (wd, strobe)
    # A read samples the location before a simultaneous write changes it.
    pending, snapshot, valid = old.pending, old.rdata, old.rvalid
    if valid:
        if rready:
            valid, snapshot = 0, 0
        elif "LIVE_READ" in flags:
            snapshot = old.stored
    elif pending:
        if read_age < delay:
            read_age += 1
        else:
            pending, valid, read_age = 0, 1, 0
    elif ar:
        pending = 1
        snapshot = stored if "BYPASS" in flags else old.stored
    return State(address, int(data is not None), *(data or (0, 0)), stored, ack, pending,
                 snapshot, valid, int(write_age >= 1), int(write_age == 2),
                 int(read_age >= 1), int(read_age == 2))


def violations(flags, inputs, state, new):
    rst_n, aw, w, wd, strobe, bready, ar, rready = inputs
    if not rst_n:
        return {"ap_reset"} if any(new) else set()
    old, after = State(*state), State(*new)
    delayed = "DELAY2" in flags
    paired = old.have_a and old.have_w
    write = paired and (not delayed or old.b2)
    read = old.pending and (not delayed or old.r2)
    errors = set()
    accepting = not old.bvalid and not write
    if after.have_a != (accepting and (old.have_a or aw)) or after.have_w != (accepting and (old.have_w or w)):
        errors.add("ap_pair")
    if not old.bvalid and not old.have_w and w and after[2:4] != (wd, strobe):
        errors.add("ap_latch")
    if old.have_w and not write and after[2:4] != old[2:4]:
        errors.add("ap_retain")
    if after.bvalid != (write or (old.bvalid and not bready)):
        errors.add("ap_bvalid")
    if write and old.mask:
        if after.stored != old.payload:
            errors.add("ap_write")
    elif after.stored != old.stored:
        errors.add("ap_keep")
    if after.pending != (not old.rvalid and not read and (old.pending or ar)):
        errors.add("ap_pending")
    if after.rvalid != (read or (old.rvalid and not rready)):
        errors.add("ap_rvalid")
    if ar and not old.pending and not old.rvalid and after.rdata != old.stored:
        errors.add("ap_snapshot")
    if (old.pending or (old.rvalid and not rready)) and after.rdata != old.rdata:
        errors.add("ap_stable")
    expected = ((paired and not old.b2, old.b1 and not old.b2,
                 old.pending and not old.r2, old.r1 and not old.r2)
                if delayed else (0, 0, 0, 0))
    if after[9:] != expected:
        errors.add("ap_delay")
    return errors


def covers(flags, t, inputs, state):
    rst_n, aw, w, _, _, bready, ar, rready = inputs
    old = State(*state)
    if not rst_n:
        if t and old.have_a != old.have_w:
            yield "cp_reset_half"
        if t and old.bvalid and old.rvalid:
            yield "cp_reset_both"
        return
    if old.have_a and not old.have_w and w:
        yield "cp_aw_first"
    if old.have_w and not old.have_a and aw:
        yield "cp_w_first"
    if not (old.have_a or old.have_w or old.bvalid) and aw and w:
        yield "cp_together"
    if old.bvalid and not bready:
        yield "cp_b_wait"
    if old.rvalid and not rready:
        yield "cp_r_wait"
    if old.have_a and old.have_w and ("DELAY2" not in flags or old.b2):
        if not old.mask and old.stored != old.payload:
            yield "cp_no_write"
        if old.mask and old.stored != old.payload and ar and not (old.pending or old.rvalid):
            yield "cp_conflict"
        if old.mask and old.rvalid and not rready and old.rdata != old.payload:
            yield "cp_during_read"
