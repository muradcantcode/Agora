import asyncio
import sys
import time

from agora.actions import Action, apply
from agora.engine import jobs
from agora.providers.base import CLI

from .test_core import AsyncCase


class Collaboration(AsyncCase):
    async def test_council(self):
        r = self.start(mode="council")
        await self.wait(r)
        self.assertEqual(r["calls"], 10)
        self.assertEqual(
            [s["kind"] for s in r["stages"]], ["answer", "critique", "score", "synthesis"]
        )
        a = r["stages"][1]["jobs"][0]
        self.assertNotIn("Fixture a", a["request"])
        self.assertIn("Fixture b", a["request"])
        self.assertIn("Advisor ", a["request"])
        self.assertNotIn("mock", a["request"])
        self.assertIn("weights", r["stages"][2]["jobs"][0]["request"])
        j = r["stages"][0]["jobs"][1]
        apply(self.engine, r["id"], Action(action="exclude", job=j["id"]))
        r = apply(self.engine, r["id"], Action(action="synthesize", agent="b"))
        await self.wait(r)
        self.assertEqual(r["calls"], 11)
        self.assertNotIn(j["id"], r["stages"][-1]["jobs"][0]["inputs"])

    async def test_individual_cancel_resume(self):
        r = self.start(mode="debate", rounds=2)
        await asyncio.sleep(0.01)
        j = next(jobs(r))
        await self.engine.stop(r["id"], j["id"])
        await self.wait(r)
        self.assertEqual(r["status"], "paused")
        self.assertEqual(j["status"], "canceled")
        r = apply(self.engine, r["id"], Action(action="retry", job=j["id"]))
        await self.wait(r)
        self.assertEqual(r["calls"], 17)
        self.assertEqual(r["status"], "completed")
        self.assertEqual(next(jobs(r))["attempts"][0]["status"], "canceled")
        self.assertIn("Fixture b", r["stages"][2]["jobs"][0]["request"])

    async def test_abort(self):
        r = self.start()
        await asyncio.sleep(0.01)
        await self.engine.stop(r["id"])
        self.assertEqual(r["status"], "stopped")
        self.assertEqual(self.fake.live, 0)

    async def test_timeout_and_process_cleanup(self):
        start = time.monotonic()
        with self.assertRaises(TimeoutError):
            async with asyncio.timeout(0.15):
                await CLI().execute(
                    [sys.executable, "-c", "import time;time.sleep(20)"],
                    b"hi",
                    self.temp.name,
                    lambda x: None,
                )
        self.assertLess(time.monotonic() - start, 3)

    async def test_budget(self):
        with self.assertRaises(ValueError):
            self.start(mode="council", budget=9)
        self.assertEqual(self.fake.requests, [])
