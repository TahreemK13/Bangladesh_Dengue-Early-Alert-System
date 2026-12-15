"""Save daily weather for each division from NASA POWER.

    python Source/live/fetch_weather.py

Writes data/raw/weather/division_daily.csv: one point per division, at its main city, from October 2021 (so
2022 has its lags) to the latest day NASA has published. The last 30 days are read again on every run, because
NASA revises them. No key is needed.
"""

from __future__ import annotations

import csv
import json
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "weather" / "division_daily.csv"
START = date(2021, 10, 1)
API = "https://power.larc.nasa.gov/api/temporal/daily/point"
CITIES = {  # latitude, longitude
    "Barishal": (22.70, 90.37), "Chattogram": (22.36, 91.78), "Dhaka": (23.81, 90.41), "Khulna": (22.82, 89.55),
    "Mymensingh": (24.75, 90.40), "Rajshahi": (24.37, 88.60), "Rangpur": (25.74, 89.25), "Sylhet": (24.89, 91.87),
}
# NASA's name, then ours
COLUMNS = {"PRECTOTCORR": "rain_mm", "T2M": "temp_c", "T2M_MAX": "temp_max_c", "T2M_MIN": "temp_min_c", "RH2M": "humidity_pct"}
MISSING = -999


def fetch(name: str, start: date, end: date) -> dict[str, dict[str, float]]:
    lat, lon = CITIES[name]
    url = f"{API}?parameters={','.join(COLUMNS)}&community=AG&latitude={lat}&longitude={lon}&start={start:%Y%m%d}&end={end:%Y%m%d}&format=JSON"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                found = json.load(response)["properties"]["parameter"]
            break
        except Exception as err:
            if attempt == 2:
                raise SystemExit(f"NASA POWER did not answer for {name}: {err}. The saved weather was left as it was.")
            time.sleep(5)
    days: dict[str, dict[str, float]] = {}
    for theirs, ours in COLUMNS.items():
        for stamp, value in found[theirs].items():
            days.setdefault(f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}", {})[ours] = value
    # A day still missing any value is left out and picked up on a later run.
    return {day: row for day, row in days.items() if all(v is not None and v > MISSING for v in row.values())}


def main() -> int:
    saved: dict[tuple[str, str], dict[str, str]] = {}
    if OUT.exists():
        with OUT.open(encoding="utf-8", newline="") as handle:
            saved = {(r["date"], r["division"]): r for r in csv.DictReader(handle)}
    last = max((day for day, _ in saved), default="")
    start = max(START, date.fromisoformat(last) - timedelta(days=30)) if last else START
    for name in CITIES:
        for day, row in fetch(name, start, date.today()).items():
            saved[(day, name)] = {"date": day, "division": name, **row}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, ["date", "division", *COLUMNS.values()], lineterminator="\n")
        writer.writeheader()
        writer.writerows(saved[key] for key in sorted(saved))
    print(f"{len(saved):,} division-days saved, up to {max(day for day, _ in saved)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
