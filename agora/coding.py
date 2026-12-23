"""Text-only working copies. A model never sees an OS file handle or a shell."""

import ast
import asyncio
import difflib
import json
import re
import sys
import tempfile
from pathlib import Path

from .providers.base import ProviderError, terminate

EXTENSIONS = set(
    "py js mjs ts tsx jsx css html md txt json toml yaml yml csv rs go r jl c cpp h java swift sql sh rb kt tex".split()
)


def workspace(text):
    if not text:
        raise ValueError("Set the project working directory first.")
    root = Path(text).expanduser()
    if not root.is_absolute() or not root.is_dir() or root.is_symlink():
        raise ValueError("Select an absolute, existing project directory.")
    path = root.resolve()
    if (
        len(path.parts) < 3
        or path in (Path.home(), Path.home() / "Library")
        or any(p.startswith(".") for p in path.parts)
    ):
        raise ValueError("Choose a dedicated project folder.")
    return path


def safe_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_+./ -]{0,160}", name):
        raise ValueError("Use simple relative source paths.")
    if any(p.startswith(".") or not p or p.strip() != p for p in name.split("/")):
        raise ValueError("Hidden or relative path components are not allowed.")
    if Path(name).suffix[1:].lower() not in EXTENSIONS or re.search(
        r"(credential|secret|password|token|keychain|id_rsa|auth\.json)", name, re.I
    ):
        raise ValueError("Unsupported or sensitive file name.")
    return name


def snapshot(text, files):
    root = workspace(text)
    result = {}
    size = 0
    for name in files:
        p = root / safe_name(name)
        if p.resolve() != p or not p.is_file() or p.stat().st_nlink != 1:
            raise ValueError("Choose regular source files without links.")
        size += p.stat().st_size
        if size > 240000:
            raise ValueError("Select at most 240 KB of source files.")
        with p.open("rb") as f:
            data = f.read(240001)
        if len(data) > 240000 or b"\0" in data:
            raise ValueError("Select small text files.")
        result[name] = data.decode("utf8")
    return result


def materialize(root, run, j, data, checks):
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict) or not data["files"]:
        raise ProviderError("Expected a JSON files object. Inspect the proposal before retrying.")
    files = data["files"]
    try:
        if len(files) > 30 or any(
            not isinstance(value, str) or "\0" in value or not safe_name(k)
            for k, value in files.items()
        ):
            raise ValueError
        if sum(len(v.encode()) for v in files.values()) > 400000:
            raise ValueError
    except ValueError:
        raise ProviderError("Rejected an unsafe, non-text or oversized proposed change.")
    original = run.get("snapshot", {})
    working = original | files
    if len({k.casefold() for k in working}) != len(working):
        raise ProviderError("Conflicting file names on macOS.")
    folder = root / "artifacts" / run["id"]
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix=j["id"] + "-", dir=folder))
    results = []
    for name, value in working.items():
        p = dest / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("x", encoding="utf8") as f:
            f.write(value)
        if checks and p.suffix in (".py", ".json"):
            try:
                if p.suffix == ".py":
                    ast.parse(value)
                else:
                    json.loads(value)
                results.append(f"{name} passed syntax validation")
            except (SyntaxError, ValueError, RecursionError) as e:
                results.append(
                    f"{name} failed syntax validation on line {getattr(e, 'lineno', '?')}"
                )
    j["artifact"] = str(dest)
    j["checks"] = results
    j["diff"] = "".join(
        "".join(
            difflib.unified_diff(
                original.get(k, "").splitlines(True),
                v.splitlines(True),
                fromfile="a/" + k if k in original else "/dev/null",
                tofile="b/" + k,
            )
        )
        for k, v in files.items()
    )
    return dest


async def run_tests(dest):
    """Fixed command only. Seatbelt denies network, writes, shells and other home files."""
    exe = Path(sys.base_prefix) / "bin" / f"python{sys.version_info.major}.{sys.version_info.minor}"
    framework = Path(sys.base_prefix) / "Resources/Python.app/Contents/MacOS/Python"
    if framework.exists():
        exe = framework
    sandbox = Path("/usr/bin/sandbox-exec")
    if sys.platform != "darwin" or not sandbox.exists() or not exe.is_file():
        return "Tests unavailable. macOS sandbox or base Python missing."
    policy = """(version 1)
    (deny default)
    (import "dyld-support.sb")
    (allow file-read-metadata file-test-existence (path-ancestors (param "PY")) (path-ancestors (param "COPY"))
      (subpath (param "PY")) (subpath (param "COPY")) (subpath "/usr/lib") (subpath "/System/Library"))
    (allow file-read* file-map-executable (subpath "/usr/lib") (subpath "/System/Library")
      (subpath (param "PY")) (subpath (param "COPY")) (literal "/dev/urandom") (literal "/dev/null"))
    (allow sysctl-read)
    (allow process-exec (literal (param "EXE")))
    """
    args = [
        str(sandbox),
        "-D",
        "PY=" + str(Path(sys.base_prefix).resolve()),
        "-D",
        "COPY=" + str(dest.resolve()),
        "-D",
        "EXE=" + str(exe.resolve()),
        "-p",
        policy,
        str(exe),
        "-I",
        "-S",
        "-B",
        "-c",
        "import resource,sys,unittest;"
        "resource.setrlimit(resource.RLIMIT_CPU,(5,5));sys.path.insert(0,'.');"
        "s=unittest.defaultTestLoader.discover('.',pattern='test_*.py');"
        "sys.exit(3 if not s.countTestCases() else int(not unittest.TextTestRunner().run(s).wasSuccessful()))",
    ]
    p = await asyncio.create_subprocess_exec(
        *args,
        cwd=dest,
        env={"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"},
        stdin=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.STDOUT,
        stdout=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    try:
        async with asyncio.timeout(10):
            data = b""
            while chunk := await p.stdout.read(65536):
                data = (data + chunk)[:16000]
            await p.wait()
            status = {0: "Test runner exited successfully", 3: "No Python tests discovered"}.get(
                p.returncode, "Tests or sandbox failed"
            )
            return (
                status + f" (exit {p.returncode})\n" + data.decode("utf8", errors="replace")[:4000]
            )
    except TimeoutError:
        return "Sandboxed test timeout."
    finally:
        if p.returncode is None:
            await terminate(p)
