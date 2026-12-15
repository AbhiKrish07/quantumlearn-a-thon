"""Offline regression coverage for the historical comparison harness."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import phase8


class Phase8Benchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = (phase8.ROOT / "sim.py").read_bytes()
        cls.result = phase8.run(repetitions=5, warmup=1)

    def test_historical_shot_regression_is_visible(self):
        old = self.result["correctness"]["baseline"]["noisy_shots"]
        new = self.result["correctness"]["current"]["noisy_shots"]
        self.assertEqual(old["returned_shots"], 900)
        self.assertFalse(old["passed"])
        self.assertEqual(new["returned_shots"], 1024)
        self.assertTrue(new["passed"])
        self.assertTrue(old["seed_reproducible"])

    def test_theory_routing_and_real_vqc_gradients(self):
        for side in ("baseline", "current"):
            checks = self.result["correctness"][side]
            self.assertEqual(len(checks["theory"]), 13)
            for group in ("theory", "transpilation"):
                for name, row in checks[group].items():
                    with self.subTest(side=side, group=group, case=name):
                        self.assertTrue(row["passed"], row)
            qml = checks["qml_gradient"]
            self.assertEqual(len(qml["parameter_shift"]), 8)
            self.assertGreater(max(abs(x) for x in qml["parameter_shift"]), 0.01)
            self.assertTrue(qml["passed"], qml)

    def test_comparison_detects_phase_and_normalization_errors(self):
        ref = np.array([1, 1j]) / np.sqrt(2)
        self.assertTrue(phase8.compare_state(1j * ref, ref)["passed"])
        self.assertFalse(phase8.compare_state(ref.conj(), ref)["passed"])
        self.assertFalse(phase8.compare_state(2 * ref, ref)["passed"])

    def test_timing_metadata_and_checkout_preservation(self):
        self.assertEqual(self.before, (phase8.ROOT / "sim.py").read_bytes())
        meta = self.result["metadata"]
        self.assertTrue(meta["baseline_commit"].startswith("bf72df5"))
        self.assertTrue(meta["working_sim_unchanged_during_run"])
        self.assertEqual(len(meta["sim_sha256"]["baseline"]), 64)
        for workload in self.result["latency"].values():
            for side in ("baseline", "current"):
                row = workload[side]
                self.assertEqual(len(row["samples_ms"]), 5)
                self.assertGreater(row["p50_ms"], 0)
                self.assertGreaterEqual(row["p95_ms"], row["p50_ms"])
        json.dumps(self.result, allow_nan=False)

    def test_minimum_sampling_requirements(self):
        for repetitions, warmup in ((4, 1), (5, 0)):
            with self.assertRaises(ValueError):
                phase8.run(repetitions, warmup)


if __name__ == "__main__":
    unittest.main()
