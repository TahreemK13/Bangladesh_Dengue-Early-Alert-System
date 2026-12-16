"""Email an alert when a division reaches a warning or crosses its action line.

    python Source/live/send_alerts.py                  # write the emails to data/live/outbox, send nothing
    python Source/live/send_alerts.py --send           # send them
    python Source/live/send_alerts.py --replay 2025    # list what a past season would have sent

Rules: one alert at a warning (Normal, 50%) and one at a crossing, March to December. March, because divisions
have crossed in the first week of April, before an April warning could go out. A division stands down
after 4 weeks in a row with neither. Divisions are alerted only from a current week. If no new report has
arrived for 7 days, the maintainers are told once.

Sending reads SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, ALERT_FROM, ALERT_TO and MAINTAINER_TO from the
environment. ALERT_TO and MAINTAINER_TO take several addresses separated by commas. Recipients are blind copied.
"""

from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORECAST = ROOT / "data" / "processed" / "district_forecast.json"
SITES = ROOT / "data" / "processed" / "first_version.json"
STATE = ROOT / "data" / "live" / "alert_state.json"
OUTBOX = ROOT / "data" / "live" / "outbox"
PAGE = "https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/"
CALM_WEEKS = 4
STALE_DAYS = 7  # DGHS often posts two to four days late
FIRST_MONTH = 3


def step(stages: dict, model: dict, week: str) -> list[tuple[str, str]]:
    """Move every division on by one week and return the new alerts."""
    i = model["weeks"].index(week)
    in_season = int(week[5:7]) >= FIRST_MONTH
    alerts = []
    for name, series in model["series"].items():
        now = stages.setdefault(name, {"stage": "quiet", "calm": 0})
        if not in_season:
            now.update(stage="quiet", calm=0)
            continue
        cases, line, chance, cut = (series[key][i] for key in ("cases", "thr", "p4", "cut"))
        if cases is None:
            continue  # no complete week, so nothing is known and nothing changes
        if cases >= line:
            if now["stage"] != "crossed":
                alerts.append((name, "crossed"))
            now.update(stage="crossed", calm=0)
        elif chance is not None and cut is not None and chance >= cut:
            if now["stage"] == "quiet":
                alerts.append((name, "warning"))
                now["stage"] = "warning"
            now["calm"] = 0
        else:
            now["calm"] += 1
            if now["calm"] >= CALM_WEEKS:
                now.update(stage="quiet", calm=0)
    return alerts


def latest_week(model: dict) -> str:
    known = [w for i, w in enumerate(model["weeks"]) if any(s["cases"][i] is not None for s in model["series"].values())]
    return known[-1]


def track_record(model: dict, years: range = range(2023, 2026)) -> tuple[int, int]:
    """Onsets with a warning email in the 12 weeks before, if these rules had run in past seasons."""
    weeks = model["weeks"]
    first = total = 0
    for year in years:
        stages: dict = {}
        sent = [(name, kind, i) for i, w in enumerate(weeks) if w.startswith(str(year)) for name, kind in step(stages, model, w)]
        for name, series in model["series"].items():
            for onset in (weeks.index(w) for w in series["onsets"] if w.startswith(str(year))):
                total += 1
                first += any(n == name and kind == "warning" and onset - 12 <= i < onset for n, kind, i in sent)
    return first, total


def day_name(value: str | date) -> str:
    day = date.fromisoformat(value) if isinstance(value, str) else value
    return f"{day.day} {day:%B %Y}"


def alert_email(model: dict, week: str, alerts: list[tuple[str, str]]) -> EmailMessage:
    i = model["weeks"].index(week)
    sites = json.loads(SITES.read_text(encoding="utf-8"))["sites"]
    first, total = track_record(model)
    warned = [name for name, kind in alerts if kind == "warning"]
    crossed = [name for name, kind in alerts if kind == "crossed"]
    parts = [*(["warning for " + ", ".join(warned)] if warned else []), *(["line crossed in " + ", ".join(crossed)] if crossed else [])]
    lines = ["STUDENT PROTOTYPE. This is not an official alert from DGHS, IEDCR or WHO.", "", f"Week of {day_name(week)}", ""]
    for name, kind in alerts:
        series = model["series"][name]
        chance = series["p4"][i]
        called = "no forecast this week" if chance is None else f"{chance:.0%} chance of being over the line in 4 weeks"
        lines += [
            f"{name}: {'WARNING' if kind == 'warning' else 'ACTION LINE CROSSED'}",
            f"  {series['cases'][i]:,.0f} admissions this week. Action line {series['thr'][i]:,.0f}. {called.capitalize()}.",
            "  Public hospitals that reach the most people within an hour by road:",
            *(f"    - {pick['facility']}" for pick in sites[name]["picks"]),
            "",
        ]
    lines += [
        "Steps to consider: check IV saline stocks at these hospitals, step up clearing of breeding sites, and get the word out.",
        "",
        "All divisions this week (admissions / action line / chance of being over the line in 4 weeks)",
    ]
    for name, series in model["series"].items():
        cases, chance = series["cases"][i], series["p4"][i]
        shown = "no complete data" if cases is None else f"{cases:,.0f} / {series['thr'][i]:,.0f} / {'no forecast' if chance is None else f'{chance:.0%}'}"
        lines.append(f"  {name}: {shown}")
    lines += [
        "",
        "How far to trust this: crossing the line means admissions are high for the time of year, not that hospitals are full.",
        f"Replayed on 2023 to 2025, a warning email would have come before {first} of {total} outbreaks. No email does not mean no risk.",
        "Admissions are counted where people were treated, not where they live.",
        "",
        f"Look at the evidence: {PAGE}",
    ]
    message = EmailMessage()
    message["Subject"] = f"[Prototype] Dengue {'; '.join(parts)}"
    message.set_content("\n".join(lines))
    return message


def stale_email(through: str, days: int) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"[Prototype] Dengue feed: no new DGHS report for {days} days"
    message.set_content(
        f"The last day loaded is {day_name(through)}. Division alerts stop until reports arrive, and the page says its data is old.\n\n"
        "Check the latest \"Pull DGHS reports\" run on GitHub. If DGHS moved its list of reports, update LIST_PAGE in\n"
        "Source/live/fetch_dghs.py, or save the PDFs by hand and run it with --folder."
    )
    return message


def deliver(message: EmailMessage, to: str, send: bool, name: str) -> None:
    if not send:
        OUTBOX.mkdir(parents=True, exist_ok=True)
        path = OUTBOX / f"{name}.eml"
        path.write_bytes(bytes(message))
        print(f"Wrote {path.relative_to(ROOT)}: {message['Subject']}")
        return
    recipients = [a.strip() for a in os.environ.get(to, "").split(",") if a.strip()]
    if not recipients:
        raise SystemExit(f"{to} is not set, so nothing was sent.")
    message["From"] = message["To"] = os.environ["ALERT_FROM"]
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT") or 587), timeout=60) as server:
        server.ehlo()
        if server.has_extn("starttls"):
            server.starttls()
        if os.environ.get("SMTP_USER"):
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(message, to_addrs=recipients)
    print(f"Sent to {len(recipients)} recipient(s): {message['Subject']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Email new dengue alerts.")
    parser.add_argument("--send", action="store_true", help="send the emails instead of writing them to the outbox")
    parser.add_argument("--replay", type=int, metavar="YEAR", help="list the alerts a past season would have sent")
    parser.add_argument("--today", type=date.fromisoformat, help="pretend it is this day (for tests)")
    args = parser.parse_args()
    model = json.loads(FORECAST.read_text(encoding="utf-8"))

    if args.replay:
        stages: dict = {}
        emails = 0
        for week in (w for w in model["weeks"] if w.startswith(str(args.replay))):
            alerts = step(stages, model, week)
            emails += bool(alerts)
            for name, kind in alerts:
                print(f"{week}  {name}: {kind}")
        first, total = track_record(model, range(args.replay, args.replay + 1))
        print(f"{emails} email(s) in {args.replay}. A warning came before {first} of {total} onsets.")
        return 0

    today = args.today or datetime.now(timezone(timedelta(hours=6))).date()
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"week": "", "stages": {}, "stale_told": ""}
    through = model["history"]["data_through"]
    age = (today - date.fromisoformat(through)).days
    if age > STALE_DAYS and state["stale_told"] != through:
        deliver(stale_email(through, age), "MAINTAINER_TO", args.send, f"{today}_feed")
        state["stale_told"] = through

    week = latest_week(model)
    current = (today - date.fromisoformat(week)).days <= 13  # the week that ended within the last 7 days
    if week <= state["week"]:
        print(f"The week of {week} was already handled.")
    elif not current:
        print(f"The latest complete week is {week}, which is too old to alert on.")
    else:
        # Weeks that passed without a run set the stage quietly. Only the latest week is announced.
        for earlier in (w for w in model["weeks"] if max(state["week"], f"{week[:4]}-01-01") < w < week):
            step(state["stages"], model, earlier)
        alerts = step(state["stages"], model, week)
        if alerts:
            deliver(alert_email(model, week, alerts), "ALERT_TO", args.send, f"{today}_alert")
        else:
            print(f"Week of {week}: nothing new.")
        state["week"] = week
    if args.send:  # a dry run never marks anything as sent
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
