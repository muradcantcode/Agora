"""Disposable localhost app, simulated provider responses only. No account access."""

import asyncio
import json
import tempfile
import threading
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

from agora.providers.base import Reply
from agora.server import create_app

OUT = Path(".build")
OUT.mkdir(exist_ok=True)
HOST = "http://127.0.0.1:18743"


class Demo:
    def __init__(self, id, name):
        self.state = dict(
            id=id,
            name=name,
            version="fixture",
            auth="connected",
            installed=True,
            models=[{"id": "demo-v1", "name": "Demo"}],
            efforts=["low", "medium"],
            note="Simulated",
            stream="Test text",
            default="",
        )

    async def check(self):
        return self.state

    async def run(self, a, prompt, emit):
        emit(Reply(text="Simulated stream"))
        await asyncio.sleep(0.2)
        return Reply(
            model="demo-v1",
            text="""**Simulated response** for UI tests.

The quadratic term is $x^2 + 1$.

| Stage | Result |
| --- | --- |
| Review | Complete |

```python
print("example")
```
<img src=x onerror=alert(1)><script>alert(2)</script>

## Disagreements
None recorded in this fixture.""",
        )


def test(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 920}, color_scheme="light")
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console", lambda msg: print("console", msg.text[:140]) if msg.type == "error" else None
    )
    page.on("dialog", lambda dialog: dialog.accept())

    def click(act, id=None):
        target = f'[data-action="{act}"]'
        if id is not None:
            target += f'[data-id="{id}"]'
        page.locator(target).first.click()

    def photo(name):
        page.wait_for_timeout(240)
        page.screenshot(path=OUT / (name + ".png"))

    def done():
        page.locator(".runHead .completed").wait_for(timeout=9000)

    try:
        page.goto(HOST + "/#test-only")
        page.get_by_text("3 connected").wait_for()
        photo("light")
        click("theme")
        photo("dark")
        click("createProject")
        page.fill('[name="name"]', "Research")
        click("saveProject")
        page.locator(".breadcrumb", has_text="Research").wait_for()
        click("agent", "a1")
        page.select_option('[name="model"]', "demo-v1")
        page.fill('[name="role"]', "Methods")
        click("saveAgent")
        click("modes")
        photo("modes")
        click("setMode", "council")
        click("advanced")
        photo("advanced")
        click("applySettings")
        click("sources")
        sample = browser.new_page()
        sample.set_content("<p>Testable prediction from a PDF</p>")
        pdf = sample.pdf()
        sample.close()
        page.set_input_files(
            "#upload", {"name": "Sample.pdf", "mimeType": "application/pdf", "buffer": pdf}
        )
        page.locator(".source", has_text="Sample.pdf").wait_for()
        page.locator(".source [name=include]").uncheck()
        page.set_input_files(
            "#upload", {"name": "Source.md", "mimeType": "text/markdown", "buffer": b"Fixture text"}
        )
        page.locator("[name=share-a1]:visible").check()
        click("useSources")
        page.fill("#prompt", "What is a falsifiable prediction?")
        page.press("#prompt", "Enter")
        done()
        click("stage", "0")
        photo("dark-results")
        assert page.locator(".prose .katex").count() == 3
        assert page.locator(".prose script,.prose img").count() == 0
        assert page.locator(".prose .hljs").count() == 3
        click("views")
        click("special", "flow")
        photo("graph")
        assert page.locator(".node").count() == 10
        click("theme")
        click("stage", "3")
        photo("synthesis")
        click("synthesize")
        page.select_option('[name="chair"]', "a2")
        click("doAction")
        page.locator('button[data-action=stage][data-id="4"]').wait_for()
        done()
        click("follow")
        page.fill("#prompt", "Explain.")
        page.press("#prompt", "Enter")
        page.locator("details.previous").wait_for()
        done()
        click("export")
        with page.expect_download() as downloaded:
            page.locator("a[download]").first.click()
        assert json.loads(downloaded.value.path().read_text())["runs"][0]["calls"] == 1
        click("close")
        click("new")
        click("advanced")
        click("presets")
        page.fill('[name="preset"]', "Trial")
        click("savePreset")
        click("advanced")
        click("presets")
        click("usePreset", "Trial")
        click("sources")
        page.locator("summary", has_text="Paste a conversation").click()
        page.fill("[name=pasted]", "Pasted trial")
        click("pasteText")
        page.locator(".source", has_text="Imported conversation.md").wait_for()
        click("close")
        click("new")
        page.set_viewport_size({"width": 390, "height": 844})
        photo("mobile")
        assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
        assert not errors, errors
        print(
            "PASS: local UI, both themes, mobile, projects, controls, upload, math, code, sanitization, mock Council, graph, synthesis, follow-up, export"
        )
    except Exception:
        print("Errors", errors, "Toast", page.locator("#toast").text_content())
        photo("failure")
        raise


def main():
    providers = {
        id: Demo(id, name)
        for id, name in [("codex", "Codex"), ("claude", "Claude Code"), ("agy", "Antigravity")]
    }
    with tempfile.TemporaryDirectory() as root:
        srv = uvicorn.Server(
            uvicorn.Config(
                create_app(root, "test-only", 18743, providers),
                host="127.0.0.1",
                port=18743,
                log_level="warning",
            )
        )
        t = threading.Thread(target=srv.run, daemon=True)
        t.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                test(browser)
                browser.close()
        finally:
            srv.should_exit = True
            t.join(timeout=10)


if __name__ == "__main__":
    main()
