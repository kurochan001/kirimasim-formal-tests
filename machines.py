# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Generate two RTL encodings of a four-state machine with one binary input."""
from typing import NamedTuple

TOPS = ("packed_fsm", "split_fsm")
GOALS = tuple(f"cp_q{value}" for value in range(4))


class Machine(NamedTuple):
    # Two destination bits per (state, select) pair, low row first.
    table: int
    flip: int | None = None

    def next_state(self, state, sel, *, actual=True):
        bit = 2 * (2 * state + sel)
        table = self.table
        if actual and self.flip is not None:
            table ^= 1 << self.flip
        return (table >> bit) & 3


def encode(top, value):
    return (value,) if top == "packed_fsm" else divmod(value, 2)


def decode(state):
    return state[0] if len(state) == 1 else 2 * state[0] + state[1]


def source(top, machine):
    """Use an if tree for the DUT and destination-grouped predicates for the SVA."""
    if top not in TOPS or not 0 <= machine.table < 65536 or (
            machine.flip is not None and not 0 <= machine.flip < 16):
        raise ValueError("invalid machine")
    packed = top == "packed_fsm"
    outputs = "[1:0] q" if packed else "hi, lo"

    def predicate(state):
        if packed:
            return f"(q == 2'd{state})"
        hi, lo = divmod(state, 2)
        return f"({'hi' if hi else '!hi'} && {'lo' if lo else '!lo'})"

    def assign(value):
        if packed:
            return f"q <= 2'd{value};"
        hi, lo = divmod(value, 2)
        return f"begin hi <= 1'b{hi}; lo <= 1'b{lo}; end"

    lines = ["`timescale 1ns/1ps",
             f"module {top}(input logic clk, rst_n, sel, output logic {outputs});",
             "  logic at_start = 1'b1;", "  always_ff @(posedge clk) begin",
             "    at_start <= 1'b0;", f"    if (!rst_n) {assign(0)}"]
    # Build RTL by unpacking base-4 digits, independent of the oracle's bit slices.
    digits = machine.table
    destinations = []
    for _ in range(8):
        digits, dest = divmod(digits, 4)
        destinations.append(dest)
    predecessors = [[] for _ in range(4)]
    for state in range(4):
        lines.append(f"    else if ({predicate(state)}) begin")
        for sel in (1, 0):
            row = 2 * state + sel
            dest = destinations[row]
            if machine.flip is not None and machine.flip // 2 == row:
                dest ^= 1 if machine.flip % 2 == 0 else 2
            lines.append(f"      {'if (sel)' if sel else 'else'} {assign(dest)}")
            predecessors[destinations[row]].append(
                f"({predicate(state)} && {'sel' if sel else '!sel'})")
        lines.append("    end")
    terms = [f"({predicate(dest)} && $past({' || '.join(preds)}))"
             for dest, preds in enumerate(predecessors) if preds]
    lines.extend(["  end",
                  "  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);",
                  f"  ap_reset: assert property (@(posedge clk) !rst_n |=> {predicate(0)});",
                  "  ap_next: assert property (@(posedge clk) rst_n |=>",
                  "    " + " ||\n    ".join(terms) + ");"])
    for state, goal in enumerate(GOALS):
        lines.append(f"  {goal}: cover property (@(posedge clk) rst_n && {predicate(state)});")
    lines.append("endmodule")
    return "\n".join(lines) + "\n"
