# Agora

A private, single-user macOS workspace for comparing and combining answers from Codex, Claude Code and Google Antigravity. Agora runs on this Mac. The official CLIs send selected work to their providers using their existing sign-ins.

**Double-click setup.command once, then open Agora.app in this folder.** The app opens the local interface in your default browser. Keep the bundle beside the source files. Drag it to the Dock or make a Finder alias for convenient access.

Type a prompt and press **Enter**. The initial setting runs one independent advisor per provider. The composer shows the number of planned calls. Use **Shift–Enter** for a line break.

## Daily operation

- Change Parallel to Council, Debate or another workflow using the mode menu. Choose advisors below the prompt. The sliders open workflow settings.
- Use the paperclip to import material, then select its recipients. Previous turns are opt-in. The chair can synthesize only material it is allowed to see.
- Use the square to stop a workflow. **Settings → Quit Agora** stops all runs and shuts down the server. Closing a tab leaves the server running. Reopen Agora.app to return.
- The launcher uses a local handshake. A bare address in a new browser session may show a locked workspace. Open the app to authorize that browser.

## Installation and repair

Use a Mac with Python 3.14, Git, Apple's command line developer tools and the three official CLIs already installed and signed in. Double-click **setup.command**, then **Agora.app**. The setup script creates a project virtual environment, installs pinned packages, builds and locally signs the launcher, and runs connection checks. The first setup needs a network connection. Application launch needs no Node installation, Homebrew, Docker or local model.

The optional Terminal equivalents work from the repository root.

```sh
./setup.command
./start.command
./stop.command
.venv/bin/python -m agora.control doctor
.venv/bin/python -m agora.control status
```

The service binds to `127.0.0.1:8743`. The runtime starts no cloud server and uses no paid API integration. Do not send sensitive material to an advisor unless you have permission to share it with its provider. Existing provider limits, retention and account settings still apply.

## Guides

- [Daily use and workflow reference](docs/USER_GUIDE.md)
- [Architecture, provider boundaries and data flow](docs/ARCHITECTURE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Verification and limitations](docs/VERIFICATION.md)
- [Extension roadmap](docs/ROADMAP.md)
- [Project progress and resumption notes](PROGRESS.md)

## Local data

Agora stores its SQLite database, isolated implementation copies and its own private browser-access key in `.agora/`. This folder is excluded from Git. It contains no copy of provider sign-in credentials. Exports and historical requests can contain the text you supplied. The database is local plaintext protected by filesystem permissions. Use the project or conversation menus to export or delete data. Back up the entire private data directory only while the service is stopped. Keep it out of shared and synced folders.

## Development checks

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest -v
.venv/bin/python -m scripts.browser_test
.venv/bin/python -m scripts.check_sandbox
```

The first two test suites use synthetic providers and temporary databases. The GUI suite uses installed Chrome and saves screenshots under `.build/`. The sandbox check uses local synthetic Python source on macOS. No test above spends provider quota.

Browser dependencies and their licenses live in `web/vendor/`. `scripts/vendor.py` rebuilds them from integrity-pinned archives in `scripts/assets.lock.json`. It requires the development certificate bundle. Ordinary startup and setup use the bundled assets.
