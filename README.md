# Bangladesh Dengue Early Alert System

[Live page](https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/)

Group 36, University of Michigan. The page gives the chance that a division’s weekly dengue admissions cross its action line two, four, and six weeks ahead.

The action line is 1.5 times the median admissions for that calendar month in earlier years, and at least 20 admissions a week. A season is scored only by a model trained on earlier seasons. Weather is not an input. One shared logistic model is used for all eight divisions. A separate model per division was tried and set aside, because each division has only a handful of seasons.

## Look at the page

From the repository root:

```powershell
python -m http.server 8765 --bind 127.0.0.1
```

Open http://127.0.0.1:8765/. Opening `index.html` as a file will not load the data.

The page source is `Source/dashboard_revised.html`. `build_index.py` copies it to `index.html` and rewrites the paths so GitHub Pages, which serves the repository root, can find `data/` and `vendor/`.

```powershell
python build_index.py
```

Run that after editing the dashboard, then commit `index.html` with the source.

## Rebuild the forecast

```powershell
python -m pip install -r Source/requirements.txt
python Source/model/fit_district_alert.py
```

That writes `data/processed/district_forecast.json` from the district hospital file. The raw files are not modified. The same folder has `build_report.py` and `build_poster.py`, which read that JSON.

`Source/model/extract_first_version.py` copies the first dashboard’s supply sites and trigger scores out of git history into `data/processed/first_version.json`. The training code for that first version is not in this repository, so those numbers are not recomputed.

## Checks and the live site

`.github/workflows/deploy.yml` runs on pull requests into `main` and on pushes to `main`. Before anything is published it checks that `README.md` is present, that the Python and the data JSON parse, and that the dashboard script has no syntax errors. It then builds `index.html` and checks that every `data/` and `vendor/` file the page loads is in the repository. The deploy step runs only on `main`, and only after those checks pass.

For that workflow to publish the site, the repository setting **Settings → Pages → Build and deployment → Source** has to be **GitHub Actions**. Until that is changed, GitHub Pages serves `index.html` straight from `main` and the checks do not gate the deploy.

You can run the same checks locally:

```powershell
python .github/scripts/check_site.py --built
```

## What is on the page

- A week slider and the eight divisions. The map colours a division red when this week’s admissions are at or above its median action line.
- The chance of crossing two, four, and six weeks ahead, with Lower, Normal, and Higher warning lines. Normal is the admissions model at 50%. Higher is the same model with one shift per division and a lower cutoff. Lower uses the admissions probabilities with the warning line raised.
- Districts driving the selected division, a monthly burden heatmap, and the national series from 2008 to 2025.
- Where to pre-position supplies. Every week shows the three public hospitals that reach the most people in the selected division within 60 minutes. The other two priorities and the IV saline table are saved for two example weeks only, 12 June 2023 and 2 June 2025, because the hospital bed list used to compute them is not in this repository.
- How the current forecast was checked, and the scores from the first version of the page. Those two sets of scores count onsets differently, and the page says so.

## Other work in this repository

`Cases Forecasting Experiments/` holds David’s notebooks comparing a naive forecast, SARIMAX, and XGBoost for weekly patient counts. On the saved Dhaka holdout, none of them beat carrying the current week forward, so those forecasts are not used on the page. One XGBoost trained on all eight divisions did better on Dhaka than the Dhaka-only XGBoost. See that folder’s README before trying to rerun the notebooks: the helper modules and the weekly input file are not in the repository.

## Data

| Path | What it is |
| --- | --- |
| `data/raw/cases/kaggle_daily_division_2022_2025.csv` | DGHS daily admissions by division, via Kaggle |
| `data/raw/cases/mendeley_division_monthly_2020_2025.xlsx` | Monthly admissions by division (CC BY 4.0) |
| `data/raw/cases/dengue_district_daily_2022_2026.csv` | District hospital file used to fit the forecast (CC BY 4.0) |
| `data/raw/cases/opendengue_SEARO_temporal_V1_3.csv` | OpenDengue national series (CC BY 4.0) |
| `data/raw/cases/fazlyrabbi_national_monthly_2008_2019.csv` | National monthly series, 2008–2019 |
| `data/raw/geo/` | Division boundaries, WorldPop 2020 population, OpenStreetMap health facilities, and the 2020 road-friction surface |
| `data/processed/district_forecast.json` | Current forecast, written by `fit_district_alert.py` |
| `data/processed/first_version.json` | Supply sites and scores copied from the first dashboard |

Counts are admissions at the hospital of treatment, not the patient’s home division.
