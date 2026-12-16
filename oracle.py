# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Exhaustive finite-state models. States are tuples in output-port order."""
import itertools

import machines


CASES = {
    "irq_ok": ("irq", ()),
    "irq_bug": ("irq", ("CLEAR_FIRST",)),
    "irq_masked": ("irq", ("CLEAR_FIRST", "EXCLUDE_BOTH")),
    "irq_locked": ("irq", ("CLEAR_FIRST", "HOLD_RESET")),
    "irq_conflict": ("irq", ("CONTRADICT",)),
    "buffer_ok": ("buffer1", ()),
    "buffer_drop": ("buffer1", ("DROP_STALL",)),
}
EXTRA_CASES = {
    "reg_ok": ("write_reg", ()),
    "reg_priority": ("write_reg", ("WRITE_LAST",)),
    "reg_hold": ("write_reg", ("LOSE_HOLD",)),
    "reg_cover": ("write_reg", ("COVER_ONLY",)),
    "edge_ok": ("rise_detector", ()),
    "edge_repeat": ("rise_detector", ("REPEAT_HIGH",)),
    "edge_miss": ("rise_detector", ("MISS_RISE",)),
    "edge_reset": ("rise_detector", ("MISS_RERESET",)),
}
VECTOR_CASES = {
    "add_ok": ("add2", ()),
    "add_xor": ("add2", ("DROP_CARRY",)),
    "count_ok": ("counter2", ()),
    "count_sat": ("counter2", ("SATURATE",)),
    "count_hold": ("counter2", ("LOSE_HOLD",)),
    "count_both": ("counter2", ("SATURATE", "LOSE_HOLD")),
    "fifo1_ok": ("occupancy", ("ONE_SLOT",)),
    "fifo1_over": ("occupancy", ("ONE_SLOT", "OVERFILL")),
    "fifo1_swap": ("occupancy", ("ONE_SLOT", "DROP_SWAP")),
    "fifo3_ok": ("occupancy", ()),
    "fifo3_over": ("occupancy", ("OVERFILL",)),
    "fifo3_swap": ("occupancy", ("DROP_SWAP",)),
}
# Unlisted ports are scalar. Both FIFO capacities use the same 2-bit port.
WIDTHS = {"add2": {"a": 2, "b": 2, "sum": 2},
          "counter2": {"count": 2}, "occupancy": {"used": 2},
          "packed_fsm": {"q": 2}}


def width(top, field):
    return WIDTHS.get(top, {}).get(field, 1)


def control_flags(flags):
    """Retain the configuration when removing intentional faults."""
    if isinstance(flags, machines.Machine):
        return machines.Machine(flags.table)
    return tuple(flag for flag in flags if flag == "ONE_SLOT")


INPUTS = {
    **dict.fromkeys(machines.TOPS, ("rst_n", "sel")),
    "irq": ("rst_n", "event_i", "w1c"),
    "buffer1": ("rst_n", "push", "pop"),
    "write_reg": ("rst_n", "en", "d"),
    "rise_detector": ("rst_n", "level"),
    "add2": ("rst_n", "a", "b"),
    "counter2": ("rst_n", "en"),
    "occupancy": ("rst_n", "push", "pop"),
}
OUTPUTS = {
    "packed_fsm": ("q",),
    "split_fsm": ("hi", "lo"),
    "irq": ("pending",),
    "buffer1": ("valid",),
    "write_reg": ("q",),
    "rise_detector": ("prev", "pulse"),
    "add2": ("sum",),
    "counter2": ("count",),
    "occupancy": ("used",),
}
FIELDS = {top: INPUTS[top] + OUTPUTS[top] for top in INPUTS}
ASSERTS = {
    **dict.fromkeys(machines.TOPS, ("ap_reset", "ap_next")),
    "irq": ("ap_reset", "ap_set", "ap_clear", "ap_hold"),
    "buffer1": ("ap_reset", "ap_enqueue", "ap_stall", "ap_pop"),
    "write_reg": ("ap_reset", "ap_write", "ap_hold"),
    "rise_detector": ("ap_reset", "ap_sample", "ap_rise", "ap_quiet"),
    "add2": ("ap_reset", "ap_add"),
    "counter2": ("ap_reset", "ap_count", "ap_hold"),
    "occupancy": ("ap_reset", "ap_full", "ap_empty", "ap_fill", "ap_drain",
                  "ap_idle", "ap_first", "ap_both"),
}
COVERS = {
    **dict.fromkeys(machines.TOPS, machines.GOALS),
    "irq": ("cp_both",),
    "buffer1": ("cp_stall",),
    "write_reg": ("cp_collision", "cp_rereset"),
    "rise_detector": ("cp_high", "cp_flush"),
    "add2": ("cp_wrap", "cp_order"),
    "counter2": ("cp_wrap", "cp_hold", "cp_flush"),
    "occupancy": ("cp_full", "cp_swap", "cp_flush", "cp_empty", "cp_drain"),
}


def assertions(top, flags):
    return () if "COVER_ONLY" in flags else ASSERTS[top]


def assumptions(flags):
    return ["as_initial_reset"] + [
        name for flag, name in [("CONTRADICT", "as_no_reset"), ("HOLD_RESET", "as_lock"),
                                ("EXCLUDE_BOTH", "as_mutex")] if flag in flags]


def legal(flags, t, inputs):
    r = inputs[0]
    return not ((t == 0 and r) or ("CONTRADICT" in flags and not r)
                or ("HOLD_RESET" in flags and r) or ("EXCLUDE_BOTH" in flags and all(inputs)))


def step(top, flags, t, inputs, state):
    """DUT transition including exactly the fault selected by the case."""
    if top in machines.TOPS:
        value = flags.next_state(machines.decode(state), inputs[1]) if inputs[0] else 0
        return machines.encode(top, value)
    if top in WIDTHS and not inputs[0]:
        return (0,)
    if top == "add2":
        _, a, b = inputs
        return (a ^ b if "DROP_CARRY" in flags else (a + b) % 4,)
    if top == "counter2":
        count, = state
        if not inputs[1]:
            return (0,) if "LOSE_HOLD" in flags else state
        return (min(count + 1, 3) if "SATURATE" in flags else (count + 1) % 4,)
    if top == "occupancy":
        _, push, pop = inputs
        used, = state
        limit = 1 if "ONE_SLOT" in flags else 3
        # Account for the read first; it can make space for a replacement.
        read = bool(pop and used)
        write = push and (read or used < limit or "OVERFILL" in flags)
        if read and used == limit and "DROP_SWAP" in flags:
            write = False
        return ((used + write - read) % 4,)
    if top == "rise_detector":
        r, level = inputs
        prev, pulse = state
        if not r:
            return 0, pulse if t and "MISS_RERESET" in flags else 0
        rising = level > prev
        if "REPEAT_HIGH" in flags:
            rising = level
        if "MISS_RISE" in flags:
            rising = 0
        return level, int(rising)
    r, a, b = inputs
    old, = state
    if top == "write_reg":
        if a and (r or "WRITE_LAST" in flags):
            return (b,)
        return (old if r and "LOSE_HOLD" not in flags else 0,)
    if not r or ("CLEAR_FIRST" in flags and b):
        return (0,)
    if "DROP_STALL" in flags:
        return (a,)
    return (1 if a else (0 if b else old),)


def violations(top, inputs, state, new, flags=()):
    """Check the specification on an observed edge, independent of fault flags."""
    if not inputs[0]:
        return {"ap_reset"} if any(new) else set()
    if top in machines.TOPS:
        expected = flags.next_state(machines.decode(state), inputs[1], actual=False)
        return {"ap_next"} if machines.decode(new) != expected else set()
    if top == "add2":
        return {"ap_add"} if new[0] != ((inputs[1] + inputs[2]) & 3) else set()
    if top == "counter2":
        if inputs[1]:
            return {"ap_count"} if new[0] != ((state[0] + 1) & 3) else set()
        return {"ap_hold"} if new != state else set()
    if top == "occupancy":
        _, push, pop = inputs
        old, = state
        q, = new
        limit = 1 if "ONE_SLOT" in flags else 3
        if push and pop:
            goal, expected = ("ap_first", 1) if old == 0 else ("ap_both", old)
        elif push:
            if old > limit:  # Outside both ap_full and ap_fill after a faulty write.
                return set()
            goal, expected = ("ap_full", limit) if old == limit else ("ap_fill", old + 1)
        elif pop:
            goal, expected = ("ap_empty", 0) if old == 0 else ("ap_drain", old - 1)
        else:
            goal, expected = "ap_idle", old
        return {goal} if q != expected else set()
    if top == "rise_detector":
        level = inputs[1]
        prev, _ = state
        sampled, pulse = new
        rising = level and not prev
        return {k for k, bad in (("ap_sample", sampled != level),
                                 ("ap_rise", rising and not pulse),
                                 ("ap_quiet", not rising and pulse)) if bad}
    _, a, b = inputs
    old, = state
    q, = new
    if top == "write_reg":
        if a:
            return {"ap_write"} if q != b else set()
        return {"ap_hold"} if q != old else set()
    if top == "irq":
        if a:
            return set() if q else {"ap_set"}
        if b:
            return {"ap_clear"} if q else set()
        return {"ap_hold"} if q != old else set()
    return {k for k, bad in (("ap_enqueue", a and not q),
                             ("ap_stall", old and not b and not q),
                             ("ap_pop", not a and b and q)) if bad}


def covers(top, t, inputs, state, flags=()):
    if top in machines.TOPS:
        if inputs[0]:
            yield machines.GOALS[machines.decode(state)]
        return
    if top == "add2":
        if inputs == (1, 3, 1):
            yield "cp_wrap"
        if inputs == (1, 1, 2):
            yield "cp_order"
        return
    if top == "counter2":
        if inputs == (1, 1) and state == (3,):
            yield "cp_wrap"
        if inputs == (1, 0) and state == (2,):
            yield "cp_hold"
        if t and not inputs[0] and state == (1,):
            yield "cp_flush"
        return
    if top == "occupancy":
        limit = 1 if "ONE_SLOT" in flags else 3
        if inputs == (1, 0, 1) and state == (0,):
            yield "cp_empty"
        if state == (limit,):
            if t and not inputs[0]:
                yield "cp_flush"
            if inputs == (1, 1, 0):
                yield "cp_full"
            if inputs == (1, 1, 1):
                yield "cp_swap"
            if inputs == (1, 0, 1):
                yield "cp_drain"
        return
    if top == "rise_detector":
        r, level = inputs
        prev, pulse = state
        if r and prev and level:
            yield "cp_high"
        if t and not r and pulse:
            yield "cp_flush"
        return
    r, a, b = inputs
    q, = state
    if top == "write_reg":
        if not r and a and b:
            yield "cp_collision"
        if t and not r and q:
            yield "cp_rereset"
    elif top == "irq" and r and a and b:
        yield "cp_both"
    elif top == "buffer1" and r and q and not a and not b:
        yield "cp_stall"


def reference(top, flags, depth):
    # All legal initial states. Every check needs at most the following sample.
    def assignments(fields):
        return itertools.product(*(range(1 << width(top, field)) for field in fields))
    states = set(assignments(OUTPUTS[top]))
    stimuli = tuple(assignments(INPUTS[top]))
    goals = assertions(top, flags)
    first = {}
    for t in range(depth):
        following = set()
        for state, inputs in itertools.product(states, stimuli):
            if not legal(flags, t, inputs):
                continue
            for goal in covers(top, t, inputs, state, flags):
                first.setdefault(goal, t)
            new = step(top, flags, t, inputs, state)
            following.add(new)
            if goals and t + 1 < depth:
                for goal in violations(top, inputs, state, new, flags):
                    first.setdefault(goal, t + 1)
        if not following:
            return "INCONSISTENT", first
        states = following
    if any(p in first for p in goals):
        return "FAILED", first
    if not all(p in first for p in COVERS[top]):
        return "INCONCLUSIVE", first
    return ("BOUNDED_SAFE" if goals else "COVERED"), first
