import json
import re
from pathlib import Path

from .base import CLI, ProviderError, probe, reason


def defaults():
    """Only carry model and effort into a session without personal plugins or hooks."""
    prefs = {}
    try:
        with (Path.home() / ".codex/config.toml").open() as f:
            for line in f:
                if line.strip().startswith("["):
                    break
                m = re.fullmatch(
                    r"""\s*(model|model_reasoning_effort)\s*=\s*['"]([\w.-]+)['"]\s*(?:#.*)?""",
                    line,
                )
                if m:
                    prefs[m[1]] = m[2]
    except OSError:
        pass
    return prefs.get("model", ""), prefs.get("model_reasoning_effort", "")


class Codex(CLI):
    key, name = "codex", "Codex"
    efforts = ("low", "medium", "high", "xhigh", "max")
    discovery = "Catalog from codex debug models. Access depends on your plan."
    stream = "Completed message blocks"

    async def verify_account(self):
        # login status writes to stderr in some releases.
        status = await probe([self.path, "login", "status"], 10, include_stderr=True)
        return "logged in using chatgpt" in status.lower()

    async def discover(self, s):
        s["auth"] = "connected" if await self.verify_account() else "unverified"
        s["default"], s["effort"] = defaults()
        data = json.loads(await probe([self.path, "debug", "models"]))
        s["models"] = [
            dict(
                id=m["slug"],
                name=m["display_name"],
                efforts=[x["effort"] for x in m.get("supported_reasoning_levels", [])],
            )
            for m in data["models"]
            if m.get("visibility") == "list"
        ]
        s["efforts"] = list(dict.fromkeys(l for m in s["models"] for l in m["efforts"])) or list(
            self.efforts
        )

    def arguments(self, a):
        args = [
            self.path,
            "--no-daemon",
            "-a",
            "never",
            "exec",
            "--json",
            "--ephemeral",
            "--skip-git-repo-check",
            "--ignore-user-config",
            "--sandbox",
            "read-only",
            "--web-search",
            "disabled",
            "--no-read-memories",
            "--no-subagents",
            "--disable",
            "shell_tool",
            "--disable",
            "apps",
            "--disable",
            "plugins",
            "--disable",
            "multi_agent",
            "--reasoning-summary",
            "none",
        ]
        model = a.model or self.state.get("default")
        effort = a.effort or (self.state.get("effort") if not a.model else "")
        if model:
            args.extend(["--model", model])
        if effort:
            args.extend(["--effort", effort])
        return args + ["-"]

    def event(self, d, r):
        t = d.get("type")
        if t == "thread.started":
            r.session = d.get("thread_id", "")
        if t == "item.completed":
            item = d.get("item", {})
            if item.get("type") == "agent_message":
                r.text = (r.text + "\n\n" + item.get("text", "")).strip()
        if t == "turn.completed":
            r.tokens(d.get("usage"))
            r.done = True
        if t == "turn.failed":
            raise ProviderError(reason(d.get("error")))
