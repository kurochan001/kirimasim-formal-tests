# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""An early stop must be reported honestly. These tests need no checker executables."""
import copy
import itertools
import json
import math
import random
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import budget
import oracle
import pigeon_model
import run

VERSIONS = dict(native="0.1.0", slang="12.2.0", slang_revision="abc", z3="5.3.3")


def frames(top, flags, inputs):
    """Run the reference model from a cleared state."""
    state = (0,) * len(oracle.OUTPUTS[top])
    rows = []
    for t, row in enumerate(inputs):
        rows.append((*row, *state))
        state = tuple(oracle.step(top, flags, t, row, state))
    return rows


def trace(top, rows):
    return [dict(zip(oracle.FIELDS[top], (format(v, f"0{size}b") if (size := oracle.width(top, name)) > 1 else v
                                          for name, v in zip(oracle.FIELDS[top], row)))) for row in rows]


def report(job, props, **extra):
    signals = {}
    for name in oracle.FIELDS[job.top]:
        left, right, signed = oracle.port_type(job.top, name)
        signals[name] = dict(kind="input" if name in oracle.INPUTS[job.top] else "state", signed=signed,
                             width=oracle.width(job.top, name), left=left, right=right)
    return dict(schema="kirimasim-formal/1", backend="native", top=job.top, depth=job.depth,
                assumptions=oracle.assumptions(job.flags), properties=props, signals=signals,
                budget=dict(query_timeout_ms=job.query_ms, total_timeout_s=job.total_s), versions=VERSIONS, **extra)


def prop(key, status, reason, seen, **extra):
    return dict(id=key, kind="cover" if key.startswith("cp_") else "assert", status=status, reason=reason,
                checked_samples=seen, **extra)


class Pigeons(unittest.TestCase):
    def test_principle_by_enumeration(self):
        for pigeons, holes in ((2, 1), (3, 2), (4, 3), (5, 3)):
            self.assertFalse(any(pigeon_model.placed(seat, pigeons, holes) for seat in range(1 << pigeons * holes)))
        for n in (1, 2, 3, 4):
            self.assertEqual(sum(pigeon_model.placed(seat, n, n) for seat in range(1 << n * n)), math.factorial(n))
        # Every pigeon but one has its own hole, whichever hole the last one tries.
        eleven = sum(1 << 11 * p + p for p in range(11))
        self.assertTrue(pigeon_model.placed(eleven, 11, 11))
        for hole in range(11):
            self.assertFalse(pigeon_model.placed(eleven | 1 << 11 * 11 + hole))

    def test_rtl_uses_the_same_size(self):
        source = (run.ROOT / "rtl/pigeons.sv").read_text()
        self.assertEqual(oracle.width("pigeons", "seat"), 132)
        self.assertIn("[131:0] seat", source)
        self.assertIn(f"p < {pigeon_model.PIGEONS};", source)
        self.assertEqual({int(n) for n in re.findall(r"\+: (\d+)\]", source)}, {pigeon_model.HOLES})

    def test_one_seating_represents_all(self):
        rng = random.Random(1)
        for (rst_n, go, seat), state in itertools.product(pigeon_model.STIMULI, itertools.product((0, 1), repeat=2)):
            for flags in ((), ("STUCK_BUSY",)):
                for other in (rng.getrandbits(132), (1 << 132) - 1):
                    self.assertEqual(oracle.step("pigeons", flags, 1, (rst_n, go, seat), state),
                                     oracle.step("pigeons", flags, 1, (rst_n, go, other), state))

    def test_expected_observations(self):
        self.assertEqual(oracle.reference("pigeons", (), 5), ("BOUNDED_SAFE", dict(cp_busy=2)))
        self.assertEqual(oracle.reference("pigeons", ("STUCK_BUSY",), 5),
                         ("FAILED", dict(ap_busy=2, cp_busy=2)))
        self.assertEqual(oracle.violations("pigeons", (1, 0, 0), (1, 0), (0, 1)), {"ap_fit"})

    def test_wide_stimulus_is_sized(self):
        bench = run.testbench("pigeons", [(0, 1, 1 << 131, 0, 0)])
        self.assertIn("seat = 132'h8" + "0" * 32 + ";", bench)
        self.assertIn("go = 1;", bench)


class Reports(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def inspect(self, job, data):
        (self.path / "report.json").write_text(json.dumps(data))
        return budget.inspect(self.path, job)

    def reject(self, job, data, message):
        with self.subTest(message=message), self.assertRaisesRegex((ValueError, KeyError), message):
            self.inspect(job, data)

    def irq(self):
        """The bug is found at sample 2, while the search for ap_hold stops after one sample."""
        job = budget.Job("short-query", "extended", "irq_bug", 4, "irq", ("CLEAR_FIRST",), "native", 1, None)
        rows = trace("irq", frames("irq", job.flags, [(0, 0, 0), (1, 1, 1), (1, 0, 0)]))
        props = [prop("ap_reset", "BOUNDED_SAFE", "bound_exhausted", 4),
                 prop("ap_set", "FAILED", "witness", 3, sample=2, trace=rows),
                 prop("ap_clear", "BOUNDED_SAFE", "bound_exhausted", 4),
                 prop("ap_hold", "INCONCLUSIVE", "query_timeout", 1),
                 prop("cp_both", "COVERED", "witness", 2, sample=1, trace=rows[:2])]
        return job, report(job, props, status="FAILED")

    def test_partial_results_keep_their_evidence(self):
        job, data = self.irq()
        status, traces, unresolved, stopped = self.inspect(job, data)
        self.assertEqual((status, set(traces), unresolved, stopped),
                         ("FAILED", {"ap_set", "cp_both"}, dict(ap_hold=("query_timeout", 1)), None))

    def test_false_claims(self):
        job, good = self.irq()
        for index, change, message in [
                (1, dict(status="INCONCLUSIVE", reason="query_timeout", checked_samples=3), "sample 2 was clear"),
                (1, dict(status="BOUNDED_SAFE", reason="bound_exhausted", checked_samples=4), "sample 2 was clear"),
                (4, dict(status="NOT_REACHED", reason="bound_exhausted", checked_samples=4), "sample 1 was clear"),
                (3, dict(status="BOUNDED_SAFE"), "settled after only 1"),
                (3, dict(checked_samples=4), "wrong completed result"),
                (3, dict(checked_samples=5), "impossible"), (3, dict(checked_samples=True), "impossible"),
                (3, dict(checked_samples=-1), "impossible"), (3, dict(checked_samples=1.0), "impossible"),
                (3, dict(reason="total_timeout"), "unexplained"), (3, dict(reason="unknown"), "unexplained"),
                (3, dict(reason="bound_exhausted"), "unexplained"), (3, dict(reason="inconsistent"), "conflict"),
                (0, dict(reason="witness"), "wrong completed result"), (1, dict(kind="cover"), "property kind"),
                (1, dict(sample=1), "wrong sample"), (1, dict(checked_samples=4), "wrong sample"),
                (1, dict(reason="bound_exhausted"), "wrong sample"), (0, dict(sample=1), "unexpected evidence")]:
            data = copy.deepcopy(good)
            target = data["properties"][index]
            target.update(change)
            if target["status"] not in ("FAILED", "COVERED"):
                for key in {"sample", "trace"} - change.keys():
                    target.pop(key, None)
            self.reject(job, data, message)
        data = copy.deepcopy(good)
        del data["properties"][1]["trace"][0]["pending"]
        self.reject(job, data, "incomplete trace")
        data = copy.deepcopy(good)
        data["properties"][1]["trace"][1]["w1c"] = 0
        self.reject(job, data, "transition")
        data = copy.deepcopy(good)
        del data["properties"][3]
        self.reject(job, data, "inventory")

    def test_header_budget_and_verdict(self):
        job, good = self.irq()
        for change, message in [
                (dict(status="INCONCLUSIVE"), "does not follow"), (dict(status="BOUNDED_SAFE"), "does not follow"),
                (dict(stop_reason="total_timeout"), "stop_reason"), (dict(first_illegal=3), "first_illegal"),
                (dict(depth=5), "header"), (dict(backend="informal"), "header"), (dict(assumptions=[]), "assumption"),
                (dict(budget=dict(query_timeout_ms=3000, total_timeout_s=None)), "effective budget"),
                (dict(budget=dict(query_timeout_ms=True, total_timeout_s=None)), "effective budget"),
                (dict(budget=dict(query_timeout_ms=1)), "effective budget"),
                (dict(versions=dict(VERSIONS, z3="")), "versions"), (dict(versions={}), "versions"),
                (dict(signals=dict(good["signals"], rst_n=dict(good["signals"]["rst_n"], kind="state"))), "kind")]:
            self.reject(job, good | change, message)
        for key in ("budget", "versions", "signals", "status"):
            self.reject(job, {k: v for k, v in good.items() if k != key}, key)

    def test_timeout_never_becomes_a_safe_verdict(self):
        """All covers are hit, so only the open assertion keeps the task undecided."""
        job = budget.Job("short-query", "extended", "irq_ok", 3, "irq", (), "native", 1, None)
        rows = trace("irq", frames("irq", (), [(0, 0, 0), (1, 1, 1)]))
        props = [prop(key, "BOUNDED_SAFE", "bound_exhausted", 3) for key in ("ap_reset", "ap_set", "ap_clear")]
        props += [prop("ap_hold", "INCONCLUSIVE", "query_timeout", 2),
                  prop("cp_both", "COVERED", "witness", 2, sample=1, trace=rows)]
        self.assertEqual(self.inspect(job, report(job, props, status="INCONCLUSIVE"))[0], "INCONCLUSIVE")
        self.reject(job, report(job, props, status="BOUNDED_SAFE"), "does not follow")

    def test_conflict_and_timeout_are_distinct(self):
        flags = ("STOP_2",)
        job = budget.Job("short-query", "prefix", "test", 4, "prefix", flags, "native", 1, None)
        keys = [*oracle.ASSERTS["prefix"], *oracle.COVERS["prefix"]]
        with patch.dict(budget.reference_for.__defaults__[0], {("prefix", flags, 4): ("INCONSISTENT", {})}):
            data = report(job, [prop(key, "INCONCLUSIVE", "inconsistent", 2) for key in keys],
                          status="INCONSISTENT", first_illegal=2)
            self.assertEqual(self.inspect(job, data)[0], "INCONSISTENT")
            self.reject(job, data | dict(first_illegal=3), "first_illegal")
            self.reject(job, data | dict(stop_reason="query_timeout"), "first_illegal")
            self.reject(job, {k: v for k, v in data.items() if k != "first_illegal"}, "missed")
            for seen, message in ((1, "before the conflict"), (3, "impossible")):
                bad = copy.deepcopy(data)
                bad["properties"][0]["checked_samples"] = seen
                self.reject(job, bad, message)
            # The conflict may stay hidden if the search ends first, but it is not a proof of safety.
            open_ = report(job, [prop(key, "INCONCLUSIVE", "query_timeout", 1) for key in keys],
                           status="INCONCLUSIVE", stop_reason="query_timeout")
            self.assertEqual(self.inspect(job, open_)[0], "INCONCLUSIVE")


class Suite(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)

    def test_inventory(self):
        jobs = budget.plan()
        self.assertEqual(len({(job.folder, job.backend) for job in jobs}), len(jobs))
        modes = {mode: sum(job.mode == mode for job in jobs) for mode in dict.fromkeys(job.mode for job in jobs)}
        self.assertEqual(modes, {"complete": 417, "short-query": 417, "short-total": 6,
                                 "hard-query": 2, "hard-total": 2, "hard-fixed": 2})
        self.assertEqual([job.backend for job in jobs[-2:]], ["informal"] * 2)
        accepted, rejected = budget.option_cases()
        self.assertEqual((len(accepted), len(set(rejected)), len(rejected)), (5, 25, 25))
        self.assertFalse({arguments for arguments, _ in accepted} & set(rejected))

    def hard(self, mode="hard-query"):
        job = next(job for job in budget.plan() if (job.mode, job.case) == (mode, "pigeons_busy"))
        parent = self.path / job.folder
        (parent / job.backend).mkdir(parents=True)
        (parent / "design.sv").write_text(run.source_for(job.top, job.flags))
        rows = trace("pigeons", frames("pigeons", job.flags, [(0, 0, 0), (1, 0, 0), (1, 0, 0)]))
        done, reason, extra = ("BOUNDED_SAFE", "bound_exhausted", 5), "query_timeout", {}
        if mode == "hard-total":
            done, reason, extra = ("INCONCLUSIVE", "total_timeout", 4), "total_timeout", dict(stop_reason="total_timeout")
        data = report(job, [prop("ap_reset", *done), prop("ap_busy", "FAILED", "witness", 3, sample=2, trace=rows),
                            prop("ap_fit", "INCONCLUSIVE", reason, 3),
                            prop("cp_busy", "COVERED", "witness", 3, sample=2, trace=rows)], status="FAILED", **extra)
        return job, parent / job.backend / "report.json", data

    def test_hard_search_keeps_evidence_and_respects_the_clock(self):
        for mode, limit, open_goals in (("hard-query", 0.5, 1), ("hard-total", 2, 2)):
            job, path, data = self.hard(mode)
            path.write_text(json.dumps(data))
            status, traces, unresolved = budget.examine(self.path, job, 1, limit + 0.1)
            self.assertEqual((status, set(traces), unresolved), ("FAILED", {"ap_busy", "cp_busy"}, open_goals))
            for code, seconds in ((0, limit), (4, limit), (1, limit / 2), (1, limit + 60)):
                with self.subTest(mode=mode, code=code, seconds=seconds), self.assertRaises(ValueError):
                    budget.examine(self.path, job, code, seconds)
            for index, change in ((2, dict(checked_samples=2)), (2, dict(checked_samples=4)),
                                  (2, dict(status="BOUNDED_SAFE", reason="bound_exhausted", checked_samples=5)),
                                  (3, dict(status="INCONCLUSIVE", reason="query_timeout", checked_samples=2))):
                bad = copy.deepcopy(data)
                bad["properties"][index].update(change)
                if index == 3:
                    del bad["properties"][3]["sample"], bad["properties"][3]["trace"]
                path.write_text(json.dumps(bad))
                with self.subTest(mode=mode, change=change), self.assertRaises(ValueError):
                    budget.examine(self.path, job, 1, limit)

    def test_one_slow_query_must_not_stop_other_goals(self):
        job, path, data = self.hard()
        data["properties"][0] = prop("ap_reset", "INCONCLUSIVE", "query_timeout", 4)
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "other goals"):
            budget.examine(self.path, job, 1, 0.5)

    def test_options(self):
        folder = self.path / "00"
        message = "invalid or unsupported: --query-timeout-ms\n"
        budget.check_option(folder, message, 2, ("--query-timeout-ms", "0"), False)
        for code, log in ((0, message), (4, message), (3, message), (2, "")):
            with self.assertRaises(ValueError):
                budget.check_option(folder, log, code, ("--query-timeout-ms", "0"), False)
        folder.mkdir()
        with self.assertRaises(ValueError):
            budget.check_option(folder, message, 2, ("--query-timeout-ms", "0"), False)

        rows = trace("irq", frames("irq", (), [(0, 0, 0), (1, 1, 1)]))
        props = [dict(id=key, kind="assert", status="BOUNDED_SAFE") for key in oracle.ASSERTS["irq"]]
        props.append(dict(id="cp_both", kind="cover", status="COVERED", sample=1, trace=rows))
        data = dict(schema="kirimasim-formal/1", backend="native", top="irq", depth=2,
                    assumptions=["as_initial_reset"], properties=props, status="BOUNDED_SAFE")
        path = folder / "report.json"
        path.write_text(json.dumps(data))
        budget.check_option(folder, "", 0, (), None)
        limits = dict(budget=dict(query_timeout_ms=3000, total_timeout_s=None), versions=VERSIONS)
        path.write_text(json.dumps(data | limits))
        budget.check_option(folder, "", 0, ("--details",), (3000, None))
        with self.assertRaisesRegex(ValueError, "default output"):
            budget.check_option(folder, "", 0, (), None)
        with self.assertRaisesRegex(ValueError, "effective budget"):
            budget.check_option(folder, "", 0, ("--query-timeout-ms", "5"), (5, None))

    def test_audit_rejects_an_edited_summary(self):
        job, path, data = self.hard()
        path.write_text(json.dumps(data))
        row = dict(mode=job.mode, suite=job.suite, case=job.case, depth=job.depth, backend=job.backend, passed=True,
                   seconds=0.51, exit_code=1, status="FAILED", witnesses=2, unresolved=1)
        summary = dict(scope=budget.SCOPE, failures=0, results=[row], options=[],
                       counts=dict(details=1, rejections=0, witnesses=2, replay_pairs=1))
        with patch("budget.plan", return_value=[job]), patch("budget.option_cases", return_value=([], [])), \
                patch("run.audit_replay") as replay:
            def audit(change=None, **fields):
                (self.path / "summary.json").write_text(json.dumps(
                    summary | (change or {}) | (dict(results=[row | fields]) if fields else {})))
                return budget.audit(self.path)

            self.assertEqual(audit(), summary["counts"])
            self.assertEqual(replay.call_args.args[3], "ap_busy")
            for change in (dict(failures=1), dict(scope="other"), dict(results=[]), dict(options=[{}]),
                           dict(counts=dict(summary["counts"], witnesses=3))):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    audit(change)
            for fields in (dict(passed=False), dict(status="INCONCLUSIVE"), dict(witnesses=1), dict(unresolved=0),
                           dict(exit_code=4), dict(exit_code=True), dict(seconds=0.1), dict(case="pigeons_ok"),
                           dict(error="late")):
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    audit(**fields)
            (path.parent.parent / "design.sv").write_text("module pigeons; endmodule\n")
            with self.assertRaisesRegex(ValueError, "wrong design"):
                audit()


if __name__ == "__main__":
    unittest.main()
