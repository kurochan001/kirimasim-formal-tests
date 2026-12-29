# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Negative cases for the independent finite-state certificate checker."""
import copy
import unittest
from unittest.mock import patch

import finite
import invariant_proof as proof
import oracle


def guard():
    signals = {name: dict(width=1, signed=False, left=0, right=0,
                          kind="input" if name in oracle.INPUTS["guard"] else "state")
               for name in ("at_start", *oracle.FIELDS["guard"])}
    return dict(schema="kirimasim-formal/invariant/1", top="guard", backend="native", signals=signals,
                assumptions=["as_initial_reset"], status="INVARIANT_FOUND", depth=8, versions={}, budget={},
                targets=[dict(id="ap_safe", checks=dict(base=dict(status="UNSAT", checked_samples=8),
                                                        exclusion=proof.query("exclusion-0")))],
                search=dict(status="INVARIANT"), invariant=["at_start || at_start == hi"],
                checks=dict(initiation=proof.query("initiation"), closure=proof.query("closure")),
                legal_paths=dict(status="ENDLESS", formula="continuation.smt2"))


class Enumeration(unittest.TestCase):
    def test_reported_first_failure_matches_bounded_reference(self):
        totals = [0, 0]
        self.assertEqual(len(finite.CASES), 36)
        self.assertEqual(len({top for top, _ in finite.CASES.values()}), 13)
        for name, (top, flags) in finite.CASES.items():
            with self.subTest(case=name):
                graph = finite.transitions(top, flags)
                states, failures = finite.reachable(graph)
                _, hits = oracle.reference(top, flags, proof.DEPTH)
                self.assertEqual(failures, {key: hits[key] for key in oracle.ASSERTS[top] if key in hits})
                self.assertTrue(all(dest in states for q in states for dest, _ in graph[q]))
                totals[0] += 0 if failures else len(oracle.ASSERTS[top])
                totals[1] += len(failures)
        self.assertEqual(totals, [52, 22])

    def test_power_up_and_subsequent_reset_are_distinct(self):
        for name, sample in (("reg_priority", 1), ("edge_reset", 3)):
            _, failures = finite.reachable(finite.transitions(*finite.CASES[name]))
            self.assertEqual(failures, {"ap_reset": sample})

    def test_out_of_scope_and_no_legal_continuation(self):
        for name in ("irq_conflict", "irq_locked", "reg_cover", "wide_ok"):
            with self.assertRaisesRegex(ValueError, "reviewed"):
                finite.transitions(*finite.CATALOG[name])
        with patch("oracle.legal", return_value=False), self.assertRaisesRegex(ValueError, "continuation"):
            finite.transitions("irq", ())

    def test_initial_closure_and_exclusion_independently(self):
        graph = finite.transitions("guard", ())
        for clauses, why in ((["!hi"], "initiation"), (["at_start || !lo"], "closure"), ([], "exclusion")):
            with self.subTest(clauses=clauses), self.assertRaisesRegex(ValueError, why):
                finite.prove("guard", graph, clauses)
        self.assertEqual(len(finite.prove("guard", graph, ["at_start || !hi"])["states"]), 6)

    def test_unreachable_mutation_requires_a_strong_enough_candidate(self):
        top, flags = finite.CASES["packed_fsm_hidden"]
        graph = finite.transitions(top, flags)
        self.assertFalse(finite.reachable(graph)[1])
        with self.assertRaisesRegex(ValueError, "exclusion"):
            finite.prove(top, graph, [])
        self.assertEqual(len(finite.prove(top, graph, ["at_start || q <= 2'd1"])["states"]), 6)
        self.assertEqual(finite.reachable(finite.transitions(*finite.CASES["packed_fsm_visible"]))[1],
                         {"ap_next": 3})

    def test_unknown_syntax_inputs_and_truncation_are_rejected(self):
        for term in ("sel", "at_start || sel", "hi || !lo && hi", "hi == 2'd1", "hi <= 1'd2", ""):
            with self.subTest(term=term), self.assertRaises(ValueError):
                finite.accepts("guard", (1, 1, 1), [term])
        with self.assertRaises(ValueError):
            finite.accepts("sign_extend", (0, 0), ["q <= 3'd3"])


class Certificates(unittest.TestCase):
    def test_incomplete_proof_cannot_pass(self):
        good = guard()
        result, traces, files = proof.inspect(good, "guard", ())
        self.assertEqual((result["proven"], traces, len(files)), (("ap_safe",), {}, 4))
        for path, value in [(("invariant",), []), (("targets",), []), (("assumptions",), []), (("helpers",), []),
                            (("checks", "closure", "status"), "UNKNOWN"), (("legal_paths", "status"), "FINITE"),
                            (("targets", 0, "checks", "exclusion", "formula"), "exclusion-1.smt2"),
                            (("targets", 0, "checks", "base", "checked_samples"), 1),
                            (("status",), "INCONCLUSIVE"), (("signals", "at_start", "kind"), "input")]:
            data = copy.deepcopy(good)
            node = data
            for item in path[:-1]:
                node = node[item]
            node[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                proof.inspect(data, "guard", ())

    def test_failure_requires_an_initialized_path_and_no_certificate(self):
        failed = guard()
        failed["status"] = "FAILED"
        rows = [dict(at_start=int(t == 0), rst_n=int(t > 0), sel=1, hi=int(t == 3), lo=int(t >= 2))
                for t in range(4)]
        failed["targets"][0]["checks"] = dict(base=dict(status="SAT", sample=3, checked_samples=4, frames=rows))
        with self.assertRaisesRegex(ValueError, "unexpected proof"):
            proof.inspect(failed, "guard", ("ESCAPE",))
        for field in ("checks", "legal_paths", "invariant", "search"):
            del failed[field]
        result, traces, files = proof.inspect(failed, "guard", ("ESCAPE",))
        self.assertNotIn("proven", result)
        self.assertEqual((result["failures"], len(traces["ap_safe"]), files), ({"ap_safe": 3}, 4, []))
        rows[1]["lo"] = 1
        with self.assertRaisesRegex(ValueError, "transition"):
            proof.inspect(failed, "guard", ("ESCAPE",))
