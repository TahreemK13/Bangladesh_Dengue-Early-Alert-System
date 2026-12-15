"""Checks that run before the dashboard is built and deployed.

    python .github/scripts/check_site.py            # README, Python, JSON, dashboard script
    python .github/scripts/check_site.py --built    # also the generated index.html and its files

Exits with status 1 and lists every problem found.
"""

from __future__ import annotations

import json
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_READMES = ("README.md",)
DASHBOARD = ROOT / "Source" / "dashboard_revised.html"
BUILT = ROOT / "index.html"
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "_site"}

problems: list[str] = []


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def tracked(pattern: str) -> list[Path]:
    return sorted(p for p in ROOT.rglob(pattern) if not SKIP_DIRS & set(p.relative_to(ROOT).parts))


def check_readmes() -> None:
    for name in REQUIRED_READMES:
        path = ROOT / name
        if not path.is_file():
            problems.append(f"{name} is missing.")
        elif not path.read_text(encoding="utf-8", errors="replace").strip():
            problems.append(f"{name} is empty.")


def check_python() -> None:
    for path in tracked("*.py"):
        try:
            py_compile.compile(str(path), doraise=True, cfile=str(Path(tempfile.gettempdir()) / "check_site.pyc"))
        except py_compile.PyCompileError as err:
            problems.append(f"Python syntax error in {rel(path)}: {err.msg.strip()}")


def check_json() -> None:
    for path in tracked("*.json"):
        if "notebooks" in path.parts:
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as err:
            problems.append(f"Invalid JSON in {rel(path)}: {err}")


def inline_scripts(html: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S | re.I)]


def check_scripts(page: Path) -> None:
    if not page.is_file():
        problems.append(f"{rel(page)} is missing.")
        return
    html = page.read_text(encoding="utf-8")
    for n, code in enumerate(inline_scripts(html), start=1):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
            tmp.write(code)
        try:
            result = subprocess.run(["node", "--check", tmp.name], capture_output=True, text=True)
        except FileNotFoundError:
            problems.append("Node.js is not installed, so the dashboard script could not be checked.")
            return
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        if result.returncode:
            lines = result.stderr.strip().splitlines()
            where = re.search(r":(\d+)$", lines[0]) if lines else None
            error = next((l.strip() for l in lines if "Error" in l), "unknown error")
            line = f", line {where.group(1)} of that script" if where else ""
            problems.append(f"JavaScript syntax error in script {n} of {rel(page)}{line}: {error}")


def check_linked_files(page: Path) -> None:
    if not page.is_file():
        return
    html = page.read_text(encoding="utf-8")
    for link in sorted(set(re.findall(r"""["']((?:data|vendor)/[^"'?#]+)["']""", html))):
        if not (ROOT / link).is_file():
            problems.append(f"{rel(page)} loads {link}, which is not in the repository.")


def main() -> int:
    built = "--built" in sys.argv[1:]
    check_readmes()
    check_python()
    check_json()
    check_scripts(DASHBOARD)
    if built:
        check_scripts(BUILT)
        check_linked_files(BUILT)
    if problems:
        print(f"{len(problems)} problem(s) found:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
