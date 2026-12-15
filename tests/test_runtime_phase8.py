"""Offline lifecycle, HTTP contract, sampling and QML regressions."""
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import numpy as np
import sim
import experiments
from jobs import JobManager, JobQueueFull


class DurableJobs(unittest.TestCase):
    def test_completed_job_and_owner_survive_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "jobs.db")
            first = JobManager(db_path=path)
            job = first.create("circuit", "Bell", "alice", lambda push, cancelled: {"answer": "done"})
            first._pool.shutdown(wait=True)
            second = JobManager(db_path=path)
            self.addCleanup(second._pool.shutdown)
            self.assertEqual(second.public(job["job_id"], "alice")["result"], {"answer": "done"})
            self.assertIsNone(second.public(job["job_id"], "bob"))
            self.assertIsNone(second.events(job["job_id"], "bob"))
            snapshot = second.public(job["job_id"], "alice")
            snapshot["events"].clear()
            self.assertTrue(second.public(job["job_id"], "alice")["events"])

    def test_interrupted_snapshot_is_recoverable_not_silently_replayed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "jobs.db")
            manager = JobManager(db_path=path)
            job = manager.create("circuit", "Bell", "alice", lambda push, cancelled: {})
            manager._pool.shutdown(wait=True)
            snapshot = manager.public(job["job_id"], "alice")
            snapshot.update(status="running", completed_at=None)
            connection = sqlite3.connect(path)
            with connection:
                connection.execute("UPDATE jobs SET payload=? WHERE job_id=?", (json.dumps(snapshot), job["job_id"]))
            connection.close()
            recovered = JobManager(db_path=path)
            recovered._pool.shutdown(wait=True)
            result = recovered.public(job["job_id"], "alice")
            self.assertEqual(result["status"], "failed")
            self.assertIn("restarted", result["error"])
            self.assertTrue(result["events"][-1]["interrupted"])

    def test_cancel_does_not_free_capacity_until_worker_stops(self):
        gate, started = threading.Event(), threading.Event()
        manager = JobManager(max_workers=1, max_inflight=1)
        def runner(push, cancelled):
            started.set()
            gate.wait(2)
            push({"step": "final"})
        job = manager.create("circuit", "Bell", "alice", runner)
        self.assertTrue(started.wait(1))
        manager.cancel(job["job_id"], "alice")
        try:
            with self.assertRaises(JobQueueFull):
                manager.create("circuit", "Bell", "bob", runner)
        finally:
            gate.set()
            manager._pool.shutdown(wait=True)
        self.assertEqual(manager.public(job["job_id"], "alice")["status"], "cancelled")

    def test_incremental_events_have_no_duplicates(self):
        manager = JobManager()
        def runner(push, cancelled):
            push({"step": "plan", "agent": "planner"})
            return {"answer": "done"}
        job = manager.create("circuit", "Bell", "alice", runner)
        manager._pool.shutdown(wait=True)
        first = manager.events(job["job_id"], "alice")
        second = manager.events(job["job_id"], "alice", first["next_cursor"])
        self.assertEqual(second["events"], [])
        self.assertEqual(second["result"], {"answer": "done"})


class SamplingAndQML(unittest.TestCase):
    def test_independent_noise_matches_analytic_pauli_channel(self):
        circuit = {"n": 1, "gates": [{"g": "x", "q": [0]}]}
        counts = sim.run_shots(circuit, 4000, noise=.3, seed=17, trajectory_limit=None)
        self.assertEqual(sum(counts.values()), 4000)
        self.assertAlmostEqual(counts.get("1", 0) / 4000, 1 - 2 * .3 / 3, delta=.04)
        self.assertEqual(counts, sim.run_shots(circuit, 4000, noise=.3, seed=17, trajectory_limit=None))

    def test_malformed_circuits_rejected_without_crashing(self):
        for circuit in (None, [], {"n": True, "gates": []}, {"n": 2, "gates": None}, {"n": 2, "gates": [None]}, {"n": 2, "gates": [{"g": "rx", "q": [0], "theta": float("nan")}]}, {"n": 2, "gates": [{"g": "cx", "q": [[0], 1]}]}):
            self.assertTrue(sim.validate(circuit))

    def test_qml_depth_sweep_replays_seed_and_records_uncertainty(self):
        params = dict(n=2, depths=[1, 2], samples=8, seed=42)
        result = experiments.run("trainability_depth", params)
        self.assertEqual(result, experiments.run("trainability_depth", params))
        self.assertEqual(len(result["measurements"]), 4)
        for row in result["measurements"]:
            self.assertAlmostEqual(row["variance"], np.var(row["gradients"], ddof=1))
            self.assertEqual(len(row["gradients"]), 8)
            self.assertLessEqual(row["ci95"][0], row["ci95"][1])
        with self.assertRaises(ValueError): experiments.run("trainability_depth", dict(n=1000))
        with self.assertRaises(ValueError): experiments.run("vqe", dict(steps=999999))


class HTTPContracts(unittest.TestCase):
    def test_simulation_metadata_validation_and_job_polling(self):
        import server
        from fastapi.testclient import TestClient
        manager = JobManager()
        def fake_agent(prompt, router, emit):
            emit(agent="planner", step="plan")
            emit(agent="orchestrator", step="final", circuit=sim.ghz(2))
        def save(final, prompt, owner=None): final["run_id"] = "offline-test-run"
        server._hits.clear()
        with patch.object(server.jobs, "manager", manager), patch.object(server, "run_circuit_agent", fake_agent), patch.object(server, "_persist", save), patch.object(server.lab, "run_circuit", return_value={}), patch.object(server.lab, "check_prompt", return_value=None), patch.object(server.db, "add_usage"), patch.object(server.db, "usage", return_value={"today": {"tokens": 0}}), patch.object(server, "ACCESS_KEY", ""), TestClient(server.app) as client:
            payload = dict(circuit=sim.ghz(2), shots=1024, noise=.02, seed=17)
            result = client.post("/api/simulate", json=payload).json()
            self.assertEqual(sum(result["counts"].values()), 1024)
            self.assertFalse(result["sampling"]["independent_shots"])
            self.assertEqual(result["sampling"]["noise_trajectories"], 300)
            result = client.post("/api/simulate", json={**payload, "shots": 100, "noise_mode": "independent"}).json()
            self.assertTrue(result["sampling"]["independent_shots"])
            self.assertEqual(client.post("/api/jobs", json={"prompt": "x" * 2001}).status_code, 422)
            job = client.post("/api/jobs", json={"prompt": "Bell"}).json()
            manager._pool.shutdown(wait=True)
            cursor = 0
            for _ in range(45):
                response = client.get(f"/api/jobs/{job['job_id']}/events", params={"after": cursor})
                self.assertEqual(response.status_code, 200)
                data = response.json(); cursor = data["next_cursor"]
            self.assertEqual(data["status"], "completed")
            self.assertEqual(data["result"]["run_id"], "offline-test-run")
            self.assertEqual(client.get(f"/api/jobs/{job['job_id']}/events?after=-1").status_code, 422)
        server._hits.clear()


if __name__ == "__main__": unittest.main()
