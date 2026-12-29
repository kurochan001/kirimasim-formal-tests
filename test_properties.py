# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Attempts worked out by hand, and waveforms that tell every reading of a form apart."""
import copy
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import oracle
import properties as pr
import run
from property_model import (combine, delay, first_match, goto, implies, inv, late_outcomes, lead, negate, outcomes,
                            repeat, sampled, signal, span, throughout, until)

A, B, C, RST = map(signal, ("a", "b", "c", "rst_n"))
# svlang judges these only at the end, although they can be decided earlier.
LATE = {"seq", "seq_gap2", "then_seq", "next_seq", "then_gap2", "then_three", "twice", "next_twice", "twice_twice",
        "range", "if_range", "repeat_range", "then_repeat_range", "first_match", "and", "if_else"}


def wave(**words):
    return [dict(zip(words, map(int, bits))) for bits in zip(*words.values(), strict=True)]


class Attempts(unittest.TestCase):
    def expect(self, form, words, failures, matched=None, cancel=None):
        with self.subTest(form=str(form), **words):
            found = outcomes(form, wave(**words), cancel)
            self.assertEqual(found[0], failures)
            if matched is not None:
                self.assertEqual(found[1], matched)

    def test_implication(self):
        words = dict(a="1010", b="0100")
        self.expect(implies(A, B), words, [0, 2])
        self.expect(implies(A, B, False), words, [3])
        self.expect(implies(A, lead(B, 1)), words, [3])
        # The obligation from sample 2 would fall after the waveform.
        self.expect(implies(A, lead(B, 2)), words, [2])
        self.expect(implies(delay(A, B), C), dict(a="1100", b="0110", c="0100"), [2])

    def test_failure_is_certain_before_the_sequence_would_end(self):
        words = dict(a="0100", b="0000", c="0000")
        self.expect(implies(A, delay(B, C)), words, [1])
        self.expect(implies(A, repeat(B, 2)), words, [1])
        self.expect(implies(A, delay(B, C, 2)), dict(a="0100", b="0100", c="0000"), [3])
        self.expect(delay(A, B), dict(a="101", b="000"), [1, 1])

    def test_disable_counts_from_the_first_through_the_last_sample(self):
        form, cancel = implies(A, lead(B, 2)), inv(RST)
        for reset, failures in (("11111", [3]), ("10111", []), ("11011", []), ("11101", []), ("11110", [3]),
                                ("01111", [3])):
            self.expect(form, dict(a="01000", b="00000", rst_n=reset), failures, cancel=cancel)
        # A decided attempt is over, so a later reset no longer cancels it.
        self.expect(implies(A, delay(B, C)), dict(a="0100", b="0000", c="0000", rst_n="1101"), [1], cancel=cancel)

    def test_sampled_values(self):
        words = dict(a="1111", b="0110")
        for name, failures in (("$past", [1]), ("$stable", [1, 3]), ("$changed", [2]), ("$rose", [2, 3]),
                               ("$fell", [1, 2])):
            self.expect(implies(A, sampled(name, B), False), words, failures)
        with self.assertRaises(ValueError):
            outcomes(sampled("$rose", A), wave(a="01"))

    def test_sequences_of_varying_length(self):
        words = dict(a="1000", b="0110", c="0010")
        self.expect(delay(A, B, 1, 2), words, [1, 2, 3], [1])
        self.expect(implies(delay(A, B, 1, 2), C), words, [1])
        self.expect(implies(first_match(delay(A, B, 1, 2)), C), dict(words, c="0100"), [])
        self.expect(implies(delay(A, B, 1, 2), C), dict(words, c="0100"), [2])
        self.expect(implies(delay(A, B, 1, None), C), dict(a="1000", b="0001", c="0000"), [3])
        self.expect(implies(delay(A, goto(B)), C), dict(a="1000", b="0011", c="0001"), [2])
        self.expect(implies(throughout(B, delay(A, C, 2)), A), dict(a="1000", b="1110", c="0010"), [2])
        self.expect(implies(throughout(B, delay(A, C, 2)), A), dict(a="1000", b="1010", c="0010"), [])

    def test_combined_sequences_and_properties(self):
        words = dict(a="100", b="110", c="011")
        self.expect(implies(combine("seq_and", delay(A, B), delay(B, C, 2)), A), words, [2])
        self.expect(implies(combine("intersect", delay(A, B), delay(B, C, 2)), A), words, [])
        # The attempt is over at its first failure, so the match at sample 2 adds nothing.
        self.expect(implies(combine("seq_or", delay(A, B), delay(B, C, 2)), A), words, [1])
        self.expect(negate(delay(A, B)), words, [1])
        self.expect(until(A, B), dict(a="1101", b="0000"), [2, 2, 2])

    def test_late_judgement(self):
        form, words = implies(A, delay(B, C)), dict(a="0100", b="0000", c="0000", rst_n="1101")
        self.assertEqual(span(form), 1)
        self.assertEqual(late_outcomes(form, wave(**words))[0], [2])
        self.assertEqual(late_outcomes(form, wave(**words), inv(RST))[0], [])
        self.assertEqual(late_outcomes(form, wave(**words)[:2])[0], [])
        self.assertEqual(late_outcomes(delay(A, B, 1, 2), wave(a="1000", b="0100"))[1], [2])
        self.assertIsNone(span(delay(A, B, 1, None)))


class PropertySuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {name: flags for name, (_, flags) in pr.catalog().items()}
        cls.keys = [name + suffix for name in pr.FORMS for suffix in ("", "_off")]

    def test_inventory(self):
        self.assertEqual(sorted(self.cases), sorted(key + end for key in self.keys for end in ("_ok", "_bug")))
        plan = run.matrix("properties")
        expected = run.expectations(plan)
        for backend, counts in (("native", {"BOUNDED_SAFE": 98, "FAILED": 98}),
                                ("informal", {"BOUNDED_SAFE": 96, "INCONCLUSIVE": 2, "FAILED": 98})):
            self.assertEqual(Counter(run.outcome(backend, top, flags, depth, expected[name, depth])[0]
                                     for name, depth, top, flags in plan), counts)
        self.assertFalse(any(run.rejects("properties", "native", top, flags) for *_, top, flags in plan))
        self.assertEqual(sum(run.rejects("properties", "native", top, flags, legacy_native=True)
                             for *_, top, flags in plan), 80)

    def test_waveforms(self):
        for key in self.keys:
            good, bad = self.cases[key + "_ok"], self.cases[key + "_bug"]
            with self.subTest(form=key):
                self.assertEqual(oracle.control_flags(bad), good)
                self.assertTrue(all(not failures and matched for failures, matched in pr.results(good)))
                self.assertGreaterEqual(sum(bool(failures) for failures, _ in pr.results(bad)), 2)
                self.assertIn("0", good.reset[1:])

    def test_each_reading_changes_a_verdict(self):
        # These pairs have the same first failure on every waveform.
        same = {"repeat_range": {"misreading 2"}, "intersect": {"misreading 4", "misreading 5"},
                "until": {"misreading 0"}}
        for key in self.keys:
            name, disable = key.removesuffix("_off"), key.endswith("_off")
            waves = [pr.waveform([flags.bits(lane, x) for x in "abc"], flags.reset)
                     for flags in (self.cases[key + "_ok"], self.cases[key + "_bug"]) for lane in range(pr.LANES)]
            missing = {reading[0] for reading in pr.readings(name, disable)} - pr.told_apart(name, disable, waves)
            expected = same.get(name, set())
            # In "range" only the cover can be decided early.
            if name not in LATE or name == "range":
                expected = expected | ({"late", "lost"} if disable else {"late"})
            with self.subTest(form=key):
                self.assertEqual(missing, expected)

    def test_known_fork_differences(self):
        differing = {name for name, flags in self.cases.items()
                     if pr.reference(run.view("informal", flags), 7) != pr.reference(flags, 7)}
        self.assertEqual({name.rsplit("_", 1)[0].removesuffix("_off") for name in differing}, LATE)
        self.assertEqual(len(differing), 42)
        self.assertEqual(run.view("native", self.cases["seq_bug"]), self.cases["seq_bug"])

    def test_evidence(self):
        flags = self.cases["then_seq_bug"]
        status, first = oracle.reference("waves", flags, 7)
        names = (*pr.INPUTS, *pr.STATE)

        def trace(sample):
            rows = [(int(flags.reset[t]), *pr.state(flags, t)) for t in range(sample + 1)]
            return [dict(zip(names, row)) | {"n": format(row[1], "03b")} for row in rows]
        signals = {name: dict(width=3 if name == "n" else 1, signed=False, left=2 if name == "n" else 0, right=0)
                   for name in names}
        properties = [dict(id=key, kind="assert" if key in pr.ASSERTS else "cover")
                      | (dict(status="FAILED" if key in pr.ASSERTS else "COVERED", sample=first[key],
                              trace=trace(first[key])) if key in first
                         else dict(status="BOUNDED_SAFE" if key in pr.ASSERTS else "NOT_REACHED"))
                      for key in (*pr.ASSERTS, *pr.COVERS)]
        report = dict(schema="kirimasim-formal/1", backend="native", top="waves", depth=7, status=status,
                      assumptions=["as_rst"], signals=signals, properties=properties)
        failing = next(i for i, p in enumerate(properties) if p["status"] == "FAILED")

        def inspect(change=lambda report: None):
            data = copy.deepcopy(report)
            change(data)
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "report.json").write_text(json.dumps(data))
                return run.inspect(Path(tmp), "native", "waves", flags, 7, status, first)

        self.assertEqual(set(inspect()), set(first))

        def flip_start(data):
            row = data["properties"][failing]["trace"][0]
            row["a3"] = 1 - row["a3"]

        def flip_reset(data):
            row = data["properties"][failing]["trace"][-1]
            row["rst_n"] = 1 - row["rst_n"]

        def later(data):
            data["properties"][failing]["sample"] += 1

        for change in (flip_start, flip_reset, later):
            with self.subTest(change=change.__name__), self.assertRaises(ValueError):
                inspect(change)


if __name__ == "__main__":
    unittest.main()
