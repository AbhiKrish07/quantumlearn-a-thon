"""Offline scientific objective and terminal-trace regressions."""
import copy
import json
import math
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import circuit_agent as ca
import algorithms
import sim


class Router:
    def __init__(self, plan, *circuits):
        self.responses = iter([plan, *circuits])

    def call_json(self, *args, **kwargs):
        return "offline stub", next(self.responses)


def run(plan, *circuits, prompt="prepare target", max_iters=3):
    events = []
    ca.run_circuit_agent(prompt, Router(plan, *circuits), lambda **ev: events.append(ev), max_iters)
    return events


class CanonicalStates(unittest.TestCase):
    def test_product_and_wrong_phase_fail_despite_unit_outcome_mass(self):
        for n in (2, 3, 6):
            expected = {"outcomes": ["0" * n, "1" * n]}
            cases = [{"n": n, "gates": []}]
            for gate in ("z", "s"):
                c = sim.ghz(n)
                c["gates"].append({"g": gate, "q": [0]})
                cases.append(c)
            for c in cases:
                with self.subTest(n=n, circuit=c):
                    checks, problems = ca.verify_objective(c, expected)
                    self.assertTrue(problems)
                    self.assertTrue(next(x for x in checks if x["id"] == "target_probability")["ok"])
                    self.assertFalse(next(x for x in checks if x["id"] == "target_state_fidelity")["ok"])

    def test_canonical_and_global_phase_pass(self):
        for n in (2, 4):
            c = sim.ghz(n)
            expected = {"outcomes": ["0" * n, "1" * n], "min_mass": 1}
            self.assertFalse(ca.verify_objective(c, expected)[1])
            # X Z X Z = -I: a global sign must not affect the objective.
            c["gates"] += [{"g": g, "q": [0]} for g in ("x", "z", "x", "z")]
            self.assertFalse(ca.verify_objective(c, expected)[1])

    def test_unequal_amplitudes_fail(self):
        c = {"n": 2, "gates": [{"g": "ry", "q": [0], "theta": math.pi / 3}, {"g": "cx", "q": [0, 1]}]}
        self.assertTrue(ca.verify_objective(c, {"outcomes": ["00", "11"]})[1])

    def test_explicit_dimension_is_enforced(self):
        self.assertTrue(ca.verify_objective(sim.ghz(3), {"state": "bell"})[1])
        self.assertTrue(ca.verify_objective(sim.ghz(3), {"state": "ghz", "n_qubits": 4})[1])


class InputValidation(unittest.TestCase):
    def test_duplicate_outcomes_do_not_inflate_mass(self):
        expected = {"outcomes": ["00", "00"], "min_mass": .9}
        analysis = ca.analyze(sim.ghz(2), expected, "all-to-all")
        self.assertAlmostEqual(analysis["expected_mass"], .5)
        self.assertAlmostEqual(analysis["noisy_expected_mass"], analysis["noisy_counts"].get("00", 0) / 1024)
        self.assertTrue(analysis["problems"])

    def test_invalid_thresholds_fail_even_for_perfect_state(self):
        for threshold in (None, "bad", "0.95", True, [], {}, float("nan"), float("inf"), -.1, 1.1):
            with self.subTest(threshold=threshold):
                checks, problems = ca.verify_objective(sim.ghz(2), {"outcomes": ["00", "11"], "min_mass": threshold})
                self.assertTrue(problems)
                self.assertFalse(checks[1]["ok"])
                json.dumps(checks, allow_nan=False)

    def test_malformed_objectives_fail(self):
        for expected in (None, [], "bell", {"outcomes": "00"}, {"outcomes": [None]}, {"outcomes": ["02"]}):
            with self.subTest(expected=expected):
                self.assertTrue(ca.verify_objective(sim.ghz(2), expected)[1])

    def test_malformed_plans_fail_with_serializable_trace(self):
        for plan in (None, [], "bell", {"n_qubits": True}, {"n_qubits": 0}, {"n_qubits": 7},
                     {"expected": []}, {"expected": {"min_mass": "bad"}}, {"hardware": "unknown"}, {"algorithm": []}):
            with self.subTest(plan=plan):
                events = run(plan)
                self.assertEqual(events[-1]["step"], "error")
                self.assertEqual(events[-1]["run"]["status"], "failed")
                json.dumps(events, allow_nan=False)

    def test_huge_requests_rejected_before_builder_or_simulation(self):
        with patch.object(ca.A, "grover", side_effect=AssertionError("must not build")), patch.object(ca.sim, "statevector", side_effect=AssertionError("must not allocate")):
            for plan, prompt in (({"algorithm": "grover", "n_qubits": 10**9}, "Grover"), ({}, "1000000000-qubit GHZ")):
                self.assertEqual(run(plan, prompt=prompt)[-1]["run"]["status"], "failed")

    def test_bad_circuit_shapes_rejected_before_simulation(self):
        for c in (None, [], {"n": 2}, {"n": 2, "gates": [None]}, {"n": 2, "gates": [{"g": "h", "q": None}]},
                  {"n": 10**9, "gates": []}, {"n": 2, "gates": [{"g": "ry", "q": [0], "theta": float("nan")}]}):
            with self.subTest(c=c), patch.object(ca.sim, "statevector", side_effect=AssertionError("must not allocate")):
                self.assertTrue(ca.verify_objective(c, {})[1])
                self.assertEqual(run({}, c)[-1]["run"]["status"], "failed")


class Workflow(unittest.TestCase):
    def test_failed_objective_never_emits_completed_terminal_event(self):
        final = run({"n_qubits": 2, "expected": {"outcomes": ["11"]}}, {"n": 2, "gates": []}, max_iters=1)[-1]
        self.assertEqual(final["step"], "final")
        self.assertEqual(final["event"], "run_failed")
        self.assertFalse(final["verified"])
        self.assertFalse(final["workflow"]["verification"]["passed"])
        self.assertEqual(final["workflow"]["status"], "failed")
        self.assertEqual(final["run"]["status"], "failed")
        self.assertNotIn("run_completed", [e["event"] for e in final["run"]["events"]])
        self.assertEqual(final["run"]["events"][-1]["event"], "run_failed")
        self.assertNotIn("run", final["run"]["events"][-1])
        json.dumps(final, allow_nan=False)

    def test_named_objective_checks_template_state_not_just_template_label(self):
        with patch.object(ca.sim, "ghz", return_value={"n": 2, "gates": []}):
            final = run({"algorithm": "bell", "n_qubits": 2}, prompt="Bell")[-1]
        self.assertFalse(final["verified"])
        self.assertEqual(final["event"], "run_failed")

    def test_malformed_refinement_keeps_failed_best_without_crashing(self):
        final = run({"n_qubits": 2, "expected": {"outcomes": ["11"]}}, {"n": 2, "gates": []}, ["bad"])[-1]
        self.assertEqual(final["event"], "run_failed")
        json.dumps(final, allow_nan=False)

    def test_qft_template_still_runs(self):
        final = run({"algorithm": "qft", "n_qubits": 3}, prompt="QFT")[-1]
        self.assertEqual(final["event"], "run_completed")
        self.assertGreater(sim.fidelity_same(final["circuit"], algorithms.qft(3)), 1 - 1e-9)

    def test_refinement_prefers_correct_state_over_cheaper_product_state(self):
        plan = {"n_qubits": 2, "expected": {"outcomes": ["00", "11"]}}
        final = run(plan, {"n": 2, "gates": []}, sim.ghz(2))[-1]
        self.assertTrue(final["workflow"]["verification"]["passed"])
        self.assertGreater(sim.fidelity_same(final["circuit"], sim.ghz(2)), 1 - 1e-9)
        self.assertEqual(final["run"]["status"], "completed")
        self.assertEqual(sum(e["event"] == "run_completed" for e in final["run"]["events"]), 1)
        json.dumps(final, allow_nan=False)

    def test_grover_probability_objective_preserved(self):
        final = run({"algorithm": "grover", "n_qubits": 3}, prompt="Grover marked 101")[-1]
        self.assertTrue(final["workflow"]["verification"]["passed"])
        self.assertGreater(final["expected_mass"], .9)
        self.assertNotIn("target_state_fidelity", [c["id"] for c in final["checks"]])

    def test_linear_repair_preserves_canonical_state(self):
        fan = {"n": 4, "gates": [{"g": "h", "q": [0]}] + [{"g": "cx", "q": [0, i]} for i in (1, 2, 3)]}
        original = copy.deepcopy(fan)
        expected = {"outcomes": ["0000", "1111"]}
        self.assertTrue(ca.verify_objective(fan, expected, "linear")[1])
        fixed, _ = ca.repair_for_objective("make this linear", fan, expected, "linear")
        self.assertFalse(ca.verify_objective(fixed, expected, "linear")[1])
        self.assertGreater(sim.fidelity_same(fan, fixed), 1 - 1e-9)
        self.assertEqual(fan, original)

    def test_zero_iterations_rejected_cleanly(self):
        self.assertEqual(run({}, max_iters=0)[-1]["run"]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
