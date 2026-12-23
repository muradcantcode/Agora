import asyncio
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from agora.engine import Engine, jobs
from agora.providers import registry
from agora.providers.base import ProviderError, Reply, environment
from agora.schema import Agent, Config, Submission
from agora.server import create_app
from agora.store import Store


class Fake:
    state = {"version": "test", "auth": "connected", "models": []}

    def __init__(self):
        self.live = self.peak = 0
        self.requests = []
        self.fail = set()
        self.delay = 0.025

    async def check(self):
        return self.state

    async def run(self, a, prompt, emit):
        self.live += 1
        self.peak = max(self.peak, self.live)
        self.requests.append((a.id, prompt))
        try:
            emit(Reply(text="Partial"))
            await asyncio.sleep(self.delay)
            if a.id in self.fail:
                raise ProviderError("Mock failure")
            return Reply(text="Fixture " + a.id, usage={"input_tokens": 8}, done=True)
        finally:
            self.live -= 1


def config(**extra):
    return Config(**(dict(agents=[dict(id=k, provider="mock") for k in "abc"], chair="a") | extra))


class AsyncCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(self.temp.name)
        self.fake = Fake()
        self.engine = Engine(self.store, {"mock": self.fake})

    async def asyncTearDown(self):
        await self.engine.shutdown()
        self.store.db.close()
        self.temp.cleanup()

    def start(self, prompt="hello", **kwargs):
        return self.engine.start(Submission(config=config(**kwargs), prompt=prompt))

    async def wait(self, r):
        if r["id"] in self.engine.active:
            await self.engine.active[r["id"]][1]


class Core(AsyncCase):
    async def test_parallel_history(self):
        r = self.start()
        await self.wait(r)
        self.assertEqual(self.fake.peak, 3)
        self.assertEqual(len(set(p for _, p in self.fake.requests)), 1)
        self.assertEqual(r["status"], "completed")
        self.store.db.close()
        self.store = Store(self.temp.name)
        self.assertEqual(self.store.conversation(r["conversation"])["runs"], [r])

    async def test_failure_retains_siblings(self):
        self.fake.fail.add("b")
        r = self.start(concurrent=2)
        await self.wait(r)
        self.assertEqual(self.fake.peak, 2)
        self.assertEqual([j["status"] for j in jobs(r)], ["done", "failed", "done"])

    async def test_adapter_checks(self):
        codex, claude, agy = registry().values()
        a = Agent(id="id", provider="mock", model="model-x", effort="low")
        for p in (codex, claude, agy):
            args = p.arguments(a)
            self.assertEqual(args[args.index("--model") + 1], "model-x")
            self.assertIn("low", args)
            self.assertNotIn("--model", p.arguments(Agent(id="test", provider=p.key)))
            self.assertFalse(any("dangerous" in x for x in args))
        self.assertIn("read-only", codex.arguments(a))
        self.assertIn("", claude.arguments(a))
        self.assertIn("command(*)", str(agy.arguments(a)))
        self.assertNotIn("ANTHROPIC_API_KEY", environment())
        with self.assertRaises(ValidationError):
            Agent(id="a", provider="claude", model="--no-auth")
        with patch(
            "agora.providers.claude.probe",
            return_value='{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty"}',
        ):
            s = {}
            await claude.discover(s)
            self.assertEqual(s["auth"], "connected")
        with patch(
            "agora.providers.claude.probe", return_value='{"loggedIn":true,"authMethod":"api_key"}'
        ):
            await claude.discover(s)
            self.assertNotEqual(s["auth"], "connected")
        with patch("agora.providers.antigravity.probe", return_value="m1\tName\nm2\tName2"):
            s = {"installed": True, "models": [], "default": ""}
            await agy.discover(s)
            agy.state = s
            self.assertEqual(s["models"][1]["id"], "m2")
            with self.assertRaises(ProviderError):
                agy.validate(a)

    async def test_public_events_only(self):
        codex, claude, agy = registry().values()
        r = Reply()
        codex.event({"type": "item.completed", "item": {"type": "reasoning", "text": "private"}}, r)
        claude.event(
            {
                "type": "stream_event",
                "event": {"delta": {"type": "thinking_delta", "text": "private"}},
            },
            r,
        )
        agy.event(
            {
                "event": "step_update",
                "step_update": {"step_type": "thinking", "text_delta": "private"},
            },
            r,
        )
        self.assertEqual(r.text, "")
        agy.event(
            {
                "event": "result",
                "result": {"response": "ok", "status": "SUCCESS", "usage": {"input_tokens": 3}},
            },
            r,
        )
        self.assertEqual(r.usage, {"input_tokens": 3})
        self.assertEqual(r.text, "ok")


class Endpoints(unittest.TestCase):
    def test_auth_and_run(self):
        with tempfile.TemporaryDirectory() as root:
            with TestClient(
                create_app(root, "secret", providers={"mock": Fake()}),
                base_url="http://127.0.0.1:8743",
            ) as client:
                self.assertEqual(client.get("/api/library").status_code, 401)
                self.assertEqual(client.post("/api/unlock", content="secret").status_code, 403)
                client.headers.update({"origin": "http://127.0.0.1:8743", "x-agora": "1"})
                self.assertEqual(client.post("/api/unlock", content="secret").status_code, 200)
                self.assertEqual(
                    client.get("/api/library", headers={"host": "wrong"}).status_code, 403
                )
                r = client.post(
                    "/api/run", json={"prompt": "Hi", "config": config().model_dump()}
                ).json()
                out = client.get("/api/events/" + r["id"]).text
                self.assertIn('"status":"completed"', out)
                self.assertEqual(len(client.get("/api/library").json()["conversations"]), 1)
