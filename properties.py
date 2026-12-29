# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Apply many ways of writing an assertion to fixed waveforms with known outcomes.

Run this file to choose new waveforms for property_waves.json.
"""
import json
import random
import re
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from property_model import (BOOLEAN, ONE, SAMPLED, SEQUENCE, Form, both, choose, combine, connect, delay, either,
                            first_match, goto, implies, inv, late_outcomes, lead, negate, nexttime, outcomes, repeat,
                            sampled, signal, throughout, until)

DEPTH, LANES = 7, 4
A, B, C = map(signal, "abc")
CANCEL = inv(signal("rst_n"))
INPUTS = ("rst_n",)
STATE = ("n", *(f"{name}{lane}" for lane in range(LANES) for name in "abc"))
ASSERTS = tuple(f"ap_{lane}" for lane in range(LANES))
COVERS = tuple(f"cp_{lane}" for lane in range(LANES))
WAVES = Path(__file__).with_name("property_waves.json")


def later(x, y):
    return implies(x, y, False)


# Separate the original forms so archived runs with native 2d85e59 remain auditable.
ORIGINAL = {
    "bool": either(A, B), "same": implies(A, B), "next": later(A, B), "not_a": implies(inv(A), B),
    "seq": delay(A, B), "seq_gap2": delay(either(A, B), either(B, C), 2), "gap0": delay(either(A, B), B, 0),
    "wait1": implies(A, lead(B, 1)), "wait2": implies(A, lead(B, 2)), "next_wait1": later(A, lead(B, 1)),
    "if_seq": implies(delay(A, B), C), "if_seq_next": later(delay(A, B), C), "if_gap2": implies(delay(A, B, 2), C),
    "then_seq": implies(A, delay(B, C)), "next_seq": later(A, delay(B, C)), "then_gap2": implies(A, delay(B, C, 2)),
    "then_three": implies(A, delay(delay(B, C), B)),
    "if_twice": implies(repeat(A, 2), B), "if_thrice": later(repeat(A, 3), B), "twice": implies(A, repeat(B, 2)),
    "next_twice": later(A, repeat(B, 2)), "twice_twice": implies(repeat(A, 2), repeat(B, 2)),
    "past": later(A, sampled("$past", B)), "stable": later(A, sampled("$stable", B)),
    "changed": later(A, sampled("$changed", B)), "rose": later(A, sampled("$rose", B)),
    "fell": later(A, sampled("$fell", B)), "if_rose": implies(delay(ONE, sampled("$rose", A)), B),
    "if_fell": implies(delay(ONE, sampled("$fell", A)), B),
}
ADDITIONAL = {
    "range": implies(A, lead(B, 1, 2)), "if_range": implies(delay(A, B, 1, 2), C),
    "open_range": implies(delay(A, B, 1, None), C), "repeat_range": implies(repeat(A, 1, 2), B),
    "then_repeat_range": implies(A, delay(repeat(B, 1, 2), C)),
    "first_match": implies(first_match(delay(A, B, 1, 2)), C), "goto": implies(delay(A, goto(B)), C),
    "throughout": implies(throughout(B, delay(A, C, 2)), A),
    "seq_or": implies(combine("seq_or", delay(A, B), delay(B, C)), A),
    "seq_and": implies(combine("seq_and", delay(A, B), delay(B, C, 2)), A),
    "intersect": implies(combine("intersect", delay(A, B, 1, 2), delay(B, C)), A),
    "not": negate(both(A, B)), "not_seq": negate(delay(A, B)),
    "or": connect("or", implies(A, B), later(C, B)), "and": connect("and", implies(A, B), later(C, B)),
    "implies": connect("implies", A, later(B, C)), "iff": connect("iff", A, B),
    "if_else": choose(A, B, nexttime(C)), "nexttime": implies(A, nexttime(B)), "until": until(A, B),
}
FORMS = ORIGINAL | ADDITIONAL


class Waves(NamedTuple):
    """One form on four waveforms. Each flip (lane, signal, sample) changes one bit of a passing waveform."""
    form: str
    disable: bool
    reset: str
    lanes: tuple
    flips: tuple = ()
    # Report failures and matches as the pinned fork does.
    late: bool = False
    # Separate probes can replace the assertion and cover without changing the stimulus.
    replacement: tuple[Form, Form] | None = None

    def forms(self):
        return self.replacement or (FORMS[self.form], goal(self.form))

    def wave(self, lane):
        return waveform([self.bits(lane, name) for name in "abc"], self.reset)

    def bits(self, lane, name):
        word = self.lanes[lane]["abc".index(name)]
        for where, flipped, t in self.flips:
            if (where, flipped) == (lane, name):
                word = word[:t] + str(1 - int(word[t])) + word[t + 1:]
        return word


def follow(x, y, gap):
    """Append a consequent to its antecedent, joining every ## from the left."""
    if y.kind != "delay":
        return delay(x, y, gap)
    first, second, low, high = y.args
    if first is ONE:
        return delay(x, second, gap + low, None if high is None else gap + high)
    return delay(follow(x, first, gap), second, low, high)


@lru_cache(maxsize=None)
def goal(name):
    """Cover the pass that matters. An implication must have matched its antecedent."""
    x = FORMS[name]
    if x.kind == "implies" and x.args[0].kind in SEQUENCE and x.args[1].kind in SEQUENCE:
        return follow(x.args[0], x.args[1], int(not x.args[2]))
    return x if x.kind in SEQUENCE else delay(A, inv(B) if x.kind == "not" else B)


@lru_cache(maxsize=None)
def results(flags):
    """Per lane, every sample at which an assertion attempt fails and a cover attempt matches."""
    cancel = CANCEL if flags.disable else None
    assertion, cover = flags.forms()
    rows = []
    for lane in range(LANES):
        wave = flags.wave(lane)
        judge = late_outcomes if flags.late else outcomes
        rows.append((judge(assertion, wave, cancel)[0], judge(cover, wave, cancel)[1]))
    return tuple(rows)


def events(flags, t):
    """Labels that fail or match at sample t, with one failure per attempt."""
    for lane, (failures, matched) in enumerate(results(flags)):
        yield from [ASSERTS[lane]] * failures.count(t)
        if t in matched:
            yield COVERS[lane]


def reference(flags, depth):
    first = {}
    for t in range(depth):
        for key in events(flags, t):
            first.setdefault(key, t)
    missed = any(key not in first for key in COVERS)
    failed = any(key in first for key in ASSERTS)
    return "FAILED" if failed else "INCONCLUSIVE" if missed else "BOUNDED_SAFE", first


def state(flags, t):
    """Registers at sample t. Waveforms are 0 after their last bit."""
    return (t % 8, *(int(flags.bits(lane, name)[t]) if t < DEPTH else 0 for lane in range(LANES) for name in "abc"))


def source(flags):
    def samples(word, shift=0):
        return " || ".join(f"n == 3'd{t - shift}" for t in range(shift, DEPTH) if word[t] == "1") or "1'b0"

    lines = ["`timescale 1ns/1ps", "module waves(input logic clk, rst_n);", "  logic [2:0] n = 3'd0;"]
    for lane in range(LANES):
        lines.append("  logic " + ", ".join(f"{x}{lane} = 1'b{flags.bits(lane, x)[0]}" for x in "abc") + ";")
    lines += ["  always_ff @(posedge clk) begin", "    n <= n + 3'd1;"]
    lines += [f"    {x}{lane} <= {samples(flags.bits(lane, x), 1)};" for lane in range(LANES) for x in "abc"]
    lines += ["  end", f"  as_rst: assume property (@(posedge clk) rst_n == ({samples(flags.reset)}));"]
    disable = f"disable iff ({CANCEL}) " if flags.disable else ""
    assertion, cover = flags.forms()
    for lane in range(LANES):
        for label, kind, form in ((ASSERTS[lane], "assert", assertion), (COVERS[lane], "cover", cover)):
            text = re.sub(r"\b[abc]\b", lambda name: name[0] + str(lane), form.text)
            lines.append(f"  {label}: {kind} property (@(posedge clk) {disable}{text});")
    return "\n".join([*lines, "endmodule"]) + "\n"


def catalog():
    cases = {}
    for name, (reset, lanes, flips) in json.loads(WAVES.read_text()).items():
        form = name.removesuffix("_off")
        control = Waves(form, name.endswith("_off"), reset, tuple(tuple(lane.split()) for lane in lanes))
        cases[name + "_ok"] = ("waves", control)
        cases[name + "_bug"] = ("waves", control._replace(
            flips=tuple((lane, flip[0], int(flip[1])) for lane, flip in enumerate(flips))))
    return cases


# Choosing waveforms. Each one must expose every misreading of its form.
def misreadings(x):
    """Every form with one operator confused with a similar one."""
    if x.kind == "implies":
        yield implies(x.args[0], x.args[1], not x.args[2])
    elif x.kind == "delay":
        first, second, low, high = x.args
        make = (lambda *gap: lead(second, *gap)) if first is ONE else (lambda *gap: delay(first, second, *gap))
        yield make(low + 1, None if high is None else high + 1)
        if low:
            yield make(low - 1, None if high is None else high - 1)
        if high != low:
            yield make(low)
    elif x.kind == "repeat":
        item, low, high = x.args
        yield repeat(item, low + 1, high + 1)
        if high > 1:
            yield repeat(item, max(low - 1, 1), high - 1)
    elif x.kind == "sampled":
        yield from (sampled(name, x.args[1]) for name in SAMPLED if name != x.args[0])
        yield x.args[1]
    elif x.kind in ("both", "either"):
        yield (either if x.kind == "both" else both)(*x.args)
    elif x.kind in ("seq_or", "seq_and", "intersect"):
        yield from (combine(kind, *x.args) for kind in ("seq_or", "seq_and", "intersect") if kind != x.kind)
    elif x.kind.startswith("prop_"):
        yield from (connect(kind, *x.args) for kind in ("or", "and", "implies", "iff") if "prop_" + kind != x.kind)
    elif x.kind in ("inv", "not", "nexttime", "goto", "first_match"):
        yield x.args[0]
    elif x.kind == "throughout":
        yield x.args[1]
    elif x.kind == "until":
        yield either(*x.args)
    elif x.kind == "if":
        yield choose(x.args[0], x.args[2], x.args[1])
    for i, arg in enumerate(x.args):
        if isinstance(arg, Form) and arg is not ONE:
            for wrong in misreadings(arg):
                if x.kind in SEQUENCE - BOOLEAN and wrong.kind not in SEQUENCE:
                    continue
                yield x._replace(args=(*x.args[:i], wrong, *x.args[i + 1:]))


def readings(name, disable):
    """What a checker could take the form to mean, as (description, judge, form, disable condition)."""
    form, cancel = FORMS[name], CANCEL if disable else None
    pairs = [(f"misreading {i}", "sva", wrong, cancel) for i, wrong in enumerate(misreadings(form))]
    if disable:
        pairs += [("no disable", "sva", form, None), ("lost", "late", form, cancel)]
    return [*pairs, ("late", "late", form, cancel)]


def first_failure(reading, wave):
    _, judge, form, cancel = reading
    return min((late_outcomes if judge == "late" else outcomes)(form, wave, cancel)[0], default=None)


def told_apart(name, disable, waves):
    """Descriptions of the readings that give a different first failure on some waveform."""
    right = [first_failure(("", "sva", FORMS[name], CANCEL if disable else None), wave) for wave in waves]
    found = set()
    for reading in readings(name, disable):
        try:
            answers = [first_failure(reading, wave) for wave in waves]
        except ValueError:
            # This reading needs a value from before sample 0.
            found.add(reading[0])
            continue
        if any(answer != expected and (reading[0] != "lost" or answer is None)
               for answer, expected in zip(answers, right)):
            found.add(reading[0])
    return found


def waveform(words, reset):
    return [{name: int(word[t]) for name, word in zip(("a", "b", "c", "rst_n"), (*words, reset))}
            for t in range(DEPTH)]


def candidates(name, disable, reset, rng, count):
    """Passing waveforms that match their cover, each with one bit to flip."""
    cancel = CANCEL if disable else None
    for _ in range(100 * count):
        bias = rng.choice((0.4, 0.6, 0.8))
        lane = ["".join(str(int(rng.random() < bias)) for _ in range(DEPTH)) for _ in "abc"]
        good = waveform(lane, reset)
        if outcomes(FORMS[name], good, cancel)[0] or not outcomes(goal(name), good, cancel)[1]:
            continue
        k, t = rng.randrange(3), rng.randrange(DEPTH)
        word = lane[k]
        bad = waveform([*lane[:k], word[:t] + str(1 - int(word[t])) + word[t + 1:], *lane[k + 1:]], reset)
        yield (" ".join(lane), "abc"[k] + str(t), bool(outcomes(FORMS[name], bad, cancel)[0]),
               told_apart(name, disable, (good, bad)))
        count -= 1
        if not count:
            return


def choose_waves(key):
    """Tell apart as many readings as possible with four waveforms, at least two of which fail when flipped."""
    name, disable, rng = key.removesuffix("_off"), key.endswith("_off"), random.Random(key)
    best, most = None, -1
    for _ in range(6):
        reset = "".join(rng.choice("0111") for _ in range(DEPTH - 1)) + "1"
        pool = list(candidates(name, disable, reset, rng, 60)) if "0" in reset[1:] else []
        chosen, told = [], set()
        while pool and len(chosen) < LANES:
            must_fail = LANES - len(chosen) <= 2 - sum(lane[2] for lane in chosen)
            lane = max(pool, key=lambda lane: (lane[2] or not must_fail, len(lane[3] - told), lane[2]))
            pool.remove(lane)
            chosen.append(lane)
            told |= lane[3]
        if sum(lane[2] for lane in chosen) >= 2 and len(told) > most:
            best, most = (reset, [lane[0] for lane in chosen], [lane[1] for lane in chosen]), len(told)
    if best is None:
        raise ValueError(f"no waveforms for {key}")
    return best


def main():
    keys = [name + suffix for name in FORMS for suffix in ("", "_off")]
    with ProcessPoolExecutor() as pool:
        rows = zip(keys, pool.map(choose_waves, keys))
        text = ",\n".join(f"  {json.dumps(key)}: {json.dumps(row)}" for key, row in rows)
    WAVES.write_text("{\n" + text + "\n}\n")


if __name__ == "__main__":
    main()
