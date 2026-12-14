"""Run: python3 -m unittest discover -s tests -v   (from the qra folder). No network or model needed."""
import os, sys, math, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import sim, algorithms as A, experiments as E, reproduce as R


class Simulator(unittest.TestCase):
    def test_bell_probabilities(self):
        p = np.abs(sim.statevector(A.bell())) ** 2
        self.assertAlmostEqual(p[0], .5); self.assertAlmostEqual(p[3], .5)

    def test_grover_matches_theory(self):
        for n, k in ((2, 1), (3, 2), (4, 3)):
            N = 2 ** n; th = math.asin(1 / math.sqrt(N)); want = math.sin((2 * k + 1) * th) ** 2
            got = abs(sim.statevector(A.grover(n, "1" * n, k))[-1]) ** 2
            self.assertAlmostEqual(got, want, places=6)

    def test_qft_equals_dft(self):
        n = 3; N = 8; psi = sim.statevector({"n": n, "gates": [{"g": "x", "q": [2]}] + A.qft(n)["gates"]})
        dft = np.exp(2j * np.pi * np.arange(N) / N) / math.sqrt(N)
        self.assertAlmostEqual(abs(np.vdot(dft, psi)) ** 2, 1.0, places=6)

    def test_transpile_preserves_state(self):
        for c in (sim.ghz(4), A.grover(3, "101")):
            self.assertAlmostEqual(sim.fidelity_same(c, sim.transpile_linear(c)), 1.0, places=6)

    def test_linear_ghz_needs_no_swaps(self):
        self.assertEqual(sim.stats(sim.transpile_linear(sim.ghz(5)))["swaps"], 0)

    def test_fanout_ghz_needs_swaps(self):
        fan = {"n": 3, "gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 2]}]}
        self.assertGreater(sim.stats(sim.transpile_linear(fan))["swaps"], 0)

    def test_validate_rejects_bad_circuits(self):
        self.assertTrue(sim.validate({"n": 2, "gates": [{"g": "nope", "q": [0]}]}))
        self.assertTrue(sim.validate({"n": 2, "gates": [{"g": "cx", "q": [0, 0]}]}))
        self.assertTrue(sim.validate({"n": 99, "gates": []}))
        self.assertTrue(sim.validate({"n": 2, "gates": [{"g": "rx", "q": [0]}]}))

    def test_noise_reduces_ghz_fidelity(self):
        c = sim.ghz(3); ok = lambda d: (d.get("000", 0) + d.get("111", 0)) / sum(d.values())
        self.assertGreater(ok(sim.run_shots(c, 600, seed=1)), ok(sim.run_shots(c, 600, noise=0.05, seed=1)))


class Experiments(unittest.TestCase):
    def test_grover_peak_at_theory(self):
        r = E.run("grover_curve", {"n": 3, "marked": "101"}); self.assertEqual(r["summary"]["peak_iteration"], r["summary"]["theory_optimal_iteration"])

    def test_barren_plateau_global_decays_local_does_not(self):
        g = E.run("barren_plateau", {"samples": 30, "cost": "global"})["summary"]; l = E.run("barren_plateau", {"samples": 30, "cost": "local"})["summary"]
        self.assertLess(g["slope_log10_per_qubit"], -0.15); self.assertGreater(l["slope_log10_per_qubit"], g["slope_log10_per_qubit"])

    def test_vqe_improves(self):
        s = E.run("vqe", {"steps": 40})["summary"]; self.assertLess(s["rel_error"], 0.2)


class Verdicts(unittest.TestCase):
    def test_verdicts_come_from_numbers(self):
        g = E.run("barren_plateau", {"samples": 30, "cost": "global"}); l = E.run("barren_plateau", {"samples": 30, "cost": "local"})
        self.assertEqual(R.judge("barren_plateau", "exponential_decay", g)[0], "reproduced")
        self.assertEqual(R.judge("barren_plateau", "exponential_decay", l)[0], "not reproduced")

    def test_heuristic_spec_declines_unsimulatable(self):
        sp = R.heuristic_spec({"title": "Surface code decoder", "abstract": "A neural decoder for surface codes on hardware."})
        self.assertIsNone(sp["experiment"]); self.assertEqual(sp["faithfulness"], "not_simulatable")


class Grounding(unittest.TestCase):
    def test_quote_grounding(self):
        import agent
        src = "We show that the gradient is on average zero and its variance vanishes exponentially with the number of qubits."
        self.assertTrue(agent.grounded("variance vanishes exponentially with the number of qubits", src))
        self.assertFalse(agent.grounded("quantum computers beat classical ones at every task", src))


class Routing(unittest.TestCase):
    def test_intents(self):   # conversation by default: agents run only on slash commands or Agent mode
        import server
        cases = [("what is entanglement", "chat"), ("recipe for pasta", "general"), ("Create a 3-qubit GHZ state", "chat"),
                 ("Why do barren plateaus occur? cite papers", "chat"), ("how does grover work", "chat")]
        for q, want in cases: self.assertEqual(server.intent(q, []), want, q)

    def test_model_names_never_leak(self):
        import server
        self.assertEqual(server.clean({"a": 1, "model": "x", "b": [{"models": {}, "c": 2}]}), {"a": 1, "b": [{"c": 2}]})


if __name__ == "__main__": unittest.main()
