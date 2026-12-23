"""Subprocess boundary. Only public answer events cross into the engine."""

import asyncio
import contextlib
import json
import os
import re
import shutil
import signal
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

SEARCH = os.pathsep.join(
    [
        str(Path.home() / ".local/bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
        "/usr/sbin",
        "/sbin",
    ]
)
LIMIT = 2_000_000


def environment():
    # Start clean. Leave keychain access and credentials to the official binary.
    env = {
        k: os.environ[k]
        for k in (
            "HOME",
            "USER",
            "LOGNAME",
            "TMPDIR",
            "LANG",
            "LC_ALL",
            "SHELL",
            "__CF_USER_TEXT_ENCODING",
        )
        if k in os.environ
    }
    return env | {"PATH": SEARCH, "NO_COLOR": "1", "TERM": "dumb"}


class ProviderError(Exception):
    pass


def reason(message):
    # Raw stderr and provider error bodies can include private material.
    t = str(message).lower()
    for keywords, msg in [
        (
            ("quota", "rate limit", "usage limit", "capacity", "overloaded", "429", "credits"),
            "Usage limit or capacity reached. Check the subscription in the official CLI.",
        ),
        (
            ("sign in", "login", "log in", "auth", "401", "403"),
            "Sign-in or account access required. Check the official CLI.",
        ),
        (
            ("model", "effort"),
            "Model or effort unavailable. Refresh models or select a different setting.",
        ),
        (
            ("timeout", "network", "connect", "offline", "socket"),
            "Connection failed. Check the network and provider.",
        ),
        (
            ("flag", "argument", "option"),
            "This CLI rejected an option. Check its installed version.",
        ),
        (("context", "too long", "too large"), "Context too large. Reduce the selected material."),
        (
            ("permission", "blocked"),
            "The provider blocked the operation under its permission policy.",
        ),
    ]:
        if any(s in t for s in keywords):
            return msg
    return "The CLI could not complete this request. Check the official CLI and retry manually."


async def terminate(p):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, sig)
        try:
            await asyncio.wait_for(p.wait(), 1.5)
            break
        except asyncio.TimeoutError:
            continue


async def spawn(argv, cwd):
    return await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=environment(),
        cwd=cwd,
        start_new_session=True,
        limit=LIMIT,
    )


async def probe(argv, timeout=22, *, include_stderr=False):
    with tempfile.TemporaryDirectory(prefix="agora-check-") as cwd:
        p = await spawn(argv, cwd)
        try:
            out, err = await asyncio.wait_for(p.communicate(), timeout)
            if p.returncode:
                raise ProviderError(reason(err.decode(errors="ignore")))
            return (out + (err if include_stderr else b"")).decode(errors="replace").strip()
        finally:
            if p.returncode is None:
                await terminate(p)


@dataclass
class Reply:
    text: str = ""
    model: str = ""
    usage: dict = field(default_factory=dict)
    session: str = ""
    done: bool = False

    def tokens(self, usage):
        if isinstance(usage, dict):
            self.usage = {
                k: v
                for k, v in usage.items()
                if isinstance(v, int) and re.fullmatch(r"[a-z_]*(tokens|token_count)", k)
            }


class CLI:
    key = ""
    name = ""
    efforts = ()
    discovery = ""
    stream = ""

    def __init__(self):
        self.state = {}
        self.lock = asyncio.Lock()

    @property
    def path(self):
        return shutil.which(self.key, path=SEARCH)

    async def check(self):
        async with self.lock:
            s = dict(
                id=self.key,
                name=self.name,
                installed=bool(self.path),
                version="",
                auth="unknown",
                models=[],
                efforts=list(self.efforts),
                note=self.discovery,
                stream=self.stream,
                default="",
                effort="",
            )
            if self.path:
                try:
                    v = await probe([self.path, "--version"])
                    s["version"] = re.search(r"\d+\.\d+(?:\.\d+)?", v)[0]
                    await self.discover(s)
                except (OSError, ValueError, TypeError, KeyError, ProviderError, TimeoutError) as e:
                    s["note"] = "Could not finish the check. " + (
                        str(e) if isinstance(e, ProviderError) else "Refresh or check the CLI."
                    )
            else:
                s["note"] = "CLI not installed in a supported location."
            self.state = s
            return s

    def validate(self, agent):
        s = self.state
        if not s.get("installed"):
            raise ProviderError(f"{self.name} is missing. Check Settings.")
        if s["auth"] != "connected":
            raise ProviderError(
                f"{self.name} subscription not confirmed. Refresh connections in Settings."
            )
        choices = {x["id"]: x for x in s["models"]}
        if (
            agent.model
            and agent.model not in choices
            and (self.key == "agy" or (choices and not agent.manual))
        ):
            raise ProviderError(
                "Model is no longer listed. Refresh, select another or use a supported manual ID."
            )
        levels = choices.get(agent.model or s["default"], {}).get("efforts", self.efforts)
        if agent.effort and agent.effort not in levels:
            raise ProviderError("Unsupported reasoning effort for this selection.")

    def encode(self, prompt):
        return prompt.encode()

    async def verify_account(self):
        """Adapters with an explicit sign-in command recheck it before sending."""
        return self.state.get("auth") == "connected"

    async def run(self, agent, prompt, emit):
        self.validate(agent)
        if not await self.verify_account():
            self.state["auth"] = "unverified"
            raise ProviderError("Subscription sign-in changed. Check the CLI and refresh Settings.")
        with tempfile.TemporaryDirectory(prefix="agora-call-") as cwd:
            return await self.execute(self.arguments(agent), self.encode(prompt), cwd, emit)

    async def execute(self, argv, data, cwd, emit):
        reply = Reply()
        p = await spawn(argv, cwd)

        async def drain():
            tail = b""
            while chunk := await p.stderr.read(8192):
                tail = (tail + chunk)[-8192:]
            return tail.decode(errors="ignore")

        async def feed():
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                p.stdin.write(data)
                await p.stdin.drain()
                p.stdin.close()
                await p.stdin.wait_closed()

        bg = [asyncio.create_task(drain()), asyncio.create_task(feed())]
        try:
            async for line in p.stdout:
                try:
                    d = json.loads(line)
                except (ValueError, UnicodeError):
                    continue
                prev = (reply.text, reply.model)
                if isinstance(d, dict):
                    self.event(d, reply)
                if len(reply.text) > LIMIT:
                    raise ProviderError("Answer exceeded the local size limit.")
                if prev != (reply.text, reply.model):
                    emit(reply)
            await p.wait()
            stderr, _ = await asyncio.gather(*bg)
            if p.returncode or not reply.done or not reply.text.strip():
                raise ProviderError(reason(stderr))
            if re.search(
                r"fall(?:ing)? back to (?:the )?(?:default )?model|model .{0,80}(?:unavailable|not found).{0,60}using",
                stderr,
                re.I,
            ):
                raise ProviderError("Provider reported a model fallback. Result withheld.")
            return reply
        finally:
            if p.returncode is None:
                await terminate(p)
            for task in bg:
                task.cancel()
            await asyncio.gather(*bg, return_exceptions=True)
