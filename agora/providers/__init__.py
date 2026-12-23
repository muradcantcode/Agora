from .antigravity import Antigravity
from .claude import Claude
from .codex import Codex


def registry():
    return {c.key: c() for c in (Codex, Claude, Antigravity)}
