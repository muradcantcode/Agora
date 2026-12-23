import json
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from agora.actions import Action, apply
from agora.engine import jobs
from agora.providers import registry
from agora.providers.base import ProviderError
from agora.server import create_app
from agora.store import Store
from agora.workflows import record_scores

from .test_core import AsyncCase, Fake, config


class Library(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        self.client = self.enterContext(
            TestClient(
                create_app(self.root, "test", providers={"mock": Fake()}),
                base_url="http://127.0.0.1:8743",
                headers={"origin": "http://127.0.0.1:8743", "x-agora": "1"},
            )
        )
        self.assertEqual(self.client.post("/api/unlock", content="test").status_code, 200)

    def test_project_export_and_deletion(self):
        c = self.client
        cfg = config().model_dump()
        project = c.post(
            "/api/projects",
            json={
                "name": "Test",
                "instructions": "Read carefully",
                "notes": "Private note",
                "defaults": cfg,
                "presets": {"Favorite": cfg},
            },
        ).json()
        key = project["id"]
        c.post("/api/settings", json={"instructions": "Global task", "theme": "dark"})
        doc = c.post(
            "/api/documents?project=" + key + "&kind=My%20writing",
            files={"file": ("a.md", b"Selected")},
        ).json()
        payload = dict(
            prompt="Unique phrase",
            project=key,
            config=cfg,
            sources=[dict(kind="document", id=doc["id"], recipients=["a"])],
        )
        r = c.post("/api/run", json=payload).json()
        c.get("/api/events/" + r["id"])
        cid = r["conversation"]
        self.assertEqual(c.get("/api/search?q=unique").json(), [cid])
        self.assertEqual(c.get("/api/search?q=fixture").json(), [cid])
        data = c.get("/api/export/run/" + r["id"]).json()
        j = data["runs"][0]["stages"][0]["jobs"][0]
        self.assertIn("Selected", j["request"])
        self.assertIn("Global task", j["request"])
        self.assertNotIn("Private note", j["request"])
        self.assertIn("Fixture", c.get("/api/export/conversation/" + cid + "?fmt=md").text)
        self.assertEqual(
            c.get("/api/export/project/" + key).json()["documents"][0]["body"], "Selected"
        )
        c.post("/api/delete/documents/" + doc["id"])
        self.assertEqual(c.get("/api/documents/" + doc["id"]).status_code, 400)
        self.assertEqual(c.get("/api/export/run/" + r["id"]).json(), data)
        c.post("/api/delete/projects/" + key)
        self.assertEqual(c.get("/api/library").json()["conversations"], [])
        self.assertEqual(c.get("/api/runs/" + r["id"]).status_code, 400)

    def test_ticket_and_origin(self):
        c = self.client
        self.assertEqual(
            c.post("/api/check", headers={"origin": "https://other.invalid"}).status_code, 403
        )
        self.assertEqual(
            c.get("/api/library", headers={"sec-fetch-site": "cross-site"}).status_code, 403
        )
        ticket = c.post("/api/launch-ticket").json()["ticket"]
        c.cookies.clear()
        self.assertEqual(c.post("/api/unlock", content=ticket).status_code, 200)
        self.assertEqual(c.post("/api/unlock", content=ticket).status_code, 401)
        self.assertIn("frame-ancestors 'none'", c.get("/").headers["content-security-policy"])

    def test_unavailable_workspace(self):
        self.assertEqual(
            self.client.post("/api/projects", json={"name": "Test", "workspace": "/"}).status_code,
            400,
        )


class Reliability(AsyncCase):
    async def test_login_change_blocks_request(self):
        p = registry()["codex"]
        p.state = {"installed": True, "auth": "connected", "models": [], "default": ""}
        with patch("agora.providers.codex.probe", return_value="Logged in using an API key"):
            with self.assertRaises(ProviderError):
                await p.run(config().agents[0], "test", lambda x: None)
        self.assertEqual(p.state["auth"], "unverified")

    async def test_immediate_stop(self):
        r = self.start()
        await self.engine.stop(r["id"])
        self.assertEqual(r["status"], "stopped")
        self.assertFalse(self.engine.active)

    async def test_recover_restart(self):
        r = self.start()
        await self.wait(r)
        r["status"] = "running"
        j = next(jobs(r))
        j["status"] = "running"
        self.store.save(r)
        self.store.db.close()
        self.store = Store(self.temp.name)
        self.engine.store = self.store
        recovered = self.store.load(r["id"])
        self.assertEqual(recovered["status"], "interrupted")
        self.assertEqual(next(jobs(recovered))["status"], "interrupted")
        r = apply(self.engine, r["id"], Action(action="resume"))
        await self.wait(r)
        self.assertEqual(r["calls"], 4)

    async def test_ring_and_identified_review(self):
        r = self.start(mode="council", topology="ring", anonymous=False)
        await self.wait(r)
        request = r["stages"][1]["jobs"][0]["request"]
        self.assertIn("Fixture c", request)
        self.assertNotIn("Fixture b", request)
        self.assertIn("mock default", request)

    async def test_scoring(self):
        j = {
            "competitors": ["Advisor A"],
            "text": json.dumps(
                [
                    {"answer": "Advisor A", "scores": {"Accuracy": 9}},
                    {"answer": "Advisor C", "scores": {"Accuracy": 7}},
                    {"answer": "Advisor A", "scores": {"Accuracy": 20}},
                ]
            ),
        }
        record_scores(j, config(criteria={"Accuracy": 4}))
        self.assertEqual(len(j["scores"]), 1)

    async def test_explicit_critique_and_synthesis(self):
        r = self.start()
        await self.wait(r)
        for action in (
            Action(action="critique", agent="b"),
            Action(action="synthesize", agent="a"),
        ):
            r = apply(self.engine, r["id"], action)
            await self.wait(r)
        self.assertEqual(r["calls"], 5)
        self.assertEqual([len(s["jobs"][0]["inputs"]) for s in r["stages"]], [0, 2, 4])

    async def test_timeout_state_and_skip(self):
        async def timeout(a, prompt, emit):
            raise TimeoutError

        self.fake.run = timeout
        r = self.start()
        await self.wait(r)
        self.assertEqual(r["status"], "paused")
        self.assertIn("Timed out", next(jobs(r))["error"])
        r = apply(self.engine, r["id"], Action(action="continue"))
        await self.wait(r)
        self.assertEqual(r["calls"], 3)
        self.assertTrue(all(j["status"] == "skipped" for j in jobs(r)))
