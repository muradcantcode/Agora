import json
import shutil
from typing import Literal

from fastapi import Response
from pydantic import Field

from .coding import workspace
from .schema import ID, Config, Name, Strict, Text
from .store import uid


class Settings(Strict):
    instructions: Text = ""
    defaults: Config | None = None
    theme: Literal["light", "dark", "system"] = "system"


class Project(Strict):
    id: ID | None = None
    name: Name
    instructions: Text = ""
    workspace: str = Field(default="", max_length=1000)
    description: Text = ""
    notes: Text = ""
    decisions: Text = ""
    defaults: Config | None = None
    presets: dict[Name, Config] = Field(default_factory=dict, max_length=40)


class Rename(Strict):
    title: Name


def markdown(c):
    blocks = ["# " + c["title"]]
    for r in c["runs"]:
        blocks.extend(["## " + r["mode"].capitalize(), r["prompt"]])
        for s in r["stages"]:
            blocks.append("### " + s["kind"].capitalize() + f" · Round {s['round']}")
            for j in s["jobs"]:
                a = next(a for a in r["config"]["agents"] if a["id"] == j["agent"])
                model = j.get("model") or a["model"] or j.get("default_model") or "default"
                blocks.append(f"#### {a['provider']} · {model} · {j['status']}")
                if j.get("text"):
                    blocks.append(j["text"])
                if j.get("error"):
                    blocks.append(j["error"])
                if j.get("checks"):
                    blocks.extend(j["checks"])
        if r["sources"]:
            blocks.append("### Sources")
            blocks.extend([x["name"] + " · " + x["kind"] for x in r["sources"]])
    return "\n\n".join(blocks) + "\n"


def install(app, store, engine):
    @app.post("/api/settings")
    async def prefs(data: Settings):
        store.change("INSERT OR REPLACE INTO settings VALUES ('prefs',?)", data.model_dump_json())
        return data

    @app.post("/api/projects")
    async def project(data: Project):
        if data.workspace:
            data.workspace = str(workspace(data.workspace))
        key = data.id or uid()
        if data.id:
            store.project(key)
        store.change(
            "INSERT INTO projects VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,data=excluded.data",
            key,
            data.name,
            data.model_dump_json(exclude={"id", "name"}),
        )
        return store.project(key)

    @app.post("/api/conversations/{cid}/rename")
    async def rename(cid: str, data: Rename):
        store.change("UPDATE conversations SET title=? WHERE id=?", data.title, cid)
        return data

    @app.post("/api/delete/{kind}/{key}")
    async def delete(kind: str, key: str):
        if kind not in ("conversations", "projects", "documents") or key == "inbox":
            raise ValueError("Cannot remove this item.")
        if kind == "projects":
            targets = store.rows("SELECT id FROM conversations WHERE project=?", key)
        elif kind == "conversations":
            targets = [dict(id=key)]
        else:
            targets = []
        if any(c["id"] == r["conversation"] for c in targets for r, t in engine.active.values()):
            raise ValueError("Stop the workflow before deleting it.")
        for c in targets:
            for r in store.rows("SELECT id FROM runs WHERE conversation=?", c["id"]):
                path = store.root / "artifacts" / r["id"]
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
        store.change(f"DELETE FROM {kind} WHERE id=?", key)
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return {"removed": True}

    @app.get("/api/search")
    async def search(q: str):
        if not q.strip():
            return []
        rows = store.rows(
            """SELECT DISTINCT c.id FROM conversations c JOIN runs r ON r.conversation=c.id
         WHERE instr(lower(c.title),lower(?)) OR instr(lower(json_extract(r.data,'$.prompt')),lower(?))
         OR EXISTS(SELECT 1 FROM json_each(r.data,'$.stages') s,json_each(s.value,'$.jobs') j
         WHERE instr(lower(json_extract(j.value,'$.text')),lower(?)))""",
            q,
            q,
            q,
        )
        return [r["id"] for r in rows]

    @app.get("/api/export/{kind}/{key}")
    async def export(kind: str, key: str, fmt: Literal["json", "md"] = "json"):
        if kind == "conversation":
            data = store.conversation(key)
        elif kind == "run":
            r = engine.get(key)
            data = {"title": r["prompt"][:72], "runs": [r]}
        elif kind == "project":
            data = dict(
                project=store.project(key),
                documents=store.rows("SELECT * FROM documents WHERE project=?", key),
                conversations=[
                    store.conversation(c["id"])
                    for c in store.rows("SELECT id FROM conversations WHERE project=?", key)
                ],
            )
        else:
            raise ValueError("Select an export type.")
        if fmt == "md":
            out = (
                markdown(data)
                if kind != "project"
                else "\n\n".join(markdown(c) for c in data["conversations"])
            )
        else:
            out = json.dumps({"format": "agora/1", **data}, ensure_ascii=False, indent=2)
        return Response(
            out,
            media_type="text/markdown" if fmt == "md" else "application/json",
            headers={
                "Content-Disposition": f'attachment; filename="agora-{kind}-{key[:10]}.{fmt}"'
            },
        )
