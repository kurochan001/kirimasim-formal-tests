# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Follow each SVA attempt over a finite waveform, using the sequence rules of IEEE 1800, clause 16.

A waveform is a list of dictionaries, one per sample. Looking only at a prefix, a
sequence has matches that already ended and possibly threads that need more samples.
"""
from typing import NamedTuple


class Form(NamedTuple):
    """A Boolean, sequence or property. Its text is the SVA that the checkers read."""
    kind: str
    text: str
    args: tuple = ()

    def __str__(self):
        return self.text


def paren(form):
    return form.text if form.kind in ("signal", "one", "sampled", "group") else f"({form.text})"


# Booleans are functions of one sample, or of a sample and the one before it.
def signal(name):
    return Form("signal", name)


ONE = Form("one", "1'b1")


def inv(x):
    return Form("inv", "!" + paren(x), (x,))


def both(x, y):
    return Form("both", f"{paren(x)} && {paren(y)}", (x, y))


def either(x, y):
    return Form("either", f"{paren(x)} || {paren(y)}", (x, y))


SAMPLED = {"$past": lambda old, new: old, "$stable": lambda old, new: old == new,
           "$changed": lambda old, new: old != new, "$rose": lambda old, new: new and not old,
           "$fell": lambda old, new: old and not new}


def sampled(name, x):
    return Form("sampled", f"{name}({x})", (name, x))


BOOLEAN = {"signal", "one", "inv", "both", "either", "sampled"}


def holds(x, wave, t):
    if x.kind == "signal":
        return bool(wave[t][x.text])
    if x.kind == "one":
        return True
    if x.kind == "inv":
        return not holds(x.args[0], wave, t)
    if x.kind == "both":
        return all(holds(arg, wave, t) for arg in x.args)
    if x.kind == "either":
        return any(holds(arg, wave, t) for arg in x.args)
    name, arg = x.args
    if not t:
        raise ValueError(f"{x} reads before the first sample")
    return bool(SAMPLED[name](holds(arg, wave, t - 1), holds(arg, wave, t)))


# Sequences. A range (low, high) has high None for $.
def bounds(low, high):
    return str(low) if low == high else f"[{low}:{'$' if high is None else high}]"


def step_text(x, kinds=("repeat", "goto")):
    """## joins from the left, and repetition binds tighter than ##."""
    return x.text if x.kind in kinds else paren(x)


def delay(x, y, low=1, high=0):
    high = low if high == 0 else high
    first = step_text(x, ("delay", "repeat", "goto"))
    return Form("delay", f"{first} ##{bounds(low, high)} {step_text(y)}", (x, y, low, high))


def lead(y, low, high=0):
    """A delay at the start of a sequence counts from the first sample of the attempt."""
    high = low if high == 0 else high
    return Form("delay", f"##{bounds(low, high)} {step_text(y)}", (ONE, y, low, high))


def repeat(x, low, high=0):
    high = low if high == 0 else high
    return Form("repeat", f"{paren(x)}[*{low if low == high else bounds(low, high)[1:-1]}]", (x, low, high))


def goto(x):
    return Form("goto", f"{paren(x)}[->1]", (x,))


def first_match(x):
    return Form("first_match", f"first_match({x})", (x,))


def throughout(x, y):
    return Form("throughout", f"{paren(x)} throughout {paren(y)}", (x, y))


def combine(kind, x, y):
    """seq_and, seq_or and intersect act on two sequences that start together."""
    return Form(kind, f"{paren(x)} {kind.removeprefix('seq_')} {paren(y)}", (x, y))


SEQUENCE = BOOLEAN | {"delay", "repeat", "goto", "first_match", "throughout", "seq_and", "seq_or", "intersect"}


def matches(x, wave, start):
    """Return the samples at which x has matched, and whether it may still match later."""
    end = len(wave)
    if x.kind in BOOLEAN:
        return (set(), True) if start >= end else ({start} if holds(x, wave, start) else set(), False)
    if x.kind == "delay":
        first, second, low, high = x.args
        ends, pending = matches(first, wave, start)
        found = set()
        for middle in ends:
            # Every start at or after the end of the waveform is equally unresolved.
            last = max(end, middle + low) if high is None else middle + high
            for begin in range(middle + low, last + 1):
                more, waiting = matches(second, wave, begin)
                found |= more
                pending |= waiting
        return found, pending
    if x.kind == "repeat":
        item, low, high = x.args
        found, pending, current = set(), False, {start}
        count = 0
        while current and (high is None or count < high):
            ends = set()
            for begin in current:
                more, waiting = matches(item, wave, begin)
                ends |= more
                pending |= waiting
            count += 1
            if count >= low:
                found |= ends
            current = {t + 1 for t in ends}
        return found, pending
    if x.kind == "goto":
        hit = next((t for t in range(start, end) if holds(x.args[0], wave, t)), None)
        return (set(), True) if hit is None else ({hit}, False)
    if x.kind == "first_match":
        ends, pending = matches(x.args[0], wave, start)
        return ({min(ends)}, False) if ends else (ends, pending)
    if x.kind == "throughout":
        ends, pending = matches(x.args[1], wave, start)
        limit = next((t for t in range(start, end) if not holds(x.args[0], wave, t)), end)
        return {t for t in ends if t < limit}, pending and limit == end
    (one, one_waits), (two, two_waits) = (matches(arg, wave, start) for arg in x.args)
    if x.kind == "seq_or":
        return one | two, one_waits or two_waits
    if x.kind == "intersect":
        return one & two, one_waits and two_waits
    return ({max(s, t) for s in one for t in two},
            one_waits and bool(two or two_waits) or two_waits and bool(one))


# Properties.
def implies(x, y, same=True):
    return Form("implies", f"{x} {'|->' if same else '|=>'} {y}", (x, y, same))


def negate(x):
    return Form("not", f"not {paren(x)}", (x,))


def connect(kind, x, y):
    return Form("prop_" + kind, f"{paren(x)} {kind} {paren(y)}", (x, y))


def choose(x, y, z):
    return Form("if", f"if ({x}) {paren(y)} else {paren(z)}", (x, y, z))


def nexttime(x):
    return Form("nexttime", f"nexttime {paren(x)}", (x,))


def until(x, y):
    return Form("until", f"{paren(x)} until {paren(y)}", (x, y))


def inverted(value):
    return None if value is None else not value


def every(values):
    values = list(values)
    return False if False in values else None if None in values else True


def verdict(x, wave, start):
    """True or False once the prefix decides the attempt, otherwise None."""
    if x.kind in SEQUENCE:
        ends, pending = matches(x, wave, start)
        return True if ends else None if pending else False
    if x.kind == "implies":
        first, second, same = x.args
        ends, pending = matches(first, wave, start)
        return every([*(verdict(second, wave, t + (not same)) for t in ends), *[None] * pending])
    if x.kind == "nexttime":
        return verdict(x.args[0], wave, start + 1) if start + 1 < len(wave) else None
    if x.kind == "until":
        for t in range(start, len(wave)):
            if holds(x.args[1], wave, t):
                return True
            if not holds(x.args[0], wave, t):
                return False
        return None
    if x.kind == "if":
        if start >= len(wave):
            return None
        return verdict(x.args[1] if holds(x.args[0], wave, start) else x.args[2], wave, start)
    values = [verdict(arg, wave, start) for arg in x.args]
    if x.kind == "not":
        return inverted(values[0])
    if x.kind == "prop_and":
        return every(values)
    if x.kind == "prop_or":
        return inverted(every(map(inverted, values)))
    if x.kind == "prop_implies":
        return inverted(every([values[0], inverted(values[1])]))
    if x.kind == "prop_iff":
        return None if None in values else values[0] == values[1]
    raise ValueError(f"unknown property {x.kind}")


def decisions(x, wave, cancel=None):
    """Yield the start, deciding sample and outcome of each completed attempt."""
    for start in range(len(wave)):
        for t in range(start, len(wave)):
            # The disable condition is not sampled. Here it changes only between
            # clock edges, so it counts from the first through the last sample.
            if cancel is not None and holds(cancel, wave, t):
                break
            value = verdict(x, wave[:t + 1], start)
            if value is not None:
                yield start, t, value
                break


def outcomes(x, wave, cancel=None):
    """Return (failures, matches), each a sorted list with the deciding sample of an attempt."""
    result = {False: [], True: []}
    for _, t, value in decisions(x, wave, cancel):
        result[value].append(t)
    return sorted(result[False]), sorted(result[True])


def span(x):
    """Samples from the first to the last that an attempt can need, or None if unlimited."""
    if x.kind in BOOLEAN:
        return 0
    parts = [span(arg) for arg in x.args if isinstance(arg, Form)]
    if x.kind in ("goto", "until") or None in parts or None in x.args:
        return None
    if x.kind == "delay":
        return sum(parts) + x.args[3]
    if x.kind == "repeat":
        return (parts[0] + 1) * x.args[2] - 1
    if x.kind == "implies":
        return sum(parts) + (not x.args[2])
    return (min if x.kind == "intersect" else max)(parts) + (x.kind == "nexttime")


def late_outcomes(x, wave, cancel=None):
    """What the pinned fork reports. svlang 6c25f24 judges an attempt only after its full span.

    A failure or match that is already certain is reported late, and a disable
    condition that comes true in the meantime hides it.
    """
    length = span(x)
    if length is None:
        return outcomes(x, wave, cancel)
    result = {False: [], True: []}
    for start in range(len(wave) - length):
        end = start + length
        value = verdict(x, wave[:end + 1], start)
        if value is not None and not (cancel and any(holds(cancel, wave, t) for t in range(start, end + 1))):
            result[value].append(end)
    return result[False], result[True]
