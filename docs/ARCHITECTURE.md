# Architecture

## Request lifecycle

1. The native launcher runs the sibling start script. `agora/control.py` takes an advisory lock, binds a single IPv4 loopback socket and opens the default browser with a short-lived launch ticket. The browser removes the fragment, exchanges the ticket for an HttpOnly, SameSite Strict cookie and requests its library.
2. `agora/server.py` checks the host, origin, request size, session and mutation header. It serves only bundled static files and local routes. Pydantic validates configuration in `schema.py`. The server disables public API documentation, cross-origin sharing, proxy headers and access logs. This is a single-user design. Processes running as the same OS user are inside the trust boundary.
3. `workflows.py` and `advanced.py` turn the task and configuration into bounded stages with an ordered job list. A planner can be injected into `Engine`. Preview and submission use the same plan. Submissions exceeding the budget fail before provider calls. No provider is needed for routine scheduling.
4. `context.py` snapshots selected text. The composer separates user tasks, instructions, source material and peer messages in JSON. Each job receives only eligible earlier stages. A job's output audience is the intersection of its input audiences. Initial peers cannot see concurrent answers. The server chooses the stage, recipient and permission policy. Text cannot grant authority.
5. `engine.py` schedules jobs with per-run and shared asyncio semaphores. Each advisor gets its own fresh CLI process, working directory and process group. Only public text, CLI-reported usage and operational events cross the adapter boundary. SSE transmits checkpoints and changes between them. The browser renders sanitized Markdown, highlighted code and restricted KaTeX.
6. `store.py` checkpoints transitions atomically in SQLite WAL mode. A running record found after restart becomes interrupted. `actions.py` appends new stages or requeues only unsuccessful calls. No automatic expensive retry occurs. Each failed attempt retains a separate record.

## Provider contracts

`agora/providers/base.py` defines installation checks, the sanitized subprocess environment, stream processing, process-group termination and error classification. Add a subclass, register it in `providers/__init__.py` and supply its visible name in `web/ui.js`. Use command arrays and stdin. Do not copy provider credentials or pass prompt text to a shell.

| Adapter | Account and models | Execution policy |
| --- | --- | --- |
| Codex | ChatGPT login status and filtered `codex debug models` catalog | Ephemeral read-only exec. User hooks and plugin configuration are omitted. Only simple top-level model and effort defaults are carried forward. Search, shell, apps, plugins and subagents are disabled. |
| Claude Code | First-party Claude sign-in through its own CLI. Manual model or alias accepted | Safe mode, empty tool set, strict MCP configuration, no browser integration or session file. Public text deltas and final results only. |
| Antigravity | Successful `agy models` access is a connection indicator. IDs must match its catalog | Embedded server, sandbox, plan mode, disabled slash commands, per-invocation file, URL, command and MCP deny rules. Additional AI credit use is set off for the invocation. |

The supported interfaces were checked against installed CLI help and the [Codex configuration reference](https://developers.openai.com/codex/config-reference/), [Claude Code usage guidance](https://code.claude.com/docs/en/legal-and-compliance), [Google headless protocol](https://antigravity.google/docs/cli/headless/), [Google permission rules](https://antigravity.google/docs/permissions/) and [Google settings](https://antigravity.google/docs/settings/?tab=cli). Each person installs and signs into the official clients independently. Agora offers no shared sign-in, subscription resale, credential proxy or API-key fallback. Check current provider terms before deployment beyond personal use.

## Persistence and experiments

The private directory contains projects, settings, documents, conversations and run records in `agora.sqlite`. A conversation is an ordered set of runs. A run stores the original prompt, configuration before and after actions, effective route, anonymous label mapping, instructions, selected sources, stage jobs, invocation counts and event history. Each job stores its request, input job IDs, provider, requested and observed model fields where available, role, CLI version, status, timestamps, response, usage, checks, prior attempts and recognized score records. Time values are Unix seconds. Missing metrics remain absent. A requested model is not independent proof of server-side routing.

`library.py` exports versioned JSON and human-readable Markdown. Exact requests contain sensitive context. Keep exports private. No vector database, background indexer, telemetry collector or third-party web asset request is required by Agora.

## Coding boundary

`coding.py` reads only selected regular source files. It validates relative names, rejects links and sensitive patterns, constrains size and renders validated file maps into unique directories. Reviewers cannot create these copies. Implementations and revisions start from the original selected snapshot. No Git hooks, worktree scripts, generated shell text or merge commands are run by the orchestrator.

The opt-in test runner starts a fixed Python unittest command through macOS sandbox-exec with a deny-by-default profile. It permits system dependencies, the Python runtime and the isolated copy. The process has CPU and wall-clock limits. There is no hard memory guarantee. Suitability for hostile code has not been independently audited. Review changes manually before using them.
