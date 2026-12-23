# Agora implementation journal

## Phase 1 · Functional core

Built the three CLI adapters, sign-in and catalog checks, model and effort settings, parallel execution, local storage and protected browser interface. The initial core suite passed using simulated responses. The service uses FastAPI, SQLite and asyncio. Browser assets are local, with no Node runtime dependency.

## Phase 2 · Collaboration

Added Council, scoring, debate, synthesis, exclusions, additional rounds, explicit retry, resume and cancellation. The tests cover anonymous reviews, partial failures and timed-out process cleanup.

## Phase 3 · Specialist workflows

Implemented all ten plans. Classifier recommendations need a separate explicit submission. Delegation has one conditional exchange stage. Document recipients constrain derived outputs within a run. Coding uses separate selected-file snapshots and an optional macOS unittest runner. There is no automated merge or shell instruction channel.

## Phase 4 · Daily use

Added project libraries, presets, Markdown and math, comparison, exports, flow graph, themes, native launcher and lifecycle scripts. Verified a five-call live path and restart persistence. The local test data is excluded from distribution. Read [verification](docs/VERIFICATION.md) for precise coverage and outstanding gaps.

## Continuing development

Start with the three local test commands in the README. Inspect the installed CLI help and update adapters independently when provider flags change. Keep live execution opt-in. The next reliability work is long-document performance testing, more native launcher coverage and regression cases for changing CLI output formats. See the [roadmap](docs/ROADMAP.md).
