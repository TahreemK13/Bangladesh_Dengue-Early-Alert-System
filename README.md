# Bangladesh Dengue Early Alert System

[Live page](https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/)

Group 36, University of Michigan. The live page calculates the chance that a division's weekly dengue admissions are over its action line two, four, and six weeks ahead. It is a student prototype, not an official alert.

## What works today

| Part | Status |

| Admissions and forecasts | Up to 3 December 2026, from a published dataset. The last complete week is 23 November 2026. |
| Daily pull of new DGHS reports | Built and tested, **not switched on**. DGHS moved its reports after 3 September 2026, and the new address still has to be added. |
| Alert emails | Built and tested on a local mail server, **not switched on**. |
| Weather | Up to 12 December 2026, from NASA POWER. **Updates itself every day** once this is on `main`. |
| IV saline table | Two example weeks only. The hospital bed list behind it is not in this repository. |

The page states how old its data is, and warns readers once it is more than a week old.

## How it works

The action line is 1.5 times the median admissions for that calendar month in earlier years, and at least 20 admissions a week. Crossing it means admissions are high for the time of year. It does not mean hospitals are full. The line rises after a bad year, so a division can be under it with thousands of patients.

One logistic model is shared by all eight divisions. It uses recent admissions, their two-week change, the gap to the line, and the time of year. Weather is not an input, because it did not improve the forecasts. It is on the page for context only. A season is scored only by a model trained on earlier seasons.

| Reading | Onsets caught, 2023–2025 | Median lead | False-alarm seasons |
| --- | --- | --- | --- |
| Lower | 12 of 21 | 2 weeks | 3 |
| Normal | 15 of 21 | 4 weeks | 4 |
| Higher | 15 of 21 | 8 weeks | 4 |

On 2026, which was not used for any choice, Normal caught 7 of 7 with one false alarm. "Caught" means the chance was over the cutoff in any of the 12 weeks before the onset. In 4 of Normal's 15, the division was already over its line in those weeks.

The map, the charts and the forecast all read the same weekly counts and the same line from `data/processed/district_forecast.json`.

## Look at the page

From the repository root:

```powershell
python -m http.server 8765 --bind 127.0.0.1
```

Open http://127.0.0.1:8765/. Opening `index.html` as a file will not load the data.

The page source is `Source/dashboard_revised.html`. After editing it, run `python build_index.py` and commit `index.html` with it.

## Rebuild the forecast

```powershell
python -m pip install -r Source/requirements.txt
python Source/model/fit_district_alert.py
```

This takes under a minute. It reads the district file, adds any new days in `data/live/division_daily.csv`, and writes `data/processed/district_forecast.json`. The count model's figures can move by a few percent between library versions. The three readings do not. The 2026 scores will move slightly as December's reports are added.

`Source/model/extract_first_version.py` copies the first dashboard's supply sites and trigger scores out of git history into `data/processed/first_version.json`. The training code for that version is not in this repository.

## Switch on the live pull

`Source/live/fetch_dghs.py` reads the division totals from each daily DGHS report. The Bangla names come out of the PDFs garbled, so it checks the arithmetic instead: districts must add up to divisions, and divisions to the national line, in all seven columns. A report that does not add up is skipped and its day stays missing.

1. **Find where DGHS now posts its reports.** Add that address to `REPORT_URLS` or `INDEX_PAGES` at the top of `fetch_dghs.py`.
2. **Try one real PDF.** Save it with its date in the name, such as `20261204_dengue_all.pdf`, in a folder called `reports`. Then run:

   ```powershell
   python Source/live/fetch_dghs.py --folder reports
   ```

   This needs `pdftotext`, which comes with [Poppler](https://poppler.freedesktop.org/).
3. **Run it on GitHub.** Open Actions, choose **Pull DGHS reports**, and press **Run workflow**. DGHS has refused some cloud servers. If it refuses GitHub too, run step 2 on a computer and commit `data/live/`.
4. **Turn on the daily schedule.** Under Settings → Secrets and variables → Actions → Variables, add `LIVE_FEED` with the value `on`. It then runs every evening, Dhaka time, and reruns the forecast on Mondays.
5. **Turn on the emails.** Add the secrets `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_FROM`, `ALERT_TO` and `MAINTAINER_TO`, then the variable `SEND_ALERTS` with the value `on`.

Weeks read this way have division totals only, so the district table is empty for them.

### What the emails do

A division gets one email at a warning and one when it crosses its line, from March to December. It stands down after four weeks with neither. If no report arrives for three days, the maintainers are told and division alerts wait for current data.

Replayed on 2023 to 2025, a warning email would have come before 9 of 21 onsets. That is lower than the 15 above, because several divisions were already over their line when the season began. To see a past season:

```powershell
python Source/live/send_alerts.py --replay 2025
```

Before anyone acts on these emails, run them for a season alongside what actually happens, and agree with a partner on who responds and how.

## Weather on the page

The small rain button under the map is off until someone presses it. It then rains on each division in proportion to the selected week's rainfall, so twice the rain is twice as dense. A chart of rain, temperature and humidity opens below. None of it feeds the forecast.

`Source/live/fetch_weather.py` pulls the data from NASA POWER, which needs no key. `.github/workflows/weather.yml` runs it every day and republishes the page. This is separate from the DGHS pull, so one can stop without the other. To pause it, open Actions, choose **Pull weather**, and disable the workflow from its menu.

The figures are estimates for one point at each division's main city. They are not rain-gauge readings.

## Checks and the live site

`.github/workflows/deploy.yml` runs on pull requests into `main` and on pushes to `main`. It checks that the Python, the JSON and the dashboard script parse, that the report reader matches a real DGHS table, and that every file the page loads is in the repository. The site is published only from `main`, and only after those checks pass.

For that to apply, **Settings → Pages → Build and deployment → Source** has to be **GitHub Actions**. Until then, GitHub Pages serves `index.html` straight from `main`.

```powershell
python .github/scripts/check_site.py --built
python Source/live/tests/test_fetch_dghs.py
```

## Known limits

- Admissions are counted at the hospital of treatment, not the patient's home.
- A division holds millions of people. The forecast does not say which district will rise.
- The three hospitals for each division depend on population and travel time. They do not change with the forecast or with beds in use.
- High chances run too high. Weeks called near 98% were over the line about 83% of the time.

## Data

Sources and licences for every raw file are in [`data/raw/SOURCES.md`](data/raw/SOURCES.md). Check the ones marked "to confirm" before reusing them.

| Path | What it is |
| --- | --- |
| `data/raw/cases/dengue_district_daily_2022_2026.csv` | Daily admissions by district, compiled from DGHS reports by Saha and Sahajee Prachi. Used for the forecast and the page |
| `data/raw/cases/mendeley_division_monthly_2020_2025.xlsx` | Monthly admissions by division. The page uses 2020 and 2021 |
| `data/raw/cases/opendengue_SEARO_temporal_V1_3.csv` | National series, used for 2008 to 2024 |
| `data/raw/cases/kaggle_daily_division_2022_2025.csv` | Daily admissions by division. Used to cross-check the district file, and by the notebooks |
| `data/raw/cases/fazlyrabbi_national_monthly_2008_2019.csv` | National monthly series. No longer used |
| `data/raw/processes/weekly_dengue_cases.csv` | Weekly input for the case-forecasting notebooks |
| `data/raw/geo/` | Division boundaries, population, health facilities, and the road-friction surface |
| `data/raw/weather/division_daily.csv` | Daily rain, temperature and humidity for each division since October 2021 |
| `data/live/` | Days read from new DGHS reports, once the pull runs |
| `data/processed/district_forecast.json` | Weekly admissions, action lines, forecasts and scores |
| `data/processed/first_version.json` | Supply sites and scores copied from the first dashboard |

## Other work in this repository

`Cases Forecasting Experiments/` holds David's notebooks comparing a naive forecast, SARIMAX, and XGBoost for weekly patient counts. On the saved Dhaka holdout, none of them beat carrying the current week forward, so those forecasts are not used on the page. The weekly input file is in `data/raw/processes/`, but the helper modules that notebook 02 imports are not in the repository.
