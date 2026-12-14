# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Exhaustive scalar models. States are tuples in output-port order."""
import itertools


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
INPUTS = {
    "irq": ("rst_n", "event_i", "w1c"),
    "buffer1": ("rst_n", "push", "pop"),
    "write_reg": ("rst_n", "en", "d"),
    "rise_detector": ("rst_n", "level"),
}
OUTPUTS = {
    "irq": ("pending",),
    "buffer1": ("valid",),
    "write_reg": ("q",),
    "rise_detector": ("prev", "pulse"),
}
FIELDS = {top: INPUTS[top] + OUTPUTS[top] for top in INPUTS}
ASSERTS = {
    "irq": ("ap_reset", "ap_set", "ap_clear", "ap_hold"),
    "buffer1": ("ap_reset", "ap_enqueue", "ap_stall", "ap_pop"),
    "write_reg": ("ap_reset", "ap_write", "ap_hold"),
    "rise_detector": ("ap_reset", "ap_sample", "ap_rise", "ap_quiet"),
}
COVERS = {
    "irq": ("cp_both",),
    "buffer1": ("cp_stall",),
    "write_reg": ("cp_collision", "cp_rereset"),
    "rise_detector": ("cp_high", "cp_flush"),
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


def violations(top, inputs, state, new):
    """Check the specification on an observed edge, independent of fault flags."""
    if not inputs[0]:
        return {"ap_reset"} if any(new) else set()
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


def covers(top, t, inputs, state):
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
    states = set(itertools.product((0, 1), repeat=len(OUTPUTS[top])))
    stimuli = tuple(itertools.product((0, 1), repeat=len(INPUTS[top])))
    goals = assertions(top, flags)
    first = {}
    for t in range(depth):
        following = set()
        for state, inputs in itertools.product(states, stimuli):
            if not legal(flags, t, inputs):
                continue
            for goal in covers(top, t, inputs, state):
                first.setdefault(goal, t)
            new = step(top, flags, t, inputs, state)
            following.add(new)
            if goals and t + 1 < depth:
                for goal in violations(top, inputs, state, new):
                    first.setdefault(goal, t + 1)
        if not following:
            return "INCONSISTENT", first
        states = following
    if any(p in first for p in goals):
        return "FAILED", first
    if not all(p in first for p in COVERS[top]):
        return "INCONCLUSIVE", first
    return ("BOUNDED_SAFE" if goals else "COVERED"), first
