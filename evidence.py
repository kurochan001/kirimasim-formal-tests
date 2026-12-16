# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Decode the pinned InFormal waveforms and native JSON evidence."""
from oracle import FIELDS, WIDTHS, width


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
    """D4 table for the current unsigned descending ports."""
    check(isinstance(signals, dict) and set(FIELDS[top]) <= signals.keys()
          and signals.keys() <= {*FIELDS[top], "at_start"}, "incorrect signal inventory")
    for name, meta in signals.items():
        size = width(top, name)
        check(isinstance(meta, dict) and meta.get("signed") is False
              and all(type(meta.get(key)) is int and meta[key] == expected
                      for key, expected in (("width", size), ("left", size - 1), ("right", 0))),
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


def vcd_rows(path, top, length, goal=None):
    """Read the fixed 10 ns cycle dialect, including its empty end marker."""
    symbols, values, rows = {}, {}, []
    declared, changes = set(), set()
    active = []
    now = clock = None
    defined = False
    for raw in path.read_text().splitlines():
        line = raw.strip()
        fields = line.split()
        if not fields:
            continue
        if line.startswith("$comment informal trace of ") and goal is not None:
            check(line == f"$comment informal trace of {top}.{goal}: {length} cycles $end",
                  "wrong VCD property or length")
        elif fields[0] == "$scope":
            check(not defined and len(fields) == 4, "invalid VCD scope")
            active.append(fields[2])
        elif fields[0] == "$upscope":
            check(active and not defined, "unmatched VCD upscope")
            active.pop()
        elif fields[0] == "$enddefinitions":
            check(not defined and not active, "invalid VCD definitions")
            defined = True
        elif fields[0] == "$var":
            check(not defined and len(fields) >= 6, "invalid VCD declaration")
            symbol, name = fields[3:5]
            check(symbol not in declared, "duplicate VCD symbol")
            declared.add(symbol)
            if active != [top]:
                continue
            # The writer also emits a reg called clk for the model input.
            if name == "clk" and fields[1] == "wire":
                check(clock is None and fields[2] == "1" and fields[5:] == ["$end"],
                      "invalid VCD clock")
                clock = symbol
            elif name in (*FIELDS[top], "at_start"):
                size = width(top, name)
                suffix = ["$end"] if size == 1 else [f"[{size-1}:0]", "$end"]
                check(fields[2] == str(size) and fields[5:] == suffix, f"wrong VCD range for {name}")
                check(name not in symbols.values(), "duplicate VCD field")
                symbols[symbol] = name
        elif line.startswith("#"):
            check(defined and clock is not None, "missing VCD header or clock")
            if now is not None:
                check(clock in changes, f"missing clock edge at {now}")
                if now % 10 == 0:
                    check(set(values) == set(symbols.values()), "incomplete initial VCD values")
                    rows.append(values.copy())
            changes.clear()
            stamp = int(line[1:])
            check(stamp == (0 if now is None else now + 5), f"unexpected VCD timestamp {stamp}")
            now = stamp
        elif not line.startswith("$"):
            is_word = line[0] in "bBrR"
            symbol = fields[-1] if is_word else line[1:]
            check(symbol in declared and now is not None and now < 10 * length,
                  f"invalid VCD update: {line}")
            if symbol not in symbols and symbol != clock:
                continue
            check(symbol not in changes, "repeated VCD update")
            changes.add(symbol)
            if symbol == clock:
                check(line[0] == ("1" if now % 10 == 0 else "0"), "wrong clock level")
                continue
            check(now % 10 == 0, "off-sample VCD update")
            name = symbols[symbol]
            size = width(top, name)
            if size == 1:
                check(not is_word and line[0] in "01", f"invalid scalar {name}")
                values[name] = int(line[0])
            else:
                check(line[0] in "bB" and len(fields) == 2, f"invalid vector {name}")
                values[name] = binary_word(fields[0][1:], size, name)
    check(not active and set(FIELDS[top]) <= set(symbols.values()), "incomplete VCD")
    check(now == 10 * length and len(rows) == length, "wrong VCD duration")
    return rows
