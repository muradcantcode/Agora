import json

from .base import CLI, ProviderError, probe, reason


class Claude(CLI):
    key, name = "claude", "Claude Code"
    efforts = ("low", "medium", "high", "xhigh", "max")
    discovery = "No list command. Use the Claude subscription default, a model ID or an alias. The CLI checks availability on use."
    stream = "Text deltas"

    async def verify_account(self):
        d = json.loads(await probe([self.path, "auth", "status", "--json"]))
        return (
            d.get("loggedIn")
            and d.get("authMethod") == "claude.ai"
            and d.get("apiProvider") == "firstParty"
        )

    async def discover(self, s):
        s["auth"] = "connected" if await self.verify_account() else "unverified"

    def arguments(self, a):
        args = [
            self.path,
            "-p",
            "--safe-mode",
            "--tools",
            "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--no-chrome",
            "--permission-mode",
            "dontAsk",
            "--output-format",
            "stream-json",
            "--verbose",
            "--include-partial-messages",
            "--prompt-suggestions",
            "false",
        ]
        if a.model:
            args += ["--model", a.model]
        if a.effort:
            args += ["--effort", a.effort]
        return args

    def event(self, d, r):
        t = d.get("type")
        if t == "system" and d.get("subtype") == "init":
            r.model = d.get("model", "")
            r.session = d.get("session_id", "")
        if t == "stream_event":
            delta = d.get("event", {}).get("delta", {})
            if delta.get("type") == "text_delta":
                r.text += delta.get("text", "")
        if t == "result":
            if d.get("is_error") or d.get("subtype") != "success":
                raise ProviderError(reason(d.get("result")))
            r.text = d.get("result") or r.text
            r.tokens(d.get("usage"))
            r.done = True
