"""Build the online demo into site/. Same page, same Python, no server."""

import hashlib
import json
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB, SITE = ROOT / "left_the_group" / "web", ROOT / "site"
URL = "https://yusuf-muibi.github.io/left-the-group/"
# Everything the demo needs. The real Telegram adapter and the web server stay out.
PYTHON = ["__init__", "api", "demo", "gateway", "habits", "models", "rules", "service", "store"]

# Python for the browser. Kept on our own site, so a visitor's browser talks to nobody else.
PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"
PYODIDE_FILES = {
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    "pyodide-lock.json": "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
}

HEAD = f"""<meta name="app" content="online">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; \
style-src 'self'; font-src 'self'; img-src 'self'; worker-src 'self'; base-uri 'none'; \
form-action 'none'">
<meta name="referrer" content="no-referrer">
<link rel="canonical" href="{URL}">
<meta property="og:title" content="Left the group">
<meta property="og:description" content="Leave the Telegram groups you forgot you joined, all in \
one go.">
<meta property="og:type" content="website">
<meta property="og:url" content="{URL}">
<meta property="og:image" content="{URL}share.jpg">
<meta name="twitter:card" content="summary_large_image">
"""


def pyodide_file(name: str, sha256: str) -> Path:
    """The file from the last build, or a fresh copy. Either way it must match the checksum."""
    path = ROOT / ".cache" / "pyodide" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(PYODIDE + name, headers={"User-Agent": "build-script"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            path.write_bytes(reply.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
        raise SystemExit(f"{path} is not the file it should be. Delete it and build again.")
    return path


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    shutil.copytree(WEB, SITE / "static", ignore=shutil.ignore_patterns("index.html"))
    (SITE / "static" / "pyodide").mkdir()
    for name, sha256 in PYODIDE_FILES.items():
        shutil.copy(pyodide_file(name, sha256), SITE / "static" / "pyodide" / name)
    sizes = {n: (ROOT / ".cache" / "pyodide" / n).stat().st_size for n in PYODIDE_FILES
             if not n.endswith(".mjs")}  # what the page counts its progress by
    (SITE / "static" / "pyodide" / "sizes.json").write_text(json.dumps(sizes))
    release = hashlib.sha256()
    for path in [*sorted(WEB.glob("*.*")), *(ROOT / "left_the_group" / f"{n}.py" for n in PYTHON)]:
        release.update(path.read_bytes())
    page = (WEB / "index.html").read_text(encoding="utf-8").replace('"/static/', '"static/')
    # A browser may keep old files for a while, so each release asks for its own
    page = re.sub(r'"(static/\w+\.(?:js|css))"', rf'"\1?v={release.hexdigest()[:10]}"', page)
    before, after = page.split("<title>", 1)
    (SITE / "index.html").write_text(f"{before}{HEAD}<title>{after}", encoding="utf-8")
    shutil.copy(ROOT / "docs" / "share.jpg", SITE / "share.jpg")
    with zipfile.ZipFile(SITE / "static" / "app.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for name in PYTHON:
            z.write(ROOT / "left_the_group" / f"{name}.py", f"left_the_group/{name}.py")
    print(f"Built {SITE}")


if __name__ == "__main__":
    main()
