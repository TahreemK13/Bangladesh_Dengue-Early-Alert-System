"""Save the daily division totals from DGHS dengue press releases.

    python Source/live/fetch_dghs.py                     # find and download every missing day, then read it
    python Source/live/fetch_dghs.py --folder reports    # read PDFs you saved by hand (YYYYMMDD in the name)

New days go to data/live/division_daily.csv. fit_district_alert.py adds them after the district file ends.

How a report is read. The Bangla names come out of the PDF garbled, so no name is trusted. The table is read by
its arithmetic: districts add up to a division total, the eight totals come in a fixed order, and those totals
plus Dhaka City equal the national line, in all seven columns. A report that does not add up is skipped and
named. It is never guessed, and its day stays missing.

Needs pdftotext (Poppler): apt install poppler-utils, brew install poppler, or the Windows build.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "live" / "division_daily.csv"
DISTRICT = ROOT / "data" / "raw" / "cases" / "dengue_district_daily_2022_2026.csv"

# DGHS lists its dengue reports here, newest first, ten to a page. Since 4 September 2026 each PDF has a random
# address, so its link has to be read off this list. If the list moves again, change this line.
LIST_PAGE = (
    "https://dghs.gov.bd/pages/miscellaneous-infos"
    "?filters=%7B%22miscellaneous_info_type%22%3A%226a9cf0471fa8cd87d1f50227%22%7D"
)

# Divisions in the order DGHS prints them, with the number of districts in each.
DIVISIONS = (
    ("Dhaka", 13), ("Mymensingh", 4), ("Chattogram", 11), ("Khulna", 10),
    ("Rajshahi", 8), ("Rangpur", 8), ("Barishal", 6), ("Sylhet", 4),
)
COLUMNS = ("new_gov_24h", "new_pvt_24h", "new_total_24h", "cum_admitted", "cum_deaths", "cum_discharged", "currently_admitted")
FIELDS = ("date", "division", *COLUMNS, "source", "sha256")
BANGLA = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
CUMULATIVE = COLUMNS.index("cum_admitted")

Row = tuple[int, ...]


class Unreadable(Exception):
    """The report's table does not add up, so none of it is used."""


def add(a: Row, b: Row) -> Row:
    return tuple(x + y for x, y in zip(a, b))


def rows_of(text: str) -> list[Row]:
    """Every line that ends in seven whole numbers. Discharges can be printed below zero early in the year."""
    rows = []
    for line in text.translate(BANGLA).splitlines():
        tail = re.search(r"((?:(?<![\d.,/-])-?[\d,]+[\s|]+){6}-?[\d,]+)\s*$", line)
        if tail:
            values = [v.replace(",", "") for v in re.split(r"[\s|]+", tail.group(1).strip())]
            if all(re.fullmatch(r"-?\d+", v) for v in values):
                rows.append(tuple(int(v) for v in values))
    return rows


def read_table(rows: list[Row]) -> dict[str, Row]:
    """Division totals, Dhaka including Dhaka City, from the rows of one report."""
    zero: Row = (0,) * len(COLUMNS)
    n = len(rows)
    found: set[tuple[Row, ...]] = set()

    def block_ends(start: int, size: int) -> dict[int, Row]:
        """Where a division of `size` districts starting at `start` can end, and its total."""
        states = {(start, zero)}
        for _ in range(size):
            following = set()
            for i, total in states:
                if i < n:
                    following.add((i + 1, add(total, rows[i])))      # a district on one line
                part = rows[i] if i < n else zero
                for j in range(i + 1, min(i + 7, n)):                # hospital lines, then their subtotal
                    if j - i >= 2 and rows[j] == part:
                        following.add((j + 1, add(total, part)))
                    part = add(part, rows[j])
            states = following
        return {i + 1: total for i, total in states if i < n and rows[i] == total}

    def walk(start: int, k: int, totals: tuple[Row, ...]) -> None:
        if k == len(DIVISIONS):
            used = sum_rows(totals)
            others = rows[:first] + rows[start:]
            for city in others:
                whole = add(used, city)
                if whole != used and whole in others and whole[CUMULATIVE] == max(r[CUMULATIVE] for r in rows):
                    found.add((add(totals[0], city), *totals[1:]))
            return
        for end, total in block_ends(start, DIVISIONS[k][1]).items():
            walk(end, k + 1, (*totals, total))

    def sum_rows(items: tuple[Row, ...]) -> Row:
        out = zero
        for item in items:
            out = add(out, item)
        return out

    for first in range(0, min(6, n)):
        walk(first, 0, ())
    if not found:
        raise Unreadable(f"{n} number rows were found, but they do not add up to a national total")
    if len(found) > 1:
        raise Unreadable("the rows add up in more than one way")
    return {name: total for (name, _), total in zip(DIVISIONS, found.pop())}


def read_report(pdf: Path) -> dict[str, Row]:
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True)
    if out.returncode:
        raise Unreadable("pdftotext could not open it")
    return read_table(rows_of(out.stdout.decode("utf-8", errors="replace")))


def check_order(day: date, table: dict[str, Row], known: dict[str, tuple[date, int]]) -> None:
    """A running total that falls means the divisions changed order, or the report is for another day."""
    for name, row in table.items():
        before = known.get(name)
        if before and before[0].year == day.year and before[0] < day and row[CUMULATIVE] < before[1] * 0.98:
            raise Unreadable(f"{name} has {row[CUMULATIVE]:,} admissions this year, down from {before[1]:,} on {before[0]}")


def load_saved() -> list[dict[str, str]]:
    if not OUT.exists():
        return []
    with OUT.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def district_file_end() -> tuple[date, dict[str, tuple[date, int]]]:
    """Last day of the district file, and each division's running total on it."""
    last: dict[str, dict[str, tuple[str, int]]] = {}
    end = ""
    with DISTRICT.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            end = max(end, row["date"])
            if row["cum_admitted"]:
                last.setdefault(row["division"], {})[row["region"]] = (row["date"], int(float(row["cum_admitted"])))
    known = {}
    for name, regions in last.items():
        known[name] = (date.fromisoformat(max(d for d, _ in regions.values())), sum(v for _, v in regions.values()))
    return date.fromisoformat(end), known


def get(url: str) -> bytes | None:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Bangladesh-Dengue-Early-Alert (student project)"})
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except Exception as err:  # a missing day is normal, so report it and carry on
        print(f"  {url}: {err}")
        return None


def listed_reports(html: str) -> dict[date, str]:
    """The PDF link for each day on one page of the list. The date is in the title, in Bangla digits."""
    links: dict[date, str] = {}
    for row in html.split("<tr")[1:]:
        title = re.search(r'data-column="title">([^<]*)', row)
        pdf = re.search(r'href="(https://[^"]+\.pdf)"', row)
        day = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", title.group(1)) if title else None
        if pdf and day:
            try:
                links.setdefault(date(*(int(part) for part in reversed(day.groups()))), pdf.group(1))
            except ValueError:  # a mistyped date
                print(f"  {title.group(1).strip()}: the date does not exist, skipped")
    return links


def find_reports(oldest: date) -> dict[date, str]:
    """Read the list back to the oldest missing day."""
    links: dict[date, str] = {}
    for page in range(1, 40):
        found = listed_reports((get(f"{LIST_PAGE}&page={page}") or b"").decode("utf-8", "replace"))
        if not found:
            if page == 1:
                print("The DGHS list showed no reports. Its address or layout may have changed. See LIST_PAGE.")
            break
        links = {**found, **links}
        if min(found) <= oldest:
            break
        time.sleep(1)
    return links


def main() -> int:
    parser = argparse.ArgumentParser(description="Save the daily division totals from DGHS dengue press releases.")
    parser.add_argument("--folder", type=Path, help="read PDFs saved by hand instead of downloading")
    parser.add_argument("--keep", type=Path, help="also keep the downloaded PDFs in this folder")
    args = parser.parse_args()

    saved = load_saved()
    end, known = district_file_end()
    for row in saved:
        day = date.fromisoformat(row["date"])
        if row["division"] not in known or day > known[row["division"]][0]:
            known[row["division"]] = (day, int(row["cum_admitted"]))
    have = {row["date"] for row in saved}
    today = datetime.now(timezone(timedelta(hours=6))).date()  # Dhaka
    wanted = [end + timedelta(days=k) for k in range(1, (today - end).days + 1)]
    wanted = [day for day in wanted if day.isoformat() not in have]

    jobs: list[tuple[date, str, bytes]] = []
    if args.folder:
        for pdf in sorted(args.folder.glob("*.pdf")):
            stamp = re.search(r"(20\d{6})", pdf.name)
            if not stamp:
                print(f"  {pdf.name}: no date like 20261204 in the name, skipped")
                continue
            day = datetime.strptime(stamp.group(1), "%Y%m%d").date()
            if day in wanted:
                jobs.append((day, pdf.name, pdf.read_bytes()))
    else:
        links = find_reports(wanted[0]) if wanted else {}
        for day in wanted:
            if day not in links:
                continue
            data = get(links[day])
            time.sleep(1)  # be gentle with the DGHS server
            if data and data[:4] == b"%PDF":
                jobs.append((day, links[day], data))

    added = 0
    for day, source, data in sorted(jobs):
        digest = hashlib.sha256(data).hexdigest()
        if args.keep:
            args.keep.mkdir(parents=True, exist_ok=True)
            (args.keep / f"{day:%Y%m%d}_dengue_all.pdf").write_bytes(data)
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "report.pdf"
            pdf.write_bytes(data)
            try:
                table = read_report(pdf)
                check_order(day, table, known)
            except Unreadable as err:
                print(f"  {day}: NOT READ, {err} ({source})")
                continue
        for name, row in table.items():
            saved.append({"date": day.isoformat(), "division": name, **dict(zip(COLUMNS, map(str, row))), "source": source, "sha256": digest})
            known[name] = (day, row[CUMULATIVE])
        added += 1
        print(f"  {day}: {sum(r[2] for r in table.values()):,} new admissions")

    if added:
        saved.sort(key=lambda r: (r["date"], r["division"]))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(saved)
    print(f"{added} day(s) added, {len(wanted) - added} day(s) still missing since {end}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
