# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Two-state enumeration for reviewed, single-edge designs with one-step assertions."""
import re
from collections import deque
from itertools import product

import machines
import oracle
from evidence import check

# Review the RTL, transition, assumptions and assertion model together before adding a top.
# All outputs are arbitrary at power-up. Only at_start distinguishes time 0 from later samples.
RTL = {
    "guard": "01d85ce73e3788c7d89723f9e7085b12a9ca2aa87f92bb4ff2a90270ae87b30b",
    "irq": "2935e9a040d01c43bcaa3f5dd963464ff4b5f7c584940e1866d05a3c72660aaa",
    "buffer1": "211dc3ceded9ad9ad152ee6df2815bdd09098a81135edd4eb6be8ae2006f33bc",
    "write_reg": "e5b5ba5d1077fa35c03d309fa466532836b604c8b0f6e917af56e472b507a5ef",
    "rise_detector": "2ba21c4f38db6b28c7d24b849e9148737ef6e963f853f10f7eed631a3d4698f6",
    "sign_extend": "980e77a580d66d5e51f9b0a983963f7b25a7f6b474d53dcf26ddf28b0a81c748",
    "asc2": "a4ad5c3376738290140c26546da422811a0cf96b2e27993dfeff4081e1dee824",
    "add2": "13368f6e64947b349de0ef17bb93299a9b3a17425e9c7a466a4d5a354b68e7e2",
    "patch4": "162983c07806fcc09e292f0c1491f4afaddffb45846f4163fa43caea6970455a",
    "occupancy": "a908dc07c3b188979baa71f55a857655b5f6045db2f639e51e2ce6b64e5fca19",
    "counter2": "0267df73c269739ffa8c4f7dbb5fd2cf07ab841ea625f3553659617797551ad0",
}
GENERATOR = "77730a195c8c8d1cfcb2487823e71d6a1a20d9875a7af548d2df0acf33382ff3"
CATALOG = oracle.CASES | oracle.EXTRA_CASES | oracle.VECTOR_CASES
CASES = {name: CATALOG[name] for name in (
    "irq_ok", "irq_bug", "irq_masked", "buffer_ok", "buffer_drop",
    "reg_ok", "reg_priority", "reg_hold", "edge_ok", "edge_repeat", "edge_miss", "edge_reset",
    "sign_ok", "sign_zero", "patch_ok", "patch_clear", "asc_ok", "asc_reverse", "add_ok", "add_xor",
    "count_ok", "count_sat", "count_hold", "count_both", "fifo1_ok", "fifo1_over", "fifo1_swap",
    "fifo3_ok", "fifo3_over", "fifo3_swap",
)}
CASES.update(guard=("guard", ()), escape=("guard", ("ESCAPE",)))
# 0x4444 copies sel to the low bit. Row (3,0) is unreachable, row (1,0) is reachable.
for encoding in machines.TOPS:
    for label, bit in (("hidden", 12), ("visible", 4)):
        CASES[f"{encoding}_{label}"] = encoding, machines.Machine(0x4444, bit)


def literal(top, values, term):
    """Interpret only the printed register predicates needed by this corpus."""
    def scalar(name):
        check(name in values and oracle.width(top, name) == 1, f"expected scalar state: {name}")
        return values[name]

    match = re.fullmatch(r"(\w+) (==|<=) (\d+)'d(\d+)", term)
    if match:
        name, op, width, number = match.groups()
        check(name in values and not oracle.port_type(top, name)[2] and
              int(width) == oracle.width(top, name) and int(number) < 1 << int(width),
              f"invalid unsigned comparison: {term}")
        return values[name] == int(number) if op == "==" else values[name] <= int(number)
    if " == " in term:
        left, right = term.split(" == ")
        return scalar(left) == scalar(right)
    return not scalar(term[1:]) if term.startswith("!") else bool(scalar(term))


def accepts(top, state, clauses):
    values = dict(zip(("at_start", *oracle.OUTPUTS[top]), state, strict=True))
    # Validate even terms that a true disjunct would otherwise short-circuit.
    return all([any([literal(top, values, term) for term in clause.split(" || ")]) for clause in clauses])


def vectors(top, ports):
    return product(*(range(1 << oracle.width(top, name)) for name in ports))


def transitions(top, flags):
    """Build the entire finite graph, including unreachable states used by a candidate."""
    check((top in RTL or top in machines.TOPS) and (top, flags) in CASES.values(), "not a reviewed configuration")
    graph = {}
    for start in (0, 1):
        t = 1 - start
        inputs = [u for u in vectors(top, oracle.INPUTS[top]) if oracle.legal(flags, t, u)]
        check(inputs and (start or any(u[0] for u in inputs)), "no legal continuation out of reset")
        for q in vectors(top, oracle.OUTPUTS[top]):
            edges = []
            for u in inputs:
                successor = oracle.step(top, flags, t, u, q)
                bad = oracle.violations(top, u, q, successor, flags)
                check(bad <= set(oracle.ASSERTS[top]), "unknown assertion")
                edges.append(((0, *successor), bad))
            graph[(start, *q)] = edges
    check(all(dest in graph for edges in graph.values() for dest, _ in edges), "state outside domain")
    return graph


def reachable(graph):
    """Exact first failing observation per target. Stop only at the reachable fixed point."""
    distance = {q: 0 for q in graph if q[0]}
    check(distance, "no initial states")
    queue = deque(distance)
    failures = {}
    while queue:
        q = queue.popleft()
        for dest, bad in graph[q]:
            for target in bad:
                failures.setdefault(target, distance[q] + 1)
            if dest not in distance:
                distance[dest] = distance[q] + 1
                queue.append(dest)
    return distance, failures


def prove(top, graph, clauses):
    """Re-evaluate the proposed invariant, including states outside the reachable set."""
    check(isinstance(clauses, list) and all(isinstance(x, str) for x in clauses), "invalid invariant")
    accepted = {q for q in graph if accepts(top, q, clauses)}
    initial = {q for q in graph if q[0]}
    check(initial and initial <= accepted, "initiation failed")
    count = 0
    for q in sorted(accepted):
        check(graph[q], "missing legal continuation")
        for dest, bad in graph[q]:
            check(dest in accepted, f"closure failed: {q} -> {dest}")
            check(not bad, f"exclusion failed: {q} -> {dest} violates {sorted(bad)}")
            count += 1
    return dict(clauses=clauses, states=sorted(accepted), transitions=count,
                initiation=True, closure=True, exclusion=True)
