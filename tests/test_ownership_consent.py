"""Regression tests for per-owner research artifacts and hosted-provider consent."""
import os
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import store
import review
import llm
import server
import db
from fastapi.testclient import TestClient


class OwnerBoundaries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.patches = [patch.object(store, "ROOT", os.path.join(self.tmp.name, "runs")),
                        patch.object(store, "SHARES", os.path.join(self.tmp.name, "shares.json")),
                        patch.object(review, "OUT", os.path.join(self.tmp.name, "review")),
                        patch.object(db, "PATH", os.path.join(self.tmp.name, "app.db"))]
        for p in self.patches: p.start(); self.addCleanup(p.stop)
        db.init()
        self.a, self.b = TestClient(server.app), TestClient(server.app)
        self.guest_a, self.guest_b = "owner-a-" + uuid.uuid4().hex, "owner-b-" + uuid.uuid4().hex
        self.a.cookies.set("qr_guest", self.guest_a)
        self.b.cookies.set("qr_guest", self.guest_b)
        self.owner_a, self.owner_b = "g:" + self.guest_a, "g:" + self.guest_b

    def test_saved_run_and_exports_are_owner_scoped(self):
        rid = store.save("research", "private result", {"answer": "owner A evidence", "sources": []}, owner=self.owner_a)
        saved = store.get(rid, self.owner_a)
        expected = hashlib.sha256(json.dumps(saved["payload"], sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()).hexdigest()
        self.assertEqual(saved["provenance"]["artifact_sha256"], expected)
        self.assertIn("code_sha256", saved["provenance"]["persisted_environment"])
        self.assertEqual(self.a.get("/api/library").json()[0]["id"], rid)
        self.assertEqual(self.a.get("/api/workspace").json()["reports"], 1)
        self.assertEqual(self.a.get(f"/api/library/{rid}").status_code, 200)
        self.assertEqual(self.a.get(f"/api/library/{rid}/notebook").status_code, 200)
        self.assertEqual(self.a.get(f"/api/library/{rid}/report.pdf").status_code, 200)
        self.assertEqual(self.b.get("/api/library").json(), [])
        self.assertEqual(self.b.get("/api/workspace").json()["reports"], 0)
        for path in (f"/api/library/{rid}", f"/api/library/{rid}/notebook", f"/api/library/{rid}/report.pdf"):
            with self.subTest(path=path): self.assertEqual(self.b.get(path).status_code, 404)
        token = self.a.post(f"/api/library/{rid}/share").json()["token"]
        self.assertEqual(self.b.delete(f"/api/library/{rid}/share").status_code, 404)
        self.assertEqual(self.b.get(f"/share/{token}").status_code, 200)  # explicit bearer link remains public
        self.assertEqual(self.a.delete(f"/api/library/{rid}/share").status_code, 200)
        self.assertEqual(self.b.get(f"/share/{token}").status_code, 404)

    def test_experiment_replay_is_owner_scoped_and_does_not_call_providers(self):
        import experiments
        result = experiments.run("grover_curve", {"n": 3, "marked": "101"})
        rid = store.save("experiment", "grover replay", result, owner=self.owner_a)
        with patch.object(server, "router", side_effect=AssertionError("provider must not run")):
            replay = self.a.post(f"/api/library/{rid}/replay")
            self.assertEqual(replay.status_code, 200, replay.text)
            self.assertTrue(replay.json()["exact_match"])
            self.assertEqual(self.b.post(f"/api/library/{rid}/replay").status_code, 404)

    def test_uploaded_document_ids_cannot_be_reused_by_another_owner(self):
        result = self.a.post("/api/upload", files={"file": ("notes.txt", b"private quantum notes", "text/plain")})
        self.assertEqual(result.status_code, 200)
        doc_id = result.json()["id"]
        self.assertEqual(len(server.owned_docs(doc_id, self.owner_a)), 1)
        self.assertEqual(server.owned_docs(doc_id, self.owner_b), [])

    def test_review_report_directory_is_owner_scoped(self):
        result = review.run(review.SAMPLES["real"], "arxiv", owner=self.owner_a)
        self.assertTrue(os.path.exists(review.review_html(result["report_id"], self.owner_a)))
        with self.assertRaises(FileNotFoundError): review.review_html(result["report_id"], self.owner_b)
        self.assertEqual(self.a.get(f"/api/review/{result['report_id']}/review.html").status_code, 200)
        self.assertEqual(self.b.get(f"/api/review/{result['report_id']}/review.html").status_code, 404)

    def test_provider_consent_is_per_owner_and_defaults_to_unset(self):
        self.assertEqual(self.a.get("/api/me").json()["provider_consent"], "unset")
        self.assertEqual(self.a.post("/api/provider-consent", json={"allow_hosted": False}).json()["provider_consent"], "local")
        self.assertEqual(self.a.get("/api/me").json()["provider_consent"], "local")
        self.assertEqual(self.b.get("/api/me").json()["provider_consent"], "unset")


class ConsentRouter(unittest.TestCase):
    class Hosted:
        remote = True
        def available(self): return True
        def __str__(self): return "hosted:test"

    def test_hosted_providers_are_filtered_without_explicit_context_consent(self):
        with patch.object(llm, "make", return_value=self.Hosted()): r = llm.Router(overrides={"router": ["hosted:test"]})
        token = llm.REMOTE_CONSENT.set(False)
        try: self.assertFalse(any(p.remote for p in r.chain("router")))
        finally: llm.REMOTE_CONSENT.reset(token)

    def test_hosted_providers_are_eligible_after_consent(self):
        with patch.object(llm, "make", return_value=self.Hosted()): r = llm.Router(overrides={"router": ["hosted:test"]})
        token = llm.REMOTE_CONSENT.set(True)
        try: self.assertTrue(any(p.remote for p in r.chain("router")))
        finally: llm.REMOTE_CONSENT.reset(token)


if __name__ == "__main__": unittest.main()
