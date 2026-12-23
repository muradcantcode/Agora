import time
from typing import Literal

from pydantic import Field

from .schema import ID, Config, Strict
from .workflows import debate, stage


class Action(Strict):
    action: Literal["exclude", "retry", "resume", "continue", "synthesize", "round", "critique"]
    agent: ID | None = None
    job: ID | None = None
    budget: int | None = Field(default=None, ge=1, le=64)


def apply(engine, key, action):
    if key in engine.active:
        raise ValueError("Stop or finish the run first.")
    r = engine.store.load(key)
    c = Config.model_validate(r["config"])
    all_jobs = [j for s in r["stages"] for j in s["jobs"]]
    selected = next((x for x in all_jobs if x["id"] == action.job), None)
    if action.action == "exclude":
        if not selected or selected["status"] != "done":
            raise ValueError("Choose a completed response.")
        selected["excluded"] = not selected["excluded"]
        r["logs"].append(
            [time.time(), "Excluded" if selected["excluded"] else "Restored", selected["id"]]
        )
        engine.notify(r)
        return r
    if action.budget:
        c.budget = action.budget
    if action.agent:
        if action.agent not in [a.id for a in c.agents]:
            raise ValueError("Select an advisor from this run.")
        c.chair = action.agent
    if action.action in ("round", "synthesize", "critique"):
        if r["status"] != "completed":
            raise ValueError("Finish the remaining stages first.")
        if action.action == "critique":
            r["stages"].append(stage("critique", [c.chair]))
        if action.action == "round":
            n = max((s["round"] for s in r["stages"] if s["kind"] == "rebuttal"), default=0) + 1
            if n > 8 or len(c.members) < 2:
                raise ValueError("Debate requires two advisors and permits up to eight rounds.")
            r["stages"].extend(debate(c.members, n))
        if action.action == "synthesize" or (action.action == "round" and c.synthesis):
            r["stages"].append(stage("synthesis", [c.chair]))
    else:
        if r["status"] == "completed":
            raise ValueError("This run has already finished.")
        if action.action == "retry" and (
            not selected or selected["status"] not in ("failed", "canceled", "interrupted")
        ):
            raise ValueError("Choose an unsuccessful call.")
        for s in r["stages"]:
            for j in s["jobs"]:
                if j["status"] in ("failed", "canceled", "interrupted"):
                    if action.action == "continue":
                        j["status"] = "skipped"
                    elif action.action == "resume" or selected is j:
                        old = {k: v for k, v in j.items() if k != "attempts"}
                        j["attempts"].append(old)
                        j.update(status="waiting", error="", text="", inputs=[])
                if s["kind"] == "synthesis" and j["status"] == "waiting":
                    j["agent"] = c.chair
    need = sum(j["status"] == "waiting" for s in r["stages"] for j in s["jobs"])
    if r["calls"] + need > c.budget:
        raise ValueError(
            f"This action needs {r['calls'] + need} total calls. Raise the budget explicitly."
        )
    r["config"] = c.model_dump()
    r["logs"].append([time.time(), action.model_dump(exclude_none=True)])
    engine.launch(r)
    return r
