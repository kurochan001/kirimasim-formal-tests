# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Evaluate SystemVerilog expressions by the size and sign rules of IEEE 1800, clause 11."""
import operator
import random
from functools import lru_cache
from typing import NamedTuple

WIDTH = 4
LANES = ("q0", "q1", "q2", "q3")
INPUTS = ("rst_n", "a", "b")
ASSERTS = ("ap_reset", *(f"ap_{lane}" for lane in LANES))
COVERS = tuple(f"cp_{lane}" for lane in LANES)
# Raw input bits, read either as unsigned ports or through signed copies.
LEAVES = {"a": (3, False), "b": (2, False), "sa": (3, True), "sb": (2, True)}

ARITHMETIC = {"+": operator.add, "-": operator.sub, "*": operator.mul, "&": operator.and_,
              "|": operator.or_, "^": operator.xor, "~^": lambda x, y: ~(x ^ y)}
COMPARE = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
           "==": operator.eq, "!=": operator.ne}
SHIFTS = ("<<", ">>", "<<<", ">>>")
REDUCE = {"&": lambda v, n: v == (1 << n) - 1, "|": lambda v, n: v != 0, "^": lambda v, n: v.bit_count() % 2,
          "~&": lambda v, n: v != (1 << n) - 1, "~|": lambda v, n: v == 0, "~^": lambda v, n: not v.bit_count() % 2,
          "!": lambda v, n: v == 0}
# Keep the original generator stable as checker support changes.
EXTENDED_OPS = {*SHIFTS, "*", "/", "%"}


class Expr(NamedTuple):
    """kind is leaf, const, unary, reduce, binary, compare, logic, shift, cond, concat, repeat or cast."""
    kind: str
    op: str
    args: tuple = ()

    def __str__(self):
        args = [str(arg) for arg in self.args]
        if self.kind in ("leaf", "const"):
            return self.op
        if self.kind in ("unary", "reduce"):
            return f"({self.op}{args[0]})"
        if self.kind == "cond":
            return f"({args[0]} ? {args[1]} : {args[2]})"
        if self.kind == "concat":
            return "{" + ", ".join(args) + "}"
        if self.kind == "repeat":
            return f"{{{self.op}{{{args[0]}}}}}"
        if self.kind == "cast":
            return f"{self.op}({args[0]})"
        return f"({args[0]} {self.op} {args[1]})"


def leaf(name):
    return Expr("leaf", name)


def const(size, value, signed=False):
    return Expr("const", f"{size}'{'s' if signed else ''}d{value}")


def constant(text):
    size, digits = text.split("'")
    signed = digits.startswith("s")
    return int(size), signed, int(digits.lstrip("sd"))


def operators(e):
    yield e.op
    for arg in e.args:
        yield from operators(arg)


def size(e):
    """The self-determined width, before the surrounding expression can widen it."""
    if e.kind == "leaf":
        return LEAVES[e.op][0]
    if e.kind == "const":
        return constant(e.op)[0]
    if e.kind in ("reduce", "compare", "logic"):
        return 1
    if e.kind in ("unary", "shift"):
        return size(e.args[0])
    if e.kind == "cond":
        return max(size(e.args[1]), size(e.args[2]))
    if e.kind == "concat":
        return sum(map(size, e.args))
    if e.kind == "repeat":
        return int(e.op) * size(e.args[0])
    if e.kind == "cast":
        return 8 if e.op == "byte'" else int(e.op[:-1]) if e.op[0].isdigit() else size(e.args[0])
    return max(map(size, e.args))


def signed(e):
    """One unsigned operand makes the whole expression unsigned."""
    if e.kind == "leaf":
        return LEAVES[e.op][1]
    if e.kind == "const":
        return constant(e.op)[1]
    if e.kind in ("reduce", "compare", "logic", "concat", "repeat"):
        return False
    if e.kind in ("unary", "shift"):
        return signed(e.args[0])
    if e.kind == "cond":
        return signed(e.args[1]) and signed(e.args[2])
    if e.kind == "cast":
        return signed(e.args[0]) if e.op[0].isdigit() else e.op in ("$signed", "byte'")
    return all(map(signed, e.args))


def number(bits, width, is_signed):
    return bits - (1 << width) if is_signed and bits >> width - 1 else bits


def resize(bits, old, new, is_signed):
    return number(bits, old, is_signed) & (1 << new) - 1


def value(e, env, width=None, is_signed=None):
    """Bits of e after the context has imposed its width and signedness on the operands."""
    own = size(e)
    if width is None:
        width, is_signed = own, signed(e)
    args = e.args
    if e.kind == "unary":
        v = value(args[0], env, width, is_signed)
        return {"+": v, "-": -v, "~": ~v}[e.op] & (1 << width) - 1
    if e.kind == "binary":
        x, y = (value(arg, env, width, is_signed) for arg in args)
        if e.op in "/%":
            x, y = number(x, width, is_signed), number(y, width, is_signed)
            quotient = abs(x) // abs(y) * (-1 if (x < 0) != (y < 0) else 1)
            result = quotient if e.op == "/" else x - y * quotient
        else:
            result = ARITHMETIC[e.op](x, y)
        return result & (1 << width) - 1
    if e.kind == "shift":
        # The amount is self-determined and always unsigned.
        x, count = value(args[0], env, width, is_signed), value(args[1], env)
        if e.op in ("<<", "<<<"):
            return x << count & (1 << width) - 1
        # The context decides whether >>> copies the sign bit.
        return number(x, width, is_signed and e.op == ">>>") >> count & (1 << width) - 1
    if e.kind == "cond":
        return value(args[1] if value(args[0], env) else args[2], env, width, is_signed)

    # Every remaining form evaluates its operands on their own, then extends the result.
    if e.kind == "leaf":
        bits = env[e.op[-1]]
    elif e.kind == "const":
        bits = constant(e.op)[2]
    elif e.kind == "reduce":
        bits = int(REDUCE[e.op](value(args[0], env), size(args[0])))
    elif e.kind == "compare":
        common, both = max(map(size, args)), all(map(signed, args))
        bits = int(COMPARE[e.op](*(number(value(arg, env, common, both), common, both) for arg in args)))
    elif e.kind == "logic":
        x, y = (bool(value(arg, env)) for arg in args)
        bits = int(x and y if e.op == "&&" else x or y)
    elif e.kind in ("concat", "repeat"):
        bits = 0
        for arg in args * (int(e.op) if e.kind == "repeat" else 1):
            bits = bits << size(arg) | value(arg, env)
    else:
        # A cast acts like an assignment to a variable of its width or type [6.24.1].
        inner = max(own, size(args[0]))
        bits = value(args[0], env, inner, signed(args[0])) & (1 << own) - 1
    return resize(bits, own, width, is_signed)


def assigned(e, a, b):
    """Assignment widens the right side to the target, or truncates it at the end."""
    width = max(WIDTH, size(e))
    return value(e, dict(a=a, b=b), width, signed(e)) & (1 << WIDTH) - 1


def table(e):
    return tuple(assigned(e, a, b) for a in range(8) for b in range(4))


class Lanes(NamedTuple):
    """Four registered expressions, with at most one replaced by a coding mistake."""
    specs: tuple
    fault: tuple | None = None

    def designs(self):
        lane, wrong = self.fault or (None, None)
        return tuple(wrong if i == lane else e for i, e in enumerate(self.specs))


tables = lru_cache(maxsize=None)(table)


def step(flags, inputs):
    rst_n, a, b = inputs
    return tuple(tables(e)[4 * a + b] if rst_n else 0 for e in flags.designs())


def violations(flags, inputs, new):
    rst_n, a, b = inputs
    if not rst_n:
        return {"ap_reset"} if any(new) else set()
    return {f"ap_{lane}" for lane, e, q in zip(LANES, flags.specs, new) if q != tables(e)[4 * a + b]}


def covers(flags, inputs, state):
    """Each lane must show its largest value, which rules out a register stuck at 0."""
    if inputs[0]:
        yield from (f"cp_{lane}" for lane, e, q in zip(LANES, flags.specs, state) if q == max(tables(e)))


def uses_extended(expressions):
    return any(EXTENDED_OPS.intersection(operators(e)) for e in expressions)


def variable_divisor(e):
    """All divisors in the catalog are nonzero. Native requires constant ones."""
    if e.op in ("/", "%") and set(LEAVES).intersection(operators(e.args[1])):
        return True
    return any(variable_divisor(arg) for arg in e.args)


def source(flags):
    """The checks list input values per result and use only ==, && and ||."""
    lines = ["`timescale 1ns/1ps",
             "module expr(input logic clk, rst_n, input logic [2:0] a, input logic [1:0] b,",
             f"            output logic [{WIDTH - 1}:0] {', '.join(LANES)});",
             "  logic at_start = 1'b1;", "  logic signed [2:0] sa;", "  logic signed [1:0] sb;",
             "  assign sa = a;", "  assign sb = b;", "  always_ff @(posedge clk) begin", "    at_start <= 1'b0;",
             "    if (!rst_n) begin", *(f"      {lane} <= {WIDTH}'d0;" for lane in LANES), "    end else begin",
             *(f"      {lane} <= {e};" for lane, e in zip(LANES, flags.designs())), "    end", "  end",
             "  as_initial_reset: assume property (@(posedge clk) !at_start || !rst_n);",
             "  ap_reset: assert property (@(posedge clk) !rst_n |=> "
             + " && ".join(f"{lane} == {WIDTH}'d0" for lane in LANES) + ");"]
    for lane, e in zip(LANES, flags.specs):
        groups = {}
        for index, result in enumerate(tables(e)):
            groups.setdefault(result, []).append(f"(a == 3'd{index // 4} && b == 2'd{index % 4})")
        lines.append(f"  ap_{lane}: assert property (@(posedge clk) rst_n |=>")
        lines.append(" ||\n".join(f"    ({lane} == {WIDTH}'d{result} && $past({' || '.join(inputs)}))"
                                  for result, inputs in groups.items()) + ");")
        lines.append(f"  cp_{lane}: cover property (@(posedge clk) rst_n && {lane} == {WIDTH}'d{max(groups)});")
    return "\n".join([*lines, "endmodule"]) + "\n"


# Operators that are easy to confuse, and that share a kind so the syntax stays valid.
CONFUSED = {"unary": ("-", "~"), "reduce": tuple(REDUCE), "compare": tuple(COMPARE), "logic": ("&&", "||"),
            "shift": SHIFTS, "binary": (*ARITHMETIC, "/", "%")}
SIGN_TWIN = {"a": "sa", "sa": "a", "b": "sb", "sb": "b"}


def mistakes(e):
    """Every version with one wrong operator or one operand of the other signedness."""
    if e.kind == "leaf":
        yield leaf(SIGN_TWIN[e.op])
    for op in CONFUSED.get(e.kind, ()):
        # Swapping in a division could divide by zero.
        if op != e.op and op not in "/%":
            yield e._replace(op=op)
    for i, arg in enumerate(e.args):
        for wrong in mistakes(arg):
            yield e._replace(args=(*e.args[:i], wrong, *e.args[i + 1:]))


def random_tree(rng, depth, extended):
    if not depth or rng.random() < 0.12:
        if rng.random() < 0.8:
            return leaf(rng.choice(list(LEAVES)))
        width, is_signed = rng.randint(2, 4), rng.random() < 0.5
        return const(width, rng.randrange(1 << width - is_signed), is_signed)
    kinds = ["unary", "reduce", "binary", "binary", "compare", "logic", "cond", "concat", "repeat", "cast"]
    kind = rng.choice(kinds + ["shift", "shift", "divide", "$signed"] * extended)
    args = tuple(random_tree(rng, depth - 1, extended)
                 for _ in range({"unary": 1, "reduce": 1, "repeat": 1, "cast": 1, "$signed": 1, "cond": 3}.get(kind, 2)))
    if kind == "divide":
        return divide(rng.choice("/%"), *args)
    if kind == "$signed":
        return Expr("cast", kind, args)
    ops = {"unary": "-~", "reduce": list(REDUCE), "compare": list(COMPARE), "logic": ("&&", "||"), "cond": ("?:",),
           "concat": ("{}",), "repeat": ("2",), "cast": ("$unsigned", "2'", "3'", "5'", "byte'"), "shift": SHIFTS,
           "binary": [op for op in ARITHMETIC if extended or op != "*"]}
    return Expr(kind, rng.choice(ops[kind]), args)


def divide(op, x, y):
    """Setting the lowest bit keeps the divisor away from zero, whose result is X."""
    return Expr("binary", op, (x, Expr("binary", "|", (y, const(2, 1, signed(y))))))


def visible(wrong, e):
    """A mistake must change some result. Dividing by zero gives X, so it is left out."""
    try:
        return size(wrong) <= 16 and tables(wrong) != tables(e)
    except ZeroDivisionError:
        return False


def usable(e):
    return size(e) <= 16 and any(tables(e))


def random_lanes(rng, extended):
    lanes = []
    while len(lanes) < len(LANES):
        e = random_tree(rng, rng.choice((2, 3)), extended)
        needed = extended and not lanes
        if usable(e) and e.kind not in ("leaf", "const") and (
                not needed or uses_extended((e,))):
            lanes.append(e)
    return tuple(lanes)


def catalog():
    a, b, sa, sb = map(leaf, LEAVES)
    pairs = ((a, b), (a, sb), (sa, b), (sa, sb))
    names = {"+": "add", "-": "sub", "*": "mul", "&": "and", "|": "or", "^": "xor", "~^": "xnor", "/": "div",
             "%": "mod", "<": "lt", "<=": "le", ">": "gt", ">=": "ge", "==": "eq", "!=": "ne", "<<": "shl",
             ">>": "shr", "<<<": "ashl", ">>>": "ashr", "&&": "land", "||": "lor"}
    lanes = {}
    for kind, ops in (("binary", ARITHMETIC), ("compare", COMPARE), ("logic", ("&&", "||")), ("shift", SHIFTS)):
        for op in ops:
            lanes[names[op]] = tuple(Expr(kind, op, pair) for pair in pairs)
    for op in "/%":
        # sb | 1 is only 1 or -1, so a constant shows signed division rounding toward zero.
        lanes[names[op]] = (*(divide(op, *pair) for pair in pairs[:3]), Expr("binary", op, (sa, const(3, 3, True))))
    for op, name in (("-", "neg"), ("~", "inv")):
        lanes[name] = tuple(Expr("unary", op, (x,)) for x in (a, sa, b, sb))
    for op, name in zip(REDUCE, ("rand", "ror", "rxor", "rnand", "rnor", "rxnor", "not")):
        lanes["r_" + name] = tuple(Expr("reduce", op, (x,)) for x in (a, sa, b, sb))

    def add(x, y):
        return Expr("binary", "+", (x, y))

    def cast(op, x):
        return Expr("cast", op, (x,))
    # The same sum keeps or loses its carry depending on what surrounds it.
    lanes["carry"] = (add(a, b), Expr("concat", "{}", (add(a, b),)), cast("3'", add(a, b)), cast("5'", add(a, b)))
    lanes["compare_width"] = tuple(Expr("compare", ">", (add(a, b), limit)) for limit in
                                   (const(3, 6), const(4, 6), const(3, 2, True), const(4, 2, True)))
    # An unsigned neighbor changes how sa is extended, even in a branch that is not taken.
    lanes["choose"] = tuple(Expr("cond", "?:", (Expr("reduce", "|", (b,)), x, y)) for x, y in
                            ((sa, sb), (sa, b), (sb, a), (const(2, 1), sa)))
    lanes["repeat"] = (Expr("repeat", "2", (b,)), Expr("repeat", "2", (sb,)), Expr("concat", "{}", (sb, b)),
                       add(Expr("concat", "{}", (sb,)), sa))
    lanes["unsigned"] = (cast("$unsigned", sa), add(cast("$unsigned", sa), sb), add(sa, sb), cast("3'", sb))
    # byte is signed, but the sign of the operand decides how it is widened.
    lanes["byte"] = (cast("byte'", a), cast("byte'", sa), Expr("compare", ">", (cast("byte'", a), sb)),
                     Expr("compare", ">", (cast("byte'", add(a, b)), const(4, 7))))
    # >>> copies the sign only if the entire expression is signed.
    shifted = Expr("shift", ">>>", (sa, const(2, 1)))
    lanes["ashr_context"] = (shifted, add(shifted, b), add(shifted, sb), cast("$unsigned", shifted))
    lanes["signed"] = (cast("$signed", a), add(cast("$signed", a), sb), add(cast("$signed", a), b),
                       Expr("compare", "<", (cast("$signed", a), sb)))
    for prefix, count, extended in (("mix", 24, False), ("mixx", 12, True)):
        for i in range(count):
            lanes[f"{prefix}{i:02}"] = random_lanes(random.Random(f"{prefix}-{i}"), extended)

    cases = {}
    for name, specs in lanes.items():
        cases[f"{name}_ok"] = ("expr", Lanes(specs))
        rng = random.Random(name)
        faults = [(i, wrong) for i, e in enumerate(specs) for wrong in dict.fromkeys(mistakes(e))
                  if visible(wrong, e)
                  and (not uses_extended((wrong,)) or uses_extended(specs))]
        cases[f"{name}_bug"] = ("expr", Lanes(specs, rng.choice(faults)))
    return cases


CASES = catalog()
