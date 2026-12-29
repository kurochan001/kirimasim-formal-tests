# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""The last permissible observation is sample 255, one edge after the trigger."""
import argparse
import unittest

import run


class Bounds(unittest.TestCase):
    def test_supported_depths_only(self):
        self.assertEqual(list(run.depth_range("2")), [2])
        self.assertEqual(list(run.depth_range("255..256")), [255, 256])
        depths = run.depth_range("2..256")
        self.assertEqual(len(depths), 255)
        self.assertEqual(len(run.matrix("bounds", depths)), 510)
        self.assertEqual(len(run.matrix("extended", depths)), 3825)
        for bad in ("", "1", "257", "-2", "2.0", "3..2", "0..4", "2..257", "3..", "..4", "2,3"):
            with self.subTest(raw=bad), self.assertRaises(argparse.ArgumentTypeError):
                run.depth_range(bad)

    def test_last_trigger_and_last_observation(self):
        for name, depth, top, flags in run.matrix("bounds"):
            with self.subTest(name=name, depth=depth):
                status = "INCONCLUSIVE"
                hits = {"cp_before": 254} if depth >= 255 else {}
                if depth == 256:
                    if name == "timer_skip":
                        status = "FAILED"
                        hits["ap_last"] = 255
                    else:
                        status = "BOUNDED_SAFE"
                        hits["cp_last"] = 255
                self.assertEqual(run.reference(top, flags, depth), (status, hits))

    def test_last_edge_and_wrap_in_the_model(self):
        def bits(n):
            return tuple(map(int, f"{n:08b}"[::-1]))

        for n in range(256):
            self.assertEqual(run.step("timer", (), n, (1,), bits(n)), bits((n + 1) % 256))
            self.assertEqual(run.step("timer", (), n, (0,), bits(n)), bits(0))
            after = run.step("timer", ("SKIP_LAST",), n, (1,), bits(n))
            self.assertEqual(run.violations("timer", (1,), bits(n), after),
                             {"ap_last"} if n == 253 else set())

    def test_last_diagnostic_cannot_shift_by_one(self):
        frames = [(1, *map(int, f"{n:08b}"[::-1])) for n in range(254)]
        frames.insert(0, (0,) * 9)
        frames.append((1,) * 9)
        flags = ("SKIP_LAST",)
        src = run.source_for("timer", flags)
        line = next(i for i, s in enumerate(src.splitlines(), 1) if "ap_last:" in s)
        msg = f"kirimasim: info: kirimasim 0.7.4\ndut.sv:{line}: error: Assertion failed [tb.dut @ 2555000ps]"
        run.check_failures(msg, src, "timer", frames, "ap_last", flags)
        with self.assertRaisesRegex(ValueError, "violations"):
            run.check_failures(msg.replace("2555000", "2545000"), src, "timer", frames, "ap_last", flags)
