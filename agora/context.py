"""Explicit, immutable source selections, never a project-wide implicit upload."""

import asyncio
import sys
from pathlib import Path

from .coding import snapshot
from .store import pack, uid

KINDS = {"Original source", "Previous AI response", "My writing"}


async def import_document(store, project, name, kind, content):
    store.project(project)
    if kind not in KINDS or not name or len(name) > 200 or "/" in name or "\\" in name:
        raise ValueError("Invalid source type or file name.")
    if len(content) > 10_000_000:
        raise ValueError("Choose a file up to 10 MB.")
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        p = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            str(Path(__file__).with_name("pdf_reader.py")),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            out, _ = await asyncio.wait_for(p.communicate(content), 16)
        except TimeoutError:
            raise ValueError("PDF extraction timed out.")
        finally:
            if p.returncode is None:
                p.kill()
                await p.wait()
        if p.returncode:
            raise ValueError(
                "Cannot extract PDF text. Use an unlocked, text-based PDF up to 200 pages."
            )
        body = out.decode("utf8")
    elif ext in (".txt", ".md", ".markdown", ".json", ".tex", ".csv"):
        try:
            body = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("Text sources must be encoded in UTF-8.")
    else:
        raise ValueError("Use Markdown, UTF-8 text, JSON, CSV, TeX or PDF.")
    if not body.strip() or "\0" in body or len(body) > 300000:
        raise ValueError("Use a nonempty text source of up to 300,000 characters.")
    key = uid()
    store.change(
        "INSERT INTO documents VALUES (?,?,?,?,?,unixepoch())", key, project, name, kind, body
    )
    return {"id": key, "name": name, "kind": kind, "size": len(body), "project": project}


def transcript(conversation):
    turns = []
    for r in conversation["runs"]:
        groups = [
            [
                dict(agent=j["agent"], response=j["text"])
                for j in s["jobs"]
                if j["status"] == "done" and not j["excluded"]
            ]
            for s in r["stages"]
        ]
        turns.append(
            dict(
                prompt=r["prompt"], answers=next((group for group in reversed(groups) if group), [])
            )
        )
    return pack(turns)


def capture(store, req, run, p):
    c = req.config
    if c.mode == "coding" and (c.files or c.writes):
        try:
            run["snapshot"] = snapshot(p.get("workspace", ""), c.files)
        except (OSError, UnicodeError):
            raise ValueError("Cannot read selected workspace files as text.")
    for src in req.sources:
        if not set(src.recipients) <= {a.id for a in c.agents}:
            raise ValueError("Review sharing after changing advisors.")
        if src.kind == "answer":
            old = store.load(src.run)
            j = next(
                (
                    x
                    for s in old["stages"]
                    for x in s["jobs"]
                    if x["id"] == src.id and x["status"] == "done"
                ),
                None,
            )
            if old["project"] != req.project or not j:
                raise ValueError("This answer is unavailable.")
            doc = dict(
                name="Selected answer",
                kind="Previous AI response",
                body=pack({"prompt": old["prompt"], "answer": j["text"]}),
            )
        elif src.kind == "document":
            doc = store.one(
                "SELECT name,kind,body FROM documents WHERE id=? AND project=?", src.id, req.project
            )
        else:
            conv = store.conversation(src.id)
            if conv["project"] != req.project:
                raise ValueError("Select conversations from this project.")
            doc = dict(name=conv["title"], kind="Conversation", body=transcript(conv))
        run["sources"].append(doc | {"id": src.id, "recipients": src.recipients})
    if sum(len(x["body"]) for x in run["sources"]) > 420000:
        raise ValueError("Choose fewer sources, up to 420,000 characters combined.")
