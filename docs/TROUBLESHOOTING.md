# Troubleshooting

| Symptom | What to check |
| --- | --- |
| The app is missing or fails to open | Keep the entire folder together. Run setup.command on macOS with Python 3.14 and Apple's command line developer tools installed. The generated app is locally signed. |
| Private workspace or unauthorized request | Open Agora.app again. The launcher grants this browser a local session. Do not share launch URLs, cookies or the private data directory. |
| Port in use | Run stop.command for this installation, then reopen. Check `lsof -nP -iTCP:8743 -sTCP:LISTEN` before stopping anything else. |
| CLI missing or disconnected | Run `.venv/bin/python -m agora.control doctor`. Check the official app's login and executable location. Supported locations include the user's .local/bin, /opt/homebrew/bin and /usr/local/bin. Refresh models in Settings. |
| Claude reports no models | This client has no catalog command. Use the subscription default or supply an identifier. Check `claude auth status` in your own Terminal. |
| Google models unavailable | Check connectivity and `agy models`. Select the exact current ID. A successful catalog alone cannot confirm every model entitlement. |
| Codex settings differ from Terminal | Agora reads simple top-level model and effort defaults. Advanced profiles and custom plugins do not load into the isolated run. Check `codex login status` and set explicit values in the advisor dialog. |
| A run pauses | Inspect the card error and exact request. Fix login, network, permissions or quota problems. Retry only the unsuccessful call, resume remaining work or skip failures. No fallback account is used. |
| A chair has no eligible answers | Check document recipients, topology and exclusions. Select an eligible chair, or start a new turn with the intended sharing. Existing snapshots are immutable. |
| A PDF cannot be read | Use an unlocked text-based PDF up to 200 pages, or attach extracted UTF-8 text. Scanned images require external OCR. |
| A code proposal was rejected | Inspect the raw output. File maps must be valid JSON and use simple relative text paths. Check the working folder, assigned writers and independent reviewer. |
| Tests cannot run | Enable isolated writes, syntax tools and tests in Coding. Verify the macOS sandbox with `.venv/bin/python -m scripts.check_sandbox`. Unsupported systems should leave tests off. |
| An installation moved | Stop Agora and rerun setup.command from the new folder. Keep the hidden .agora folder if you want to retain history. |

Use the official provider applications for sign-in and account changes. Never paste passwords or access tokens into a prompt, issue or log. A provider may maintain separate data, activity records and usage settings. Deletion in Agora affects only its local storage.
