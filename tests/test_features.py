import unittest, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim, optimizer, mathcheck, tutorial, store, tasks, llm

class Optimizer(unittest.TestCase):
    def test_cancels_and_stays_equivalent(self):
        for name, c in optimizer.demo_circuits().items():
            r = optimizer.optimize(c); self.assertTrue(r["equivalent"], name); self.assertLessEqual(r["after"]["cx"], r["before"]["cx"])
    def test_redundant_cnots_removed(self):
        c = {"n": 2, "gates": [{"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 1]}, {"g": "h", "q": [0]}]}
        r = optimizer.optimize(c); self.assertEqual(r["after"]["cx"], 0); self.assertEqual(len(r["optimized"]["gates"]), 1)
    def test_does_not_cancel_non_commuting(self):
        c = {"n": 2, "gates": [{"g": "cx", "q": [0, 1]}, {"g": "h", "q": [1]}, {"g": "cx", "q": [0, 1]}]}
        self.assertEqual(optimizer.optimize(c)["after"]["cx"], 2)
    def test_rotation_merge(self):
        c = {"n": 1, "gates": [{"g": "rz", "q": [0], "theta": 0.3}, {"g": "rz", "q": [0], "theta": 0.4}]}
        r = optimizer.optimize(c); self.assertEqual(len(r["optimized"]["gates"]), 1); self.assertTrue(r["equivalent"])

class Maths(unittest.TestCase):
    def test_true_identity_passes(self): self.assertTrue(mathcheck.check_claim({"vars": {"x": [0, 6]}, "lhs": "cos(x/2)**2+sin(x/2)**2", "rhs": "1"})["ok"])
    def test_false_identity_fails(self): self.assertFalse(mathcheck.check_claim({"vars": {"x": [0, 6]}, "lhs": "cos(x)**2", "rhs": "1"})["ok"])
    def test_unsafe_expression_rejected(self): self.assertIsNone(mathcheck.check_claim({"lhs": "__import__('os').system('echo hi')", "rhs": "0"})["ok"])
    def test_builtin_checks_pass(self): self.assertTrue(all(b["ok"] for b in mathcheck.builtin()))

class Tutorial(unittest.TestCase):
    def test_bell_final_step(self):
        p = tutorial.build("entanglement")["steps"][-1]["probs"]; self.assertAlmostEqual(p["00"], .5, 3); self.assertAlmostEqual(p["11"], .5, 3)
    def test_grover_finishes_high(self): self.assertGreater(max(tutorial.build("grover")["steps"][-1]["probs"].values()), .9)

class Library(unittest.TestCase):
    def test_roundtrip_compare_notebook(self):
        a = store.save("experiment", "t1", dict(params={"n": 3}, summary="s", series=[{"x": [1, 2], "y": [0.1, 0.9]}], seed=5))
        b = store.save("experiment", "t2", dict(params={"n": 4}, summary="s2", series=[{"x": [1, 2], "y": [0.2, 0.8]}]))
        cmp = store.compare([a, b]); self.assertEqual(len(cmp["runs"]), 2); self.assertIn("n", cmp["keys"])
        nb = store.notebook(a); self.assertEqual(nb["nbformat"], 4); self.assertIn("SEED = 5", "".join(nb["cells"][1]["source"])); self.assertIn("numpy", nb["metadata"]["qra"])
        for rid in (a, b): os.unlink(os.path.join(store.ROOT, rid + ".json"))

class Tasks(unittest.TestCase):
    def test_rule_splitter(self):
        t = [s["type"] for s in tasks.split_rules("Build a 4-qubit GHZ circuit, then simulate it with noise, then optimize it")]
        self.assertEqual(t, ["circuit", "simulate", "optimize"])

class Engines(unittest.TestCase):
    def test_rate_limit_cools_engine(self):
        llm.COOL.clear(); r = llm.Router(); p = r.chain("writer")[0]; llm.COOL[str(p)] = 9e12
        self.assertNotIn(str(p), [str(x) for x in r.chain("writer")]); llm.COOL.clear()
if __name__ == "__main__": unittest.main()
