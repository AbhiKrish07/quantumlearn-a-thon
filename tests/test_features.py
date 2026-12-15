import unittest, sys, os, json
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim, optimizer, mathcheck, tutorial, store, tasks, llm
from run_schema import new_run, event, apply_event, normalize_legacy_event, validate_run
from jobs import JobManager, JobCancelled, JobQueueFull
from circuit_agent import verify_objective, repair_for_objective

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

class SimulatorReproducibility(unittest.TestCase):
    def test_noisy_sampler_returns_requested_shots_and_replays_seed(self):
        c = {"n": 2, "gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}]}
        a = sim.run_shots(c, shots=1024, noise=.02, readout=.01, seed=19)
        b = sim.run_shots(c, shots=1024, noise=.02, readout=.01, seed=19)
        self.assertEqual(sum(a.values()), 1024)
        self.assertEqual(a, b)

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

    def test_structured_call_and_role_contracts(self):
        r = llm.Router(overrides={"planner": ["mock:planner"]})
        _, obj = r.call_json("planner", "PLANNER: return JSON", "QUESTION: Bell state", max_tokens=80)
        self.assertIn("sub_questions", obj)
        self.assertEqual(r.orchestration()["planner"]["contract"]["kind"], "planning")

    def test_owner_context_is_scoped_to_qra_executor(self):
        token = llm.OWNER.set("owner-context-test")
        try:
            with llm.ContextThreadPoolExecutor(max_workers=1) as pool:
                self.assertEqual(pool.submit(llm.OWNER.get).result(), "owner-context-test")
        finally:
            llm.OWNER.reset(token)

class RunSchema(unittest.TestCase):
    def test_run_lifecycle_and_validation(self):
        r = new_run("Create a Bell state")
        self.assertEqual(validate_run(r), [])
        apply_event(r, event("phase_started", "generate"))
        apply_event(r, event("phase_completed", "generate"))
        apply_event(r, event("run_completed", "analyze"))
        self.assertEqual(r["status"], "completed")
        self.assertEqual(r["phases"][1]["status"], "completed")

    def test_legacy_agent_events_are_normalized(self):
        e = normalize_legacy_event({"agent": "simulator", "step": "simulate", "stats": {}})
        self.assertEqual(e["event"], "simulation_completed")
        self.assertEqual(e["phase"], "simulate")

class Jobs(unittest.TestCase):
    def test_job_completes_and_keeps_events(self):
        jm = JobManager(max_workers=1)
        j = jm.create("circuit", "demo", "owner-a", lambda push, cancelled: (push({"agent": "planner", "step": "plan"}) or {"ok": True}))
        import time
        for _ in range(30):
            got = jm.public(j["job_id"], "owner-a")
            if got["status"] == "completed": break
            time.sleep(.01)
        self.assertEqual(got["status"], "completed")
        self.assertTrue(any(e["event"] == "plan" for e in got["events"]))
        self.assertIsNone(jm.public(j["job_id"], "other-owner"))

    def test_failed_phase_does_not_become_completed(self):
        jm = JobManager(max_workers=1)
        def runner(push, cancelled):
            push({"event": "phase_failed", "phase": "generate", "error": "invalid circuit"})
            return {"ok": False}
        j = jm.create("circuit", "bad demo", "owner-a", runner)
        import time
        for _ in range(30):
            got = jm.public(j["job_id"], "owner-a")
            if got["status"] in ("completed", "failed"): break
            time.sleep(.01)
        self.assertEqual(got["status"], "failed")

    def test_cancel_stops_runner_at_next_checkpoint(self):
        import threading, time
        jm = JobManager(max_workers=1)
        started = threading.Event()
        side_effects = []
        def runner(push, is_cancelled):
            started.set()
            while not is_cancelled(): time.sleep(.005)
            push({"agent": "lab", "step": "should_not_run"})
            side_effects.append("continued")
        job = jm.create("circuit", "cancel me", "owner-a", runner)
        self.assertTrue(started.wait(1))
        cancelled = jm.cancel(job["job_id"], "owner-a")
        self.assertEqual(cancelled["status"], "cancelled")
        for _ in range(30):
            got = jm.public(job["job_id"], "owner-a")
            if got["completed_at"]: break
            time.sleep(.01)
        self.assertEqual(got["status"], "cancelled")
        self.assertFalse(side_effects)
        self.assertFalse(any(e.get("step") == "should_not_run" for e in got["events"]))

    def test_job_admission_is_bounded_per_owner(self):
        import threading
        gate = threading.Event()
        jm = JobManager(max_workers=1, max_inflight=2, max_per_owner=1)
        job = jm.create("circuit", "slow", "owner-a", lambda push, cancelled: gate.wait(1))
        with self.assertRaises(JobQueueFull):
            jm.create("circuit", "also slow", "owner-a", lambda push, cancelled: None)
        # A different owner may still use the remaining global slot.
        other = jm.create("circuit", "other", "owner-b", lambda push, cancelled: None)
        self.assertIn(other["status"], ("queued", "running", "completed"))
        gate.set()

class BackgroundCircuitIntegration(unittest.TestCase):
    def test_job_final_includes_lab_result_and_saved_run_id(self):
        import server
        circuit = {"n": 2, "gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}]}
        events = []
        def agent(prompt, router, emit):
            emit(agent="orchestrator", step="final", circuit=circuit, answer="Bell state")
        def persist(final, label, owner=None): final["run_id"] = "saved-run"
        with patch.object(server, "run_circuit_agent", side_effect=agent), \
             patch.object(server.lab, "run_circuit", return_value={"comparison": {"routing_swaps_inserted": 0}}), \
             patch.object(server.lab, "check_prompt", return_value="objective warning"), \
             patch.object(server, "_persist", side_effect=persist), \
             patch.object(server.db, "add_usage"):
            result = server._run_background_circuit("Build a Bell pair", "owner-test", events.append)
        self.assertEqual(result["run_id"], "saved-run")
        self.assertIn("lab", result)
        self.assertEqual(result["consistency_warning"], "objective warning")
        self.assertEqual(events[-1]["step"], "final")
        self.assertEqual(events[-1]["run_id"], "saved-run")

    def test_cancelled_background_run_is_not_simulated_or_saved(self):
        import threading, server
        cancelled = threading.Event()
        def agent(prompt, router, emit):
            emit(agent="orchestrator", step="final", circuit={"n": 2, "gates": []}, answer="cancelled")
            cancelled.set()
        with patch.object(server, "run_circuit_agent", side_effect=agent), \
             patch.object(server.lab, "run_circuit") as simulate, \
             patch.object(server, "_persist") as persist, \
             patch.object(server.db, "add_usage"):
            with self.assertRaises(JobCancelled):
                server._run_background_circuit("Build a circuit", "owner-test", lambda _: None, cancelled.is_set)
        simulate.assert_not_called()
        persist.assert_not_called()

class ObjectiveVerification(unittest.TestCase):
    def test_bell_objective_passes(self):
        checks, problems = verify_objective(sim.ghz(2), {"outcomes": ["00", "11"]})
        self.assertFalse(problems)
        self.assertTrue(all(c["ok"] for c in checks))

    def test_ghz_objective_passes(self):
        checks, problems = verify_objective(sim.ghz(4), {"outcomes": ["0000", "1111"]})
        self.assertFalse(problems)

    def test_wrong_objective_fails(self):
        checks, problems = verify_objective(sim.ghz(3), {"outcomes": ["101"], "min_mass": .9})
        self.assertTrue(problems)
        self.assertFalse(next(c for c in checks if c["id"] == "target_probability")["ok"])

    def test_malformed_objective_does_not_silently_pass(self):
        checks, problems = verify_objective(sim.ghz(3), {"outcomes": ["not-a-bitstring"], "min_mass": .9})
        self.assertTrue(problems)
        self.assertFalse(next(c for c in checks if c["id"] == "target_probability")["ok"])

    def test_grover_repair_returns_verified_template(self):
        bad = {"n": 3, "gates": []}
        fixed, who = repair_for_objective("run Grover for marked state 101", bad, {"outcomes": ["101"]}, "all-to-all")
        self.assertEqual(who, "verified Grover template")
        self.assertFalse(verify_objective(fixed, {"outcomes": ["101"], "min_mass": .9})[1])

    def test_linear_repair_removes_fanout_routing(self):
        fan = {"n": 3, "gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 2]}]}
        fixed, who = repair_for_objective("make this linear", fan, {"outcomes": ["000", "111"]}, "linear")
        self.assertEqual(who, "rule: fan-out to nearest-neighbour chain")
        self.assertFalse(verify_objective(fixed, {"outcomes": ["000", "111"]}, "linear")[1])
if __name__ == "__main__": unittest.main()
