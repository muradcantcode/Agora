"""Build local UI assets from npm package archives without installing Node or running package code."""

import base64
import hashlib
import io
import json
import ssl
import tarfile
import urllib.request
from pathlib import Path

import certifi

OUT = Path(__file__).resolve().parents[1] / "web/vendor"
OUT.mkdir(exist_ok=True)
LOCK = Path(__file__).with_name("assets.lock.json")
versions = json.loads(LOCK.read_text()) if LOCK.exists() else {}
packages = {
    "marked": {"lib/marked.umd.js": "marked.js"},
    "dompurify": {"dist/purify.min.js": "purify.js"},
    "katex": {
        "dist/katex.min.js": "katex.js",
        "dist/katex.min.css": "katex.css",
        "dist/contrib/auto-render.min.js": "math.js",
    },
    "@highlightjs/cdn-assets": {
        "highlight.min.js": "highlight.js",
        "styles/github.min.css": "light.css",
        "styles/github-dark.min.css": "dark.css",
    },
    "lucide-static": {},
}
icons = """hexagon panel-left panel-left-close search square-pen folder folder-plus plus settings-2 settings paperclip arrow-up arrow-up-right arrow-down chevron-down chevron-right chevron-left chevrons-up-down ellipsis x check check-check columns-2 messages-square circle-stop square sun moon monitor rotate-ccw refresh-cw trash-2 copy download file-text workflow network play pause timer history circle-check circle-alert circle-help book-open users message-circle scale lightbulb code-xml git-branch wand-sparkles sparkles microscope layers list-filter shield-check lock-keyhole notebook-pen library pencil split combine brain-circuit sliders-horizontal scroll-text log-in log-out power panel-right file-plus-2 arrows-up-from-line git-compare-arrows arrow-right menu send eye eye-off external-link list chart-no-axes-column trophy handshake activity clock loader-circle scan-text archive list-checks link-2 circle-dot flask-conical landmark star crown route zap circle-plus printer message-square-text pen-line book-copy file-down panel-top minimize-2 maximize-2 undo-2 check-circle-2""".split()


def read(url):
    with urllib.request.urlopen(
        url, timeout=45, context=ssl.create_default_context(cafile=certifi.where())
    ) as r:
        return r.read()


for package, files in packages.items():
    if package not in versions:
        info = json.loads(read("https://registry.npmjs.org/" + package + "/latest"))
        versions[package] = {k: info["dist"][k] for k in ("tarball", "integrity")} | {
            "version": info["version"]
        }
    dist = versions[package]
    print(package, dist["version"], flush=True)
    data = read(dist["tarball"])
    assert "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode() == dist["integrity"]
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        names = tf.getnames()
        for src, target in files.items():
            (OUT / target).write_bytes(tf.extractfile("package/" + src).read())
        for n in names:
            if n.lower().startswith("package/license") and tf.getmember(n).isfile():
                (OUT / (package.split("/")[-1] + "-" + Path(n).name)).write_bytes(
                    tf.extractfile(n).read()
                )
            if package == "katex" and n.startswith("package/dist/fonts/") and n.endswith(".woff2"):
                (OUT / "fonts").mkdir(exist_ok=True)
                (OUT / "fonts" / Path(n).name).write_bytes(tf.extractfile(n).read())
        if package == "lucide-static":
            glyphs = {}
            for name in icons:
                path = "package/icons/" + name + ".svg"
                if path in names:
                    svg = tf.extractfile(path).read().decode()
                    glyphs[name] = svg[
                        svg.index(">", svg.index("<svg")) + 1 : svg.index("</svg>")
                    ].strip()
                else:
                    print("Missing", name)
            (OUT / "icons.js").write_text("export default " + json.dumps(glyphs))
LOCK.write_text(json.dumps(versions, indent=2) + "\n")
