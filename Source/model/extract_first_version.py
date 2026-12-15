"""Save the first dashboard's supply sites and trigger scores as JSON.

alloc holds the full site choice for two example weeks. sites holds each
division's three "most people" picks, which do not change from week to week.

The first version of the page (commit 2af90d1) carried its results inside
index.html. Its training code is not in this repository, so the numbers are
copied as published rather than recomputed.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "2af90d1"
OUT = ROOT / "data" / "processed" / "first_version.json"
KEEP = ("alloc", "sites", "perf", "lit", "cov")


def main() -> None:
    html = subprocess.run(
        ["git", "show", f"{COMMIT}:index.html"],
        cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout
    match = re.search(r"^const D = (\{.*\});\s*$", html, re.M)
    if match is None:
        raise SystemExit("The data block was not found in the first index.html.")
    data = json.loads(match.group(1))
    out = {"source_commit": COMMIT, **{k: data[k] for k in KEEP}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
