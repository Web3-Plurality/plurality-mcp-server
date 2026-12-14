"""Build the ChatGPT plugin ZIP from chatgpt-plugin/.

Zips the folder's *contents* so plugin.json and mcp.json sit at the ZIP root.
Output: dist/ai-context-flow-chatgpt-<version>.zip

Run: uv run python scripts/build_chatgpt_plugin.py
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "chatgpt-plugin"
DIST = ROOT / "dist"
# Repo-only helper files that must not ship in the package.
EXCLUDE = {"README.md", ".gitkeep", ".DS_Store"}


def main() -> int:
    manifest = json.loads((SRC / "plugin.json").read_text(encoding="utf-8"))
    json.loads((SRC / "mcp.json").read_text(encoding="utf-8"))  # fail fast on invalid JSON

    logo = manifest["extensions"]["com.openai"]["interface"].get("logo", "")
    if logo and not (SRC / logo).is_file():
        print(f"ERROR: logo {logo!r} not found in chatgpt-plugin/. Add it before building.")
        return 1

    DIST.mkdir(exist_ok=True)
    out = DIST / f"ai-context-flow-chatgpt-{manifest['version']}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SRC.rglob("*")):
            if path.is_file() and path.name not in EXCLUDE:
                zf.write(path, path.relative_to(SRC).as_posix())
    print(f"Built {out.relative_to(ROOT)}")
    with zipfile.ZipFile(out) as zf:
        for name in zf.namelist():
            print("  ", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
