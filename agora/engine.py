import asyncio
import time
from dataclasses import asdict

from .coding import materialize, run_tests
from .context import capture
from .providers.base import ProviderError
from .schema import Config
from .store import uid
from .workflows import MODES, compose, extract_json, labels, plan, record_scores


def jobs(run):
    return (j for s in run["stages"] for j in s["jobs"])


class Engine:
    def __init__(self, store, providers, planner=plan):
        self.planner = planner
        self.store, self.providers = store, providers
        self.active = {}
        self.workers = {}
        self.listeners = {}
        self.global_limit = asyncio.Semaphore(6)

    def get(self, key):
        return self.active[key][0] if key in self.active else self.store.load(key)

    def notify(self, r, save=True):
        if save:
            self.store.save(r)
        for event in self.listeners.get(r["id"], ()):
            event.set()

    def preview(self, c, prompt):
        if not all(a.provider in self.providers for a in c.agents):
            raise ValueError("Select an installed provider.")
        mode, stages = self.planner(c, prompt)
        count = sum(len(s["jobs"]) for s in stages)
        return dict(mode=mode, count=count, stages=stages)

    def start(self, req):
        c = req.config
        preview = self.preview(c, req.prompt)
        if preview["count"] > c.budget:
            raise ValueError(
                f"This plan needs {preview['count']} calls. Increase the budget or reduce the plan."
            )
        p = self.store.project(req.project)
        if req.conversation:
            if (
                self.store.one("SELECT project FROM conversations WHERE id=?", req.conversation)[
                    "project"
                ]
                != req.project
            ):
                raise ValueError("Choose a conversation in this project.")
            if any(r["conversation"] == req.conversation for r, _ in self.active.values()):
                raise ValueError("Wait for this conversation to finish.")
        r = dict(
            id=uid(),
            conversation=req.conversation or uid(),
            project=req.project,
            created=time.time(),
            prompt=req.prompt,
            config=c.model_dump(),
            initial_config=c.model_dump(),
            labels=labels(c),
            mode=preview["mode"],
            stages=preview["stages"],
            calls=0,
            logs=[],
            sources=[],
            instructions={
                "global": self.store.setting("prefs").get("instructions", ""),
                "project": p.get("instructions", ""),
            },
        )
        capture(self.store, req, r, p)
        self.launch(r)
        return r

    def launch(self, r):
        if any(other["conversation"] == r["conversation"] for other, _ in self.active.values()):
            raise ValueError("Already running.")
        r["status"] = "running"
        r["logs"].append([time.time(), "Started"])
        self.notify(r)
        task = asyncio.create_task(self.drive(r))
        self.active[r["id"]] = (r, task)

    async def drive(self, r):
        c = Config.model_validate(r["config"])
        limit = asyncio.Semaphore(c.concurrent)
        try:
            for index, stage in enumerate(r["stages"]):
                todo = [j for j in stage["jobs"] if j["status"] == "waiting"]
                if r["calls"] + len(todo) > c.budget:
                    r["status"] = "budget"
                    break
                if todo:
                    r["current"] = index
                    r["logs"].append([time.time(), stage["kind"]])
                    tasks = []
                    for j in todo:
                        t = asyncio.create_task(self.call(r, c, index, j, limit))
                        tasks.append(t)
                        self.workers[j["id"]] = t
                    await asyncio.gather(*tasks, return_exceptions=True)
                    for j in todo:
                        self.workers.pop(j["id"], None)
                        if j["status"] in ("waiting", "running"):
                            j.update(status="canceled", ended=time.time())
                if any(j["status"] not in ("done", "skipped") for j in stage["jobs"]):
                    r["status"] = "paused"
                    break
            else:
                r["status"] = "completed"
        except asyncio.CancelledError:
            r["status"] = "stopped"
        except Exception:
            r["status"] = "paused"
            r["logs"].append([time.time(), "Workflow error. Check configuration."])
        finally:
            for j in jobs(r):
                self.workers.pop(j["id"], None)
                if j["status"] == "running":
                    j.update(status="interrupted", ended=time.time())
            self.active.pop(r["id"], None)
            r["logs"].append([time.time(), r["status"]])
            self.notify(r)

    async def call(self, r, c, index, j, limit):
        async with limit, self.global_limit:
            a = c.agent(j["agent"])
            provider = self.providers[a.provider]
            j.update(
                status="running",
                started=time.time(),
                version=provider.state.get("version", ""),
                requested_model=a.model,
                default_model=provider.state.get("default", ""),
                default_effort=provider.state.get("effort", ""),
                provider=a.provider,
                role=a.role,
            )

            def emit(reply):
                j.update(text=reply.text, model=reply.model)
                self.notify(r, False)

            try:
                try:
                    j["request"] = compose(r, c, index, j)
                except ValueError as exc:
                    raise ProviderError(str(exc)) from exc
                if not j["request"]:
                    j.update(status="skipped", error="No request addressed to this advisor.")
                    return
                if len(j["request"]) > 480000:
                    raise ProviderError(
                        "Too much context. Choose fewer sources or shorter responses."
                    )
                r["calls"] += 1
                self.notify(r)
                async with asyncio.timeout(c.timeout):
                    reply = await provider.run(a, j["request"], emit)
                data = asdict(reply)
                data.pop("done")
                j.update(data, status="done")
                kind = r["stages"][index]["kind"]
                if kind == "classify":
                    proposal = extract_json(j["text"])
                    if (
                        isinstance(proposal, dict)
                        and proposal.get("mode") in MODES
                        and proposal["mode"] != "auto"
                    ):
                        j["recommendation"] = proposal["mode"]
                if kind in ("implement", "debug") and a.implement and c.writes:
                    dest = materialize(self.store.root, r, j, extract_json(j["text"]), c.tools)
                    if c.tests:
                        j["checks"].append(await run_tests(dest))
                if kind == "score":
                    record_scores(j, c)
            except TimeoutError:
                j.update(status="failed", error=f"Timed out after {c.timeout} seconds.")
            except asyncio.CancelledError:
                j.update(status="canceled", error="Canceled by user.")
                raise
            except (ProviderError, ValueError) as e:
                j.update(
                    status="failed",
                    error=str(e) if isinstance(e, ProviderError) else "Invalid workflow input.",
                )
            except Exception:
                j.update(
                    status="failed", error="Local provider error. Check the CLI and try again."
                )
            finally:
                j["ended"] = time.time()
                j["duration"] = round(j["ended"] - j["started"], 3)
                self.notify(r)

    async def stop(self, key, job=None):
        if key in self.active:
            r, task = self.active[key]
            if job:
                if job in self.workers and any(j["id"] == job for j in jobs(r)):
                    self.workers[job].cancel()
            else:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                # A cancellation before the coroutine's first tick skips its finally block.
                if key in self.active:
                    self.active.pop(key, None)
                    r["status"] = "stopped"
                    r["logs"].append([time.time(), "stopped"])
                    self.notify(r)

    async def shutdown(self):
        await asyncio.gather(*(self.stop(k) for k in list(self.active)))
