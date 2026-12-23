import json
import re

from .base import CLI, ProviderError, probe, reason

RULES = dict(
    useG1Credits=False,
    showThinking=False,
    modelProvider="",
    permissions={
        "deny": [
            x + "(*)"
            for x in ("command", "mcp", "read_file", "write_file", "read_url", "execute_url")
        ]
    },
)


class Antigravity(CLI):
    key, name = "agy", "Antigravity"
    efforts = ("none", "low", "medium", "high", "xhigh", "max")
    discovery = "Google account catalog. Model IDs must match agy models. Claude here uses Google. Connection inferred from catalog access."
    stream = "Public response steps"

    async def discover(self, s):
        out = await probe([self.path, "models"], 35)
        for line in out.splitlines():
            parts = line.strip().split("\t", 1)
            if len(parts) == 2 and re.fullmatch(r"[\w./:-]+", parts[0]):
                s["models"].append(dict(id=parts[0], name=parts[1].strip()))
        s["auth"] = "connected" if s["models"] else "unverified"

    def arguments(self, a):
        args = [
            self.path,
            "--no-server",
            "--sandbox",
            "--mode",
            "plan",
            "--disable-slash-commands",
            "--settings",
            json.dumps(RULES),
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
        ]
        if a.model:
            args += ["--model", a.model]
        if a.effort:
            args += ["--effort", a.effort]
        return args

    def encode(self, prompt):
        return (
            json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"
        ).encode()

    def event(self, d, r):
        t = d.get("event")
        if t == "init":
            r.session = d.get("conversation_id", "")
            r.model = d.get("init", {}).get("model", "")
        if t == "step_update":
            step = d.get("step_update", {})
            if step.get("step_type") == "agent_response":
                r.text += step.get("text_delta", "")
        if t == "result":
            result = d.get("result", {})
            if result.get("status") != "SUCCESS":
                raise ProviderError(reason(result.get("error")))
            r.text = result.get("response") or r.text
            r.tokens(result.get("usage"))
            r.done = True
