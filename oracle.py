# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Exhaustive finite-state models. States are tuples in output-port order."""
import itertools

import burst_model
import expressions
import fifo_model
import lite_model
import machines
import pigeon_model
import properties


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
PREFIX_CASES = {
    "prefix_ok": ("prefix", ()),
    "prefix_bug": ("prefix", ("INVERT_DATA",)),
    "prefix_stop1": ("prefix", ("INVERT_DATA", "STOP_1")),
    "prefix_stop2": ("prefix", ("INVERT_DATA", "STOP_2")),
    "prefix_stop3": ("prefix", ("INVERT_DATA", "STOP_3")),
    "prefix_clean3": ("prefix", ("STOP_3",)),
}
LIMITS = {"STOP_1": 1, "STOP_2": 2, "STOP_3": 3}
# For these models only, all future behavior after the first edge is a
# function of the current state and inputs, with legal inputs at every step.
STATIONARY_AFTER_RESET = {"fifo_data", "lite", "timer", "burst"}
BOUND_CASES = {
    "timer_ok": ("timer", ()),
    "timer_skip": ("timer", ("SKIP_LAST",)),
}
RESET_CASES = {
    "boot_ok": ("boot", ()),
    "boot_q": ("boot", ("KEEP_Q",)),
    "boot_valid": ("boot", ("KEEP_VALID",)),
    "boot_full": ("boot", ("KEEP_FULL",)),
    "boot_once": ("boot", ("FIRST_ONLY",)),
}
# For these designs, the first reset does not erase every possible initial
# state in the mutants. Both replays must start from the witness values.
REPLAY_INITIAL = {"boot"}


def known_start(top, flags, witness):
    """Registers before the first edge, or None if the simulator must show X."""
    if top == "waves":
        return properties.state(flags, 0)
    return witness if top in REPLAY_INITIAL else None


VECTOR_CASES = {
    "sign_ok": ("sign_extend", ()),
    "sign_zero": ("sign_extend", ("ZERO_EXTEND",)),
    "patch_ok": ("patch4", ()),
    "patch_clear": ("patch4", ("CLEAR_HIGH",)),
    "asc_ok": ("asc2", ()),
    "asc_reverse": ("asc2", ("REVERSE",)),
    "wide_ok": ("wide65", ()),
    "wide_truncate": ("wide65", ("TRUNCATE",)),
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
          "packed_fsm": {"q": 2}, "sign_extend": {"d": 2, "q": 3},
          "patch4": {"d": 2, "q": 4}, "asc2": {"d": 2, "q": 2},
          "wide65": {"q": 65},
          "expr": {"a": 3, "b": 2, **dict.fromkeys(expressions.LANES, expressions.WIDTH)},
          "waves": {"n": 3},
          "pigeons": {"seat": pigeon_model.PIGEONS * pigeon_model.HOLES}}


def width(top, field):
    return WIDTHS.get(top, {}).get(field, 1)


def port_type(top, field):
    """Original packed declaration. Values are always stored as unsigned bits."""
    size = width(top, field)
    left, right = (0, 1) if (top, field) == ("asc2", "d") else (size - 1, 0)
    return left, right, top == "sign_extend" and field in ("d", "q")


def control_flags(flags):
    """Retain the configuration when removing intentional faults."""
    if isinstance(flags, machines.Machine):
        return machines.Machine(flags.table)
    if isinstance(flags, expressions.Lanes):
        return expressions.Lanes(flags.specs)
    if isinstance(flags, properties.Waves):
        return flags._replace(flips=())
    return tuple(flag for flag in flags if flag in ("ONE_SLOT", "DELAY2") or flag in LIMITS)


INPUTS = {
    "guard": ("rst_n", "sel"),
    "lite": lite_model.INPUTS,
    "burst": burst_model.INPUTS,
    "pigeons": pigeon_model.INPUTS,
    "expr": expressions.INPUTS,
    "waves": properties.INPUTS,
    "prefix": ("rst_n", "d"),
    "timer": ("rst_n",),
    "boot": ("rst_n", "en", "d"),
    "fifo_data": fifo_model.INPUTS,
    "branches": ("rst_n", "a", "b"),
    "sign_extend": ("rst_n", "d"),
    "asc2": ("rst_n", "d"),
    "patch4": ("rst_n", "high", "d"),
    "wide65": ("rst_n", "load", "inc"),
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
    "guard": ("hi", "lo"),
    "lite": lite_model.State._fields,
    "burst": burst_model.State._fields,
    "pigeons": pigeon_model.State._fields,
    "expr": expressions.LANES,
    "waves": properties.STATE,
    "prefix": ("first", "second", "third", "q"),
    "timer": tuple(f"q{i}" for i in range(8)),
    "boot": ("q", "valid"),
    "fifo_data": fifo_model.State._fields,
    "branches": ("first", "second"),
    **dict.fromkeys(("sign_extend", "asc2", "patch4", "wide65"), ("q",)),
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
    "guard": ("ap_safe",),
    "lite": lite_model.ASSERTS,
    "burst": burst_model.ASSERTS,
    "pigeons": pigeon_model.ASSERTS,
    "expr": expressions.ASSERTS,
    "waves": properties.ASSERTS,
    "prefix": ("ap_reset", "ap_data"),
    "timer": ("ap_reset", "ap_last"),
    "boot": ("ap_q", "ap_valid", "ap_load", "ap_hold"),
    "fifo_data": fifo_model.ASSERTS,
    "branches": ("ap_reset", "left.ap_sample", "right.ap_sample"),
    "sign_extend": ("ap_reset", "ap_sign"),
    "asc2": ("ap_reset", "ap_copy"),
    "patch4": ("ap_reset", "ap_high", "ap_low"),
    "wide65": ("ap_reset", "ap_load", "ap_inc", "ap_hold"),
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
    "guard": (),
    "lite": lite_model.COVERS,
    "burst": burst_model.COVERS,
    "pigeons": pigeon_model.COVERS,
    "expr": expressions.COVERS,
    "waves": properties.COVERS,
    "prefix": ("cp_initial", "cp_start", "cp_data", "cp_end"),
    "timer": ("cp_before", "cp_last"),
    "boot": ("cp_00", "cp_01", "cp_10", "cp_11", "cp_rereset"),
    "fifo_data": fifo_model.COVERS,
    "branches": ("cp_both", "left.cp_high", "right.cp_high"),
    "sign_extend": ("cp_min", "cp_max", "cp_negative"),
    "asc2": ("cp_left", "cp_right"),
    "patch4": ("cp_high", "cp_low", "cp_mixed"),
    "wide65": ("cp_carry", "cp_low"),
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
    if isinstance(flags, properties.Waves):
        return ["as_rst"]
    labels = ["as_initial_reset"] + [
        name for flag, name in [("CONTRADICT", "as_no_reset"), ("HOLD_RESET", "as_lock"),
                                ("EXCLUDE_BOTH", "as_mutex")] if flag in flags]
    if any(flag in flags for flag in LIMITS):
        labels.append("as_limit")
    return labels


def first_illegal(flags):
    """The prefix markers depend only on the sample number, including during reset."""
    if "CONTRADICT" in flags:
        return 0
    return next((limit for flag, limit in LIMITS.items() if flag in flags), None)


def legal(flags, t, inputs):
    r = inputs[0]
    if isinstance(flags, properties.Waves):
        return r == int(flags.reset[t])
    limit = first_illegal(flags)
    return not ((t == 0 and r) or (limit is not None and t >= limit)
                or ("HOLD_RESET" in flags and r) or ("EXCLUDE_BOTH" in flags and all(inputs)))


def timer_count(bits):
    return sum(v << i for i, v in enumerate(bits))


def step(top, flags, t, inputs, state):
    """DUT transition including exactly the fault selected by the case."""
    if top == "guard":
        r, sel = inputs
        hi, lo = state
        if not r:
            return 0, 0
        return hi or (lo & sel & ("ESCAPE" in flags)), hi or sel
    if top == "lite":
        return lite_model.step(flags, inputs, state)
    if top == "burst":
        return burst_model.step(flags, inputs, state)
    if top == "pigeons":
        return pigeon_model.step(flags, inputs, state)
    if top == "expr":
        return expressions.step(flags, inputs)
    if top == "waves":
        return properties.state(flags, t + 1)
    if top == "prefix":
        r, d = inputs
        return 1, int(t >= 1), int(t >= 2), (d ^ ("INVERT_DATA" in flags)) if r else 0
    if top == "timer":
        count = (timer_count(state) + 1) % 256 if inputs[0] else 0
        if count == 254 and "SKIP_LAST" in flags:
            count = 255
        return tuple(count >> i & 1 for i in range(8))
    if top == "boot":
        r, en, d = inputs
        if r:
            return (d, 1) if en else state
        if ("FIRST_ONLY" in flags and t) or ("KEEP_FULL" in flags and state == (1, 1)):
            return state
        return (state[0] if "KEEP_Q" in flags else 0, state[1] if "KEEP_VALID" in flags else 0)
    if top == "fifo_data":
        return fifo_model.step(flags, t, inputs, state)
    if top == "branches":
        r, a, b = inputs
        return (a ^ ("LEFT_BAD" in flags), b ^ ("RIGHT_BAD" in flags)) if r else (0, 0)
    if top in machines.TOPS:
        value = flags.next_state(machines.decode(state), inputs[1]) if inputs[0] else 0
        return machines.encode(top, value)
    if top in WIDTHS and not inputs[0]:
        return (0,)
    if top == "sign_extend":
        d = inputs[1]
        return (d if "ZERO_EXTEND" in flags or d < 2 else d + 4,)
    if top == "asc2":
        d = inputs[1]
        return ((0, 2, 1, 3)[d] if "REVERSE" in flags else d,)
    if top == "patch4":
        _, high, d = inputs
        old = state[0]
        if high:
            return (4 * d + old % 4,)
        return (d if "CLEAR_HIGH" in flags else 4 * (old // 4) + d,)
    if top == "wide65":
        _, load, inc = inputs
        if load:
            return ((1 << 64) - 1,)
        size = 64 if "TRUNCATE" in flags else 65
        return ((state[0] + 1) % (1 << size),) if inc else state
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
    if top == "guard":
        return {"ap_safe"} if all(new) else set()
    if top == "lite":
        return lite_model.violations(flags, inputs, state, new)
    if top == "burst":
        return burst_model.violations(flags, inputs, state, new)
    if top == "pigeons":
        return pigeon_model.violations(inputs, state, new)
    if top == "expr":
        return expressions.violations(flags, inputs, new)
    if top == "prefix":
        if not inputs[0]:
            return {"ap_reset"} if new[-1] else set()
        return {"ap_data"} if new[-1] != inputs[1] else set()
    if top == "boot":
        r, en, d = inputs
        if not r:
            return {key for key, value in zip(("ap_q", "ap_valid"), new) if value}
        if en:
            return {"ap_load"} if new != (d, 1) else set()
        return {"ap_hold"} if new != state else set()
    if top == "fifo_data":
        return fifo_model.violations(flags, inputs, state, new)
    if not inputs[0]:
        return {"ap_reset"} if any(new) else set()
    if top == "timer":
        return {"ap_last"} if timer_count(state) == 253 and timer_count(new) != 254 else set()
    if top == "branches":
        return {label for label, src, out in zip(ASSERTS[top][1:], inputs[1:], new) if src != out}
    if top in machines.TOPS:
        expected = flags.next_state(machines.decode(state), inputs[1], actual=False)
        return {"ap_next"} if machines.decode(new) != expected else set()
    if top == "sign_extend":
        return {"ap_sign"} if new[0] != (0, 1, 6, 7)[inputs[1]] else set()
    if top == "asc2":
        return {"ap_copy"} if new[0] != inputs[1] else set()
    if top == "patch4":
        _, high, d = inputs
        if high:
            return {"ap_high"} if new[0] != (d << 2 | state[0] & 3) else set()
        return {"ap_low"} if new[0] != (state[0] & 12 | d) else set()
    if top == "wide65":
        _, load, inc = inputs
        if load:
            return {"ap_load"} if new[0] != 0xffff_ffff_ffff_ffff else set()
        if inc:
            return {"ap_inc"} if new[0] != (state[0] + 1) % (1 << 65) else set()
        return {"ap_hold"} if new != state else set()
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
    if top == "guard":
        return
    if top == "lite":
        yield from lite_model.covers(flags, t, inputs, state)
        return
    if top == "burst":
        yield from burst_model.covers(flags, t, inputs, state)
        return
    if top == "pigeons":
        yield from pigeon_model.covers(inputs, state)
        return
    if top == "expr":
        yield from expressions.covers(flags, inputs, state)
        return
    if top == "waves":
        yield from (key for key in properties.events(flags, t) if key in properties.COVERS)
        return
    if top == "prefix":
        if not t and not inputs[0]:
            yield "cp_initial"
        if inputs[0]:
            if t >= 1:
                yield "cp_start"
            if state[-1]:
                yield "cp_data"
            if t >= 3:
                yield "cp_end"
        return
    if top == "timer":
        if inputs[0]:
            count = timer_count(state)
            if count == 253:
                yield "cp_before"
            if count == 254:
                yield "cp_last"
        return
    if top == "boot":
        if t == 0:
            yield f"cp_{state[0]}{state[1]}"
        elif not inputs[0] and all(state):
            yield "cp_rereset"
        return
    if top == "fifo_data":
        yield from fifo_model.covers(flags, t, inputs, state)
        return
    if top == "branches":
        if inputs[0]:
            if all(state):
                yield "cp_both"
            for label, out in zip(COVERS[top][1:], state):
                if out:
                    yield label
        return
    if top in machines.TOPS:
        if inputs[0]:
            yield machines.GOALS[machines.decode(state)]
        return
    if top in ("sign_extend", "asc2"):
        if inputs == (1, 2):
            yield "cp_min" if top == "sign_extend" else "cp_left"
        if inputs == (1, 1):
            yield "cp_max" if top == "sign_extend" else "cp_right"
        if top == "sign_extend" and inputs[0] and state[0] >= 4:
            yield "cp_negative"
        return
    if top == "patch4":
        r, high, _ = inputs
        if r and high and state[0] % 4 == 1:
            yield "cp_high"
        if r and not high and state[0] // 4 == 2:
            yield "cp_low"
        if r and state[0] == 9:
            yield "cp_mixed"
        return
    if top == "wide65":
        if inputs[0] and state[0] >= 1 << 64:
            yield "cp_carry"
        if inputs[0] and (state[0] + 1) % (1 << 64) == 0:
            yield "cp_low"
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
    return reference_depths(top, flags, (depth,))[depth]


def reference_depths(top, flags, depths):
    """Explore each legal prefix once, taking a separate snapshot at each bound."""
    if top == "waves":
        return {depth: properties.reference(flags, depth) for depth in depths}
    requested = set(depths)
    maximum = max(requested)
    # All legal initial states. Every check needs at most the following sample.
    def assignments(fields):
        return itertools.product(*(range(1 << width(top, field)) for field in fields))
    # wide65: at t=0 reset is mandatory, all covers require rst_n, and no
    # active obligation reads q. All initial words therefore have the same
    # successors and observations. Do not materialize 2**65 initial states.
    # The queue, bus and expression designs clear all ports on the mandatory first edge.
    if top in ("wide65", "fifo_data", "lite", "burst", "expr"):
        states = {(0,) * len(OUTPUTS[top])}
    else:
        states = set(assignments(OUTPUTS[top]))
    stimuli = pigeon_model.STIMULI if top == "pigeons" else tuple(assignments(INPUTS[top]))
    goals = assertions(top, flags)
    first = {}
    pending = set()
    results = {}
    expanded = set()
    for t in range(maximum):
        # All current assumptions depend only on the sample and inputs.
        # An implication from the preceding edge can fail here only if
        # this sample is legal. Earlier observations survive later conflicts.
        allowed = tuple(inputs for inputs in stimuli if legal(flags, t, inputs))
        if not allowed:
            for depth in requested:
                if depth > t:
                    results[depth] = "INCONSISTENT", first.copy()
            break
        for goal in pending:
            first.setdefault(goal, t)
        pending.clear()
        # Each outgoing edge from a repeated state was already checked at
        # its earliest possible sample. Keep pending results even if the
        # successor itself has been seen before. Time limits (prefix) and
        # the differential FSM sweep still use the full time expansion.
        if t and top in STATIONARY_AFTER_RESET:
            states.difference_update(expanded)
            expanded.update(states)
        following = set()
        for state, inputs in itertools.product(states, allowed):
            for goal in covers(top, t, inputs, state, flags):
                first.setdefault(goal, t)
            new = step(top, flags, t, inputs, state)
            following.add(new)
            if goals and t + 1 < maximum:
                pending.update(violations(top, inputs, state, new, flags))
        states = following
        # Obligations triggered here still need a legal *next* observation.
        if t + 1 in requested:
            if any(p in first for p in goals):
                status = "FAILED"
            elif not all(p in first for p in COVERS[top]):
                status = "INCONCLUSIVE"
            else:
                status = "BOUNDED_SAFE" if goals else "COVERED"
            results[t + 1] = status, first.copy()
    return results
