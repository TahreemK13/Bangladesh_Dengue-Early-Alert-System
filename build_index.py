"""Write the GitHub Pages homepage from the revised dashboard.

Pages serves index.html at the repository root. The revised page lives in
Source/ or code/ and uses ../ paths. This script copies it to the root and
points those paths at data/ and vendor/.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
CANDIDATES = (
    ROOT / "Source" / "dashboard_revised.html",
    ROOT / "code" / "dashboard_revised.html",
)
SITE = "https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/"


def main() -> None:
    src = next((path for path in CANDIDATES if path.exists()), None)
    if src is None:
        raise SystemExit("Could not find dashboard_revised.html in Source/ or code/.")
    text = src.read_text(encoding="utf-8")
    text = text.replace("../vendor/", "vendor/")
    text = text.replace("../data/", "data/")
    text = text.replace("http://127.0.0.1:8765/code/dashboard_revised.html", SITE)
    out = ROOT / "index.html"
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {out.name} from {src.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
