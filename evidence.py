# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Decode the pinned InFormal waveforms and native JSON evidence."""
import re

from oracle import FIELDS, INPUTS, OUTPUTS, WIDTHS, known_start, port_type, step, width


def check(condition, msg):
    if not condition:
        raise ValueError(msg)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        check(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def binary_word(bits, size, name):
    check(isinstance(bits, str) and len(bits) == size and set(bits) <= {"0", "1"},
          f"expected {size} concrete bits for {name}, got {bits!r}")
    return int(bits, 2)


def native_signals(top, signals):
    """Compare the original RTL type, including the declared index direction."""
    check(isinstance(signals, dict) and set(FIELDS[top]) <= signals.keys()
          and signals.keys() <= {*FIELDS[top], "at_start"}, "incorrect signal inventory")
    for name, meta in signals.items():
        size = width(top, name)
        left, right, signed = port_type(top, name)
        check(isinstance(meta, dict) and meta.get("signed") is signed
              and all(type(meta.get(key)) is int and meta[key] == expected
                      for key, expected in (("width", size), ("left", left), ("right", right))),
              f"wrong width, range or signedness for {name}")


def native_rows(top, rows, signals):
    check(isinstance(rows, list), "expected a list of trace samples")
    if top not in WIDTHS:
        return rows
    native_signals(top, signals)
    decoded = []
    for t, row in enumerate(rows):
        check(isinstance(row, dict) and row.keys() == signals.keys(),
              f"wrong trace fields at sample {t}")
        sample = row.copy()
        for name, size in WIDTHS[top].items():
            sample[name] = binary_word(row[name], size, name)
        decoded.append(sample)
    return decoded


def _declarations(header, top, scope, signals):
    """Only sample the actual DUT ports, not aliases in the testbench or helpers."""
    symbols, declared, active = {}, set(), []
    clock = None
    for raw in header.splitlines():
        fields = raw.split()
        if not fields:
            continue
        if fields[0] == "$scope":
            check(len(fields) == 4, "invalid VCD scope")
            active.append(fields[2])
        elif fields[0] == "$upscope":
            check(active, "unmatched VCD upscope")
            active.pop()
        elif fields[0] == "$var":
            check(len(fields) >= 6, "invalid VCD declaration")
            symbol, name = fields[3:5]
            # kirimasim aliases child input ports to their parent connections.
            # InFormal assigns distinct symbols to each signal.
            if (symbol in declared and top == "branches" and scope == ["tb", "dut"]
                    and active in (scope + ["left"], scope + ["right"])):
                parent = "clk" if symbol == clock else symbols.get(symbol)
                aliases = {"clk": "clk", "rst_n": "rst_n", "d": "a" if active[-1] == "left" else "b"}
                check(fields[2] == "1" and name in aliases and aliases[name] == parent,
                      "invalid child input alias")
                continue
            check(symbol not in declared, "duplicate VCD symbol")
            declared.add(symbol)
            if active != scope:
                continue
            # InFormal also emits a reg called clk for the model input.
            if name == "clk" and fields[1] == "wire":
                check(clock is None and fields[2] == "1" and fields[5:] == ["$end"],
                      "invalid VCD clock")
                clock = symbol
            elif name in (*signals, "at_start"):
                size = width(top, name)
                # InFormal normalizes packed ranges. The simulator retains
                # the declared bounds, including ascending indices.
                left, right, _ = port_type(top, name)
                if scope == [top]:
                    left, right = size - 1, 0
                suffix = ["$end"] if size == 1 else [f"[{left}:{right}]", "$end"]
                check(fields[2] == str(size) and fields[5:] == suffix, f"wrong VCD range for {name}")
                check(name not in symbols.values(), "duplicate VCD field")
                symbols[symbol] = name
    check(not active and set(signals) <= set(symbols.values()), "incomplete VCD")
    check(clock is not None, "missing VCD clock")
    return declared, symbols, clock


def _changes(body, declared, symbols, clock, half_period):
    """Yield the selected updates at each half-cycle, including the final timestamp."""
    now, updates = None, {}
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line in ("$dumpvars", "$end"):
            continue
        if line.startswith("#"):
            if now is not None:
                yield now, updates
            stamp = int(line[1:])
            check(stamp == (0 if now is None else now + half_period), f"unexpected VCD timestamp {stamp}")
            now, updates = stamp, {}
            continue
        fields = line.split()
        vector = line[0] in "bB"
        symbol = fields[-1] if vector else line[1:]
        check(symbol in declared and now is not None, f"invalid VCD update: {line}")
        if symbol not in symbols and symbol != clock:
            continue
        key = "clk" if symbol == clock else symbols[symbol]
        check(key not in updates, "repeated VCD update")
        if vector:
            check(len(fields) == 2, f"invalid vector {key}")
        updates[key] = (vector, fields[0][1:] if vector else line[0])
    if now is not None:
        yield now, updates


def _read(path, top, scope, scale, half_period, comment=None, *, signals):
    header, sep, body = path.read_text().partition("$enddefinitions $end")
    check(sep and "$enddefinitions" not in body, "missing or duplicate VCD header")
    check(re.findall(r"\$timescale\s+1\s*(\w+)\s+\$end", header) == [scale],
          "wrong VCD timescale")
    if comment:
        if top == "branches":
            check(comment in header.splitlines(), "missing hierarchical VCD identity")
        for line in header.splitlines():
            if line.startswith("$comment informal trace of "):
                check(line == comment, "wrong VCD property or length")
    return _changes(body, *_declarations(header, top, scope, signals), half_period)


def vcd_rows(path, top, length, goal=None, *, signals=None):
    """InFormal emits exact-width words on rising edges and an empty end marker."""
    comment = f"$comment informal trace of {top}.{goal}: {length} cycles $end" if goal else None
    if signals is None:
        signals = FIELDS[top]
    rows, values = [], {}
    now = None
    for now, changes in _read(path, top, [top], "ns", 5, comment, signals=signals):
        if now == length * 10:
            check(not changes, "off-sample VCD update")
            continue
        rising = now % 10 == 0
        check(changes.pop("clk", None) == (False, str(int(rising))), f"wrong clock edge at {now}")
        check(rising or not changes, "off-sample VCD update")
        for name, (vector, bits) in changes.items():
            size = width(top, name)
            check(vector == (size > 1), f"wrong encoding for {name}")
            values[name] = binary_word(bits, size, name)
        if rising:
            check(set(signals) <= values.keys(), "incomplete initial VCD values")
            rows.append(values.copy())
    check(now == 10 * length and len(rows) == length, "wrong VCD duration")
    return rows


def check_sim_wave(path, top, flags, frames, *, mutant):
    """kirimasim emits shortened vectors and updates registers after the sampling edge."""
    ports = INPUTS[top]
    initial = frames[0][len(ports):]
    state = known_start(top, flags, initial)
    values = {}
    last = len(frames) * 10000
    now = None
    for now, changes in _read(path, top, ["tb", "dut"], "ps", 5000, signals=FIELDS[top]):
        check(now <= last, "extra simulation samples")
        if now == last:
            # $finish shares this slot with tb.clk = 0. The DUT clock may not
            # receive the final falling edge before the simulator closes the VCD.
            check(not changes or changes == {"clk": (False, "0")}, "unexpected terminal update")
            continue
        rising = now % 10000 == 5000
        check(changes.pop("clk", None) == (False, str(int(rising))), f"wrong clock edge at {now}ps")
        t = now // 10000
        inputs = frames[t][:len(ports)]
        for name, (vector, bits) in changes.items():
            size = width(top, name)
            check(vector == (size > 1) and 1 <= len(bits) <= size, f"wrong encoding for {name}")
            if name in ports:
                check(not rising, f"input changed on sampling edge: {name}")
            else:
                check(now == 0 or rising, f"state changed between edges: {name}")
            if now == 0 and name in OUTPUTS[top] and state is None:
                # Ordinary reset tests still require genuine Xs at power-up.
                check(set(bits.lower()) == {"x"}, f"expected uninitialized {name}")
                values[name] = None
            else:
                values[name] = binary_word(bits.zfill(size), size, name)
        check(set(FIELDS[top]) <= values.keys(), "missing replay signal")
        check(tuple(values[name] for name in ports) == inputs, f"wrong replay input at sample {t}")
        if rising:
            state = step(top, flags, t, inputs, state if state is not None else initial)
        elif mutant and t:
            check(state == frames[t][len(ports):], f"replay differs from witness at sample {t}")
        if state is not None:
            check(tuple(values[name] for name in OUTPUTS[top]) == state, f"wrong replay state at {now}ps")
        if "at_start" in values:
            check(values["at_start"] == int(now == 0), f"wrong replay at_start at {now}ps")
    check(now == last, "incomplete simulation waveform")
