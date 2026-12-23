import asyncio
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .actions import Action, apply
from .context import import_document
from .engine import Engine
from .library import install
from .providers import registry
from .schema import Submission
from .store import Store, pack
from .workflows import MODES

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def failure(msg, status=400):
    return JSONResponse({"error": msg}, status)


def create_app(root, secret, port=8743, providers=None):
    store = Store(root)
    engine = Engine(store, providers or registry())
    origin = f"http://127.0.0.1:{port}"

    async def check():
        return await asyncio.gather(*(p.check() for p in engine.providers.values()))

    @asynccontextmanager
    async def lifespan(app):
        app.state.startup = asyncio.create_task(check())
        yield
        await engine.shutdown()
        app.state.startup.cancel()
        await asyncio.gather(app.state.startup, return_exceptions=True)
        store.db.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.engine = engine

    @app.middleware("http")
    async def guard(req: Request, call_next):
        h = req.headers
        if (
            h.get("host") != origin[7:]
            or h.get("origin", origin) != origin
            or h.get("sec-fetch-site") == "cross-site"
        ):
            return failure("Local access only.", 403)
        if req.method != "GET" and (h.get("origin") != origin or h.get("x-agora") != "1"):
            return failure("Open Agora from its launcher.", 403)
        if (
            not h.get("content-length", "0").isdigit()
            or int(h.get("content-length", "0")) > 12_000_000
            or "transfer-encoding" in h
        ):
            return failure("Request too large.", 413)
        if req.url.path.startswith("/api/") and req.url.path != "/api/unlock":
            if not secrets.compare_digest(req.cookies.get("agora", "").encode(), secret.encode()):
                return failure("Open Agora.app to reconnect.", 401)
        res = await call_next(req)
        res.headers["Cache-Control"] = (
            "no-store" if not req.url.path.startswith("/static/") else "no-cache"
        )
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
            "object-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        res.headers["Referrer-Policy"] = "no-referrer"
        res.headers["X-Content-Type-Options"] = "nosniff"
        return res

    @app.exception_handler(ValueError)
    async def bad(req, e):
        return failure(str(e)[:280])

    @app.exception_handler(RequestValidationError)
    async def invalid(req, e):
        err = e.errors()[0]
        return failure(f"{'.'.join(map(str, err['loc'][1:]))} {err['msg']}"[:250], 422)

    @app.get("/")
    async def home():
        return FileResponse(WEB / "index.html")

    tickets = {}

    @app.post("/api/launch-ticket")
    async def launch_ticket():
        now = time.monotonic()
        for token in list(tickets):
            if tickets[token] < now:
                tickets.pop(token)
        token = secrets.token_urlsafe(32)
        tickets[token] = now + 60
        return {"ticket": token}

    @app.post("/api/unlock")
    async def unlock(req: Request):
        raw = await req.body()
        valid = tickets.pop(raw.decode("ascii", "replace"), 0) >= time.monotonic()
        if not valid and not secrets.compare_digest(raw, secret.encode()):
            return failure("Start Agora from this Mac.", 401)
        res = JSONResponse({"ok": True})
        res.set_cookie("agora", secret, httponly=True, samesite="strict", path="/api/")
        return res

    @app.get("/api/library")
    async def library():
        return store.library() | {
            "modes": MODES,
            "active": {r["conversation"]: key for key, (r, _) in engine.active.items()},
        }

    @app.post("/api/documents")
    async def upload(project: str, kind: str, file: UploadFile):
        return await import_document(
            store, project, file.filename, kind, await file.read(10_000_001)
        )

    @app.get("/api/documents/{key}")
    async def doc(key: str):
        return store.one("SELECT * FROM documents WHERE id=?", key)

    @app.get("/api/providers")
    async def providers_list():
        await asyncio.shield(app.state.startup)
        return [p.state for p in engine.providers.values()]

    @app.post("/api/check")
    async def refresh():
        return await check()

    @app.post("/api/preview")
    async def preview(data: Submission):
        return engine.preview(data.config, data.prompt)

    @app.post("/api/run")
    async def start(data: Submission):
        await asyncio.shield(app.state.startup)
        return engine.start(data)

    @app.get("/api/conversations/{cid}")
    async def conversation(cid: str):
        return store.conversation(cid)

    @app.get("/api/runs/{key}")
    async def run(key: str):
        return engine.get(key)

    @app.post("/api/runs/{key}/stop")
    async def stop(key: str, job: str | None = None):
        await engine.stop(key, job)
        return engine.get(key)

    @app.post("/api/runs/{key}/action")
    async def action(key: str, action: Action):
        await asyncio.shield(app.state.startup)
        return apply(engine, key, action)

    @app.get("/api/events/{key}")
    async def events(key: str):
        engine.get(key)

        async def watch():
            event = asyncio.Event()
            listeners = engine.listeners.setdefault(key, set())
            listeners.add(event)
            last_update = None
            previous = {}
            try:
                while True:
                    event.clear()
                    r = engine.get(key)
                    active = key in engine.active
                    if not active or last_update != r["updated"]:
                        last_update = r["updated"]
                        previous = {
                            j["id"]: j["text"] for stage in r["stages"] for j in stage["jobs"]
                        }
                        payload = r
                    else:
                        # During token streaming avoid resending the full source library and requests.
                        changes = {}
                        for stage in r["stages"]:
                            for j in stage["jobs"]:
                                if j["status"] != "running":
                                    continue
                                old = previous.get(j["id"], "")
                                offset = len(old) if j["text"].startswith(old) else 0
                                changes[j["id"]] = {
                                    "append": bool(offset),
                                    "text": j["text"][offset:],
                                    "model": j.get("model", ""),
                                }
                                previous[j["id"]] = j["text"]
                        payload = {"changes": changes}
                    yield "data: " + pack(payload) + "\n\n"
                    if not active:
                        break
                    try:
                        await asyncio.wait_for(event.wait(), 15)
                        await asyncio.sleep(0.12)
                    except TimeoutError:
                        yield ": keep alive\n\n"
            finally:
                listeners.discard(event)
                if not listeners:
                    engine.listeners.pop(key, None)

        return StreamingResponse(watch(), media_type="text/event-stream")

    install(app, store, engine)

    @app.post("/api/quit")
    async def quit_server():
        if getattr(app.state, "desktop", False):
            await engine.shutdown()
            asyncio.get_running_loop().call_later(0.25, app.state.shutdown)
        return {"ok": True}

    app.mount("/static", StaticFiles(directory=WEB))
    return app
