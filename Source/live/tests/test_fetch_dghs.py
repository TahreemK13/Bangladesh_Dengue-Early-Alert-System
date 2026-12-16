"""Check the report reader on a real DGHS table, against the district file for the same day.

    python Source/live/tests/test_fetch_dghs.py
"""

import csv
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch_dghs import COLUMNS, DISTRICT, Unreadable, check_order, listed_reports, read_table, rows_of  # noqa: E402

TO_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

# Two rows as the DGHS list shows them, one row with a date that does not exist, and one with no PDF.
LIST_HTML = "<table><tr><th>Title</th></tr>" + "".join(
    f'<tr class="table-tr"> <td data-column="title"> ডেঙ্গু প্রেস রিলিজ ({day}) </td> <td data-column="files">{link}</td> </tr>'
    for day, link in (
        ("১২/১২/২০২৬", '<a href="https://example.org/2026/11/cecf.pdf" target="_blank"></a>'),
        ("৬/১২/২০২৬", '<a href="https://example.org/2026/11/cc7d.pdf" target="_blank"></a>'),
        ("৩১/১১/২০২৬", '<a href="https://example.org/2026/11/0000.pdf" target="_blank"></a>'),
        ("০৫/১২/২০২৬", ""),
    )
)


def report_text() -> str:
    lines = (HERE / "dghs_20251119_rows.txt").read_text(encoding="utf-8").splitlines()
    return "\n".join(line.translate(TO_BANGLA) for line in lines if not line.startswith("#"))


def from_district_file(day: str) -> dict[str, tuple[int, ...]]:
    out: dict[str, list[int]] = {}
    with DISTRICT.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["date"] == day:
                total = out.setdefault(row["division"], [0] * len(COLUMNS))
                for k, column in enumerate(COLUMNS):
                    total[k] += int(float(row[column]))
    return {name: tuple(values) for name, values in out.items()}


def refuses(call) -> bool:
    try:
        call()
    except Unreadable:
        return True
    return False


def main() -> int:
    rows = rows_of(report_text())
    table = read_table(rows)
    wrong_digit = [*rows[:30], (rows[30][0] + 1, *rows[30][1:]), *rows[31:]]
    checks = {
        "every division matches the district file in all seven columns": table == from_district_file("2025-11-19"),
        "a report with a missing line is refused": refuses(lambda: read_table(rows[:40] + rows[41:])),
        "a report with a wrong digit is refused": refuses(lambda: read_table(wrong_digit)),
        "a report with no table is refused": refuses(lambda: read_table(rows_of("Dengue 2026\n1 2 3"))),
        "a falling running total is refused": refuses(
            lambda: check_order(date(2025, 11, 20), table, {"Sylhet": (date(2025, 11, 19), 19799)})
        ),
        "the list gives each report's date and link": listed_reports(LIST_HTML) == {
            date(2026, 12, 12): "https://example.org/2026/11/cecf.pdf",
            date(2026, 12, 6): "https://example.org/2026/11/cc7d.pdf",
        },
        "an empty list gives nothing": listed_reports("<html></html>") == {},
    }
    for name, passed in checks.items():
        print(("ok    " if passed else "FAILED"), name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
