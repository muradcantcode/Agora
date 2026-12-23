import json
import sqlite3
import time
import uuid
from pathlib import Path


def uid():
    return uuid.uuid4().hex


def pack(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


class Store:
    """One local writer on the asyncio event loop. Checkpoint each transition atomically."""

    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True, mode=0o700, parents=True)
        self.db = sqlite3.connect(self.root / "agora.sqlite", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        PRAGMA secure_delete=ON;
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT,data TEXT);
        INSERT OR IGNORE INTO projects VALUES ('inbox','Personal','{}');
        CREATE TABLE IF NOT EXISTS conversations(
          id TEXT PRIMARY KEY,project TEXT REFERENCES projects ON DELETE CASCADE,title TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS runs(
          id TEXT PRIMARY KEY,conversation TEXT REFERENCES conversations ON DELETE CASCADE,
          created REAL,status TEXT,data TEXT);
        CREATE INDEX IF NOT EXISTS turns ON runs(conversation,created);
        CREATE TABLE IF NOT EXISTS documents(
          id TEXT PRIMARY KEY,project TEXT REFERENCES projects ON DELETE CASCADE,
          name TEXT,kind TEXT,body TEXT,created REAL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,data TEXT);
        """)
        for r in self.rows("SELECT data FROM runs WHERE status='running'"):
            data = json.loads(r["data"])
            data["status"] = "interrupted"
            for stage in data["stages"]:
                for j in stage["jobs"]:
                    if j["status"] == "running":
                        j.update(status="interrupted", error="Server stopped during this call.")
            self.save(data)

    def rows(self, sql, *params):
        return [dict(r) for r in self.db.execute(sql, params)]

    def one(self, sql, *params):
        r = self.db.execute(sql, params).fetchone()
        if not r:
            raise ValueError("This item does not exist.")
        return dict(r)

    def change(self, sql, *params):
        with self.db:
            self.db.execute(sql, params)

    def setting(self, key):
        row = self.db.execute("SELECT data FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else {}

    def project(self, key):
        r = self.one("SELECT * FROM projects WHERE id=?", key)
        return {"id": r["id"], "name": r["name"], **json.loads(r["data"])}

    def library(self):
        return dict(
            projects=[
                self.project(r["id"]) for r in self.rows("SELECT id FROM projects ORDER BY rowid")
            ],
            conversations=self.rows(
                "SELECT c.*, (SELECT json_extract(r.data,'$.mode') FROM runs r WHERE r.conversation=c.id ORDER BY r.created DESC LIMIT 1) AS mode FROM conversations c ORDER BY updated DESC"
            ),
            documents=self.rows(
                "SELECT id,project,name,kind,length(body) AS size FROM documents ORDER BY created DESC"
            ),
            settings=self.setting("prefs"),
        )

    def save(self, r):
        r["updated"] = time.time()
        with self.db:
            self.db.execute(
                "INSERT INTO conversations VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET updated=excluded.updated",
                (r["conversation"], r["project"], " ".join(r["prompt"].split())[:72], r["updated"]),
            )
            self.db.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,data=excluded.data",
                (r["id"], r["conversation"], r["created"], r["status"], pack(r)),
            )

    def load(self, key):
        return json.loads(self.one("SELECT data FROM runs WHERE id=?", key)["data"])

    def conversation(self, key):
        c = self.one("SELECT * FROM conversations WHERE id=?", key)
        c["runs"] = [
            json.loads(i["data"])
            for i in self.rows("SELECT data FROM runs WHERE conversation=? ORDER BY created", key)
        ]
        return c
