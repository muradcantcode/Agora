"""Per-install, single-instance desktop control. Never prints launch credentials."""

import asyncio
import fcntl
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".agora"
PORT = 8743
ORIGIN = f"http://127.0.0.1:{PORT}"
PID = DATA / "server.pid"
SECRET = DATA / "browser.key"
client = build_opener(ProxyHandler({}))


def key():
    return SECRET.read_text().strip()


def request(action="library", post=False):
    req = Request(
        ORIGIN + "/api/" + action,
        headers={"Cookie": "agora=" + key(), "Origin": ORIGIN, "X-Agora": "1"},
        data=b"" if post else None,
    )
    with client.open(req, timeout=4) as r:
        return json.load(r)


def running():
    try:
        # A stale PID alone cannot establish that this install owns the port.
        with (DATA / "server.lock").open("a") as check:
            try:
                fcntl.flock(check, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return False
            except BlockingIOError:
                pass
        if PID.exists():
            os.kill(int(PID.read_text()), 0)
            return "projects" in request()
    except (OSError, ValueError):
        pass
    return False


def serve():
    import uvicorn

    from .server import create_app

    with (DATA / "server.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        PID.unlink(missing_ok=True)
        listener = socket.socket()
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", PORT))
        if not SECRET.exists():
            SECRET.write_text(secrets.token_urlsafe(32))
        app = create_app(DATA, key(), PORT)
        app.state.desktop = True
        PID.write_text(str(os.getpid()))
        try:
            config = uvicorn.Config(
                app,
                host="127.0.0.1",
                port=PORT,
                access_log=False,
                log_config=None,
                log_level="critical",
                proxy_headers=False,
                ws="none",
                timeout_graceful_shutdown=6,
            )
            server = uvicorn.Server(config)
            app.state.shutdown = lambda: setattr(server, "should_exit", True)
            server.run(sockets=[listener])
        finally:
            listener.close()
            PID.unlink(missing_ok=True)


def start(open_browser):
    if not running():
        p = subprocess.Popen(
            [sys.executable, "-m", "agora.control", "serve"],
            cwd=ROOT,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(120):
            if running():
                break
            if p.poll() not in (None, 0):
                break
            time.sleep(0.1)
        if not running():
            sys.exit(
                "Agora could not start. Check port 8743 and run setup.command to repair the installation."
            )
    if open_browser:
        subprocess.run(
            ["/usr/bin/open", ORIGIN + "/#" + request("launch-ticket", True)["ticket"]], check=True
        )
    print("Agora is running on this Mac at " + ORIGIN)


async def doctor():
    import fastapi
    import pypdf
    import python_multipart
    import uvicorn

    from .providers import registry

    print(
        "Python",
        sys.version.split()[0],
        "· FastAPI",
        fastapi.__version__,
        "· Uvicorn",
        uvicorn.__version__,
        "· PDF",
        pypdf.__version__,
        "· Multipart",
        python_multipart.__version__,
    )
    for s in await asyncio.gather(*(p.check() for p in registry().values())):
        print(
            s["name"],
            s["version"],
            "·",
            s["auth"],
            "·",
            len(s["models"]) or "no list",
            "·",
            s["note"],
        )


def main():
    os.umask(0o077)
    DATA.mkdir(exist_ok=True, mode=0o700)
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    if action == "serve":
        serve()
    elif action == "start":
        start("--no-open" not in sys.argv)
    elif action == "stop":
        if running():
            request("quit", True)
            for _ in range(100):
                if not PID.exists():
                    break
                time.sleep(0.1)
            if running():
                sys.exit("Agora is still shutting down.")
        print("Agora stopped.")
    elif action == "doctor":
        asyncio.run(doctor())
    elif action == "status":
        print("Running" if running() else "Stopped")
    else:
        sys.exit("Use start, stop, status or doctor.")


if __name__ == "__main__":
    main()
