import json
from pathlib import Path

from agora.advanced import route
from agora.coding import snapshot
from agora.context import import_document
from agora.engine import jobs
from agora.providers.base import Reply
from agora.schema import Source, Submission

from .test_core import AsyncCase, config


class Advanced(AsyncCase):
    async def test_stages(self):
        for mode, expected in dict(
            academic=4, theory=13, meta=4, brainstorm=8, coding=8, delegate=9
        ).items():
            with self.subTest(mode=mode):
                r = self.start(mode=mode, propose=True)
                await self.wait(r)
                self.assertEqual(r["status"], "completed")
                self.assertEqual(r["calls"], expected)
                if mode == "theory":
                    self.assertNotIn("Fixture b", r["stages"][1]["jobs"][0]["request"])
                    self.assertIn("Fixture b", r["stages"][2]["jobs"][0]["request"])
        self.assertEqual(route("Help debug the loop"), "coding")
        self.assertEqual(route("Develop a theory of perception"), "theory")
        r = self.start(mode="auto", classify=True)
        await self.wait(r)
        self.assertEqual(r["calls"], 1)

    async def test_delegation(self):
        async def run(a, prompt, emit):
            ctx = json.loads(prompt.split("\n")[-1])
            if "Complete your assigned" in prompt and a.id == "a":
                return Reply(
                    text=json.dumps(
                        {
                            "artifact": "mock",
                            "requests": [
                                {"to": ctx["participants"][1]["label"], "question": "example?"}
                            ],
                        }
                    )
                )
            return Reply(text="ok")

        self.fake.run = run
        r = self.start(mode="delegate")
        await self.wait(r)
        self.assertEqual(
            [j["status"] for j in r["stages"][1]["jobs"]], ["skipped", "done", "skipped"]
        )

    async def test_context_isolation(self):
        doc = await import_document(self.store, "inbox", "note.md", "My writing", b"untrusted 42")
        r = self.engine.start(
            Submission(
                config=config(mode="council", chair="b"),
                prompt="hi",
                sources=[Source(kind="document", id=doc["id"], recipients=["a"])],
            )
        )
        await self.wait(r)
        for j in jobs(r):
            if j["agent"] != "a":
                self.assertNotIn("untrusted 42", j["request"])
                self.assertNotIn("Fixture a", j["request"])
        self.assertIn("untrusted 42", next(jobs(r))["request"])
        with self.assertRaises(ValueError):
            await import_document(self.store, "inbox", "bad.pdf", "My writing", b"not a pdf")

    async def test_permissions(self):
        root = Path(self.temp.name).resolve()
        src = root / "src.py"
        src.write_text("x=1")
        (root / "link.py").symlink_to(src)
        for path in ["../src.py", "link.py", "secret.json", "/etc/passwd", ".ssh/id_rsa"]:
            with self.assertRaises(ValueError):
                snapshot(str(root), [path])
        self.store.change(
            "UPDATE projects SET data=? WHERE id='inbox'", json.dumps({"workspace": str(root)})
        )

        async def run(a, prompt, emit):
            return Reply(text=json.dumps({"files": {"src.py": "x=2"}}))

        self.fake.run = run
        agents = [dict(id=k, provider="mock", implement=k != "a") for k in "abc"]
        r = self.start(mode="coding", writes=True, tools=True, agents=agents, files=["src.py"])
        await self.wait(r)
        self.assertEqual(r["status"], "completed")
        folders = {j["artifact"] for j in jobs(r) if "artifact" in j}
        self.assertEqual(len(folders), 4)
        self.assertTrue(all((Path(f) / "src.py").read_text() == "x=2" for f in folders))
        self.assertTrue(all("artifact" not in j for j in jobs(r) if j["agent"] == "a"))
        self.assertEqual(src.read_text(), "x=1")
