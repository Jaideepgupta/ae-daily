"""Build dist/: questions/*.yaml + data/seed.sql + engine + web/ → one page plus bundled engine files.

    python scripts/make_seed.py   # only if you change the practice data
    npm ci                        # engine files (pyodide, sql.js) into node_modules
    python scripts/build.py       # → dist/index.html, dist/vendor/...
"""
import hashlib
import json
import os
import pathlib
import shutil
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "engine"))
import tab_grader  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
GRADER = {"sql": "sql", "python": "python", "tableau": "tableau"}  # other tracks are graded by Claude
VENDOR = {
    "pyodide": ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"],
    "sqljs": ["sql-wasm.js", "sql-wasm.wasm"],
}
SOURCES = {"pyodide": ROOT / "node_modules/pyodide", "sqljs": ROOT / "node_modules/sql.js/dist"}


def load_bank():
    bank = []
    for path in sorted((ROOT / "questions").glob("*.yaml")):
        doc = yaml.safe_load(path.read_text())
        track = doc["track"]
        for c in doc["concepts"]:
            if track == "tableau":  # pre-normalise so the app compares strings only
                for v in c["variants"]:
                    v["match"] = sorted(tab_grader.accepted(v))
                    v["checks"] = [{"has": tab_grader.norm(k["has"]), "msg": k["msg"]} for k in v.get("checks", [])]
                    v.pop("accept", None)
            bank.append({"id": c["id"], "track": track, "title": c["title"],
                         "grader": GRADER.get(track, "claude"), "variants": c["variants"]})
    order = ["sql", "python", "modeling", "dbt", "warehouse", "tableau"]
    return sorted(bank, key=lambda c: order.index(c["track"]))


def js(obj):
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")


def main():
    bank = load_bank()
    app = (ROOT / "web/app.js").read_text()
    app = (app.replace("/*__BANK__*/", js(bank))
              .replace("/*__SEED__*/", js((ROOT / "data/seed.sql").read_text()))
              .replace("/*__PYGRADER__*/", js((ROOT / "engine/py_grader.py").read_text()))
              # Hosts that refuse .zip files (the Claude artifact host) set STDLIB_URL to an uploaded asset.
              .replace("/*__STDLIB__*/", js(os.environ.get("STDLIB_URL", "vendor/pyodide/python_stdlib.zip"))))
    html = (ROOT / "web/index.template.html").read_text().replace("/*__APP__*/", app)
    if DIST.exists():
        shutil.rmtree(DIST)
    for folder, files in VENDOR.items():
        (DIST / "vendor" / folder).mkdir(parents=True)
        for f in files:
            src = SOURCES[folder] / f
            if not src.exists():
                sys.exit(f"missing {src} — run `npm ci` first")
            shutil.copy(src, DIST / "vendor" / folder / f)
    (DIST / "index.html").write_text(html)
    shutil.copytree(ROOT / "web/icons", DIST / "icons")
    manifest = {
        "name": "AE Daily — Analytics Engineering practice", "short_name": "AE Daily",
        "description": "Daily Analytics Engineering interview practice with real grading and spaced repetition.",
        "start_url": "./index.html", "scope": "./", "display": "standalone",
        "background_color": "#141517", "theme_color": "#141517",
        "icons": [{"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    }
    (DIST / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    files = sorted(str(p.relative_to(DIST)) for p in DIST.rglob("*") if p.is_file())
    digest = hashlib.sha256(b"".join((DIST / f).read_bytes() for f in files)).hexdigest()[:12]
    sw = (ROOT / "web/sw.js").read_text().replace("__VERSION__", digest).replace("__FILES__", json.dumps(["./" + f for f in files]))
    (DIST / "sw.js").write_text(sw)
    n_q = sum(len(c["variants"]) for c in bank)
    print(f"dist/index.html: {len(bank)} concepts, {n_q} questions, {len(html) // 1024} KB")


if __name__ == "__main__":
    main()
