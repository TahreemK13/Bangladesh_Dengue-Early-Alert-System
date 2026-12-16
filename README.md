<h1 align="center">Bangladesh Dengue Early Alert System</h1>

<p align="center">The chance that a division's dengue admissions are over its action line, two to six weeks ahead.</p>

<p align="center">
  <a href="https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/"><b>Live page</b></a> &nbsp;·&nbsp;
  <a href="docs/poster.pdf"><b>Poster</b></a> &nbsp;·&nbsp;
  <a href="docs/paper.pdf"><b>Paper</b></a>
</p>

<p align="center"><sub>David Hernandez, Affan Atif and Tahreem Karim. Group 36, University of Michigan.</sub></p>

<a href="https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/TahreemK13/Bangladesh_Dengue-Early-Alert-System/main/docs/live-page-dark.png">
    <img src="docs/live-page-light.png" width="100%" alt="The live page for Khulna in the week of 30 November 2026: a map of the eight divisions, this week's admissions against the action line, and weekly admissions since 2022.">
  </picture>
</a>

<p align="center"><sub>The live page, week of 30 November 2026. Red divisions are at or over their <a href="#how-it-works">action line</a>.</sub></p>

Tested on 2023 to 2025, the forecast caught 15 of 21 onsets, typically four weeks ahead, with four false-alarm seasons. An onset is two weeks in a row over the line, after two quiet weeks.

> [!IMPORTANT]
> This is a student prototype, not an official alert.

<table>
  <tr>
    <th width="33%">Forecast</th>
    <th width="33%">Poster</th>
    <th width="33%">Paper</th>
  </tr>
  <tr>
    <td>
      <a href="https://tahreemk13.github.io/Bangladesh_Dengue-Early-Alert-System/">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/TahreemK13/Bangladesh_Dengue-Early-Alert-System/main/docs/forecast-dark.png">
          <img src="docs/forecast-light.png" alt="The forecast on a phone: the four-week chance of crossing for Khulna, with the 50% warning line.">
        </picture>
      </a>
    </td>
    <td><a href="docs/poster.pdf"><img src="docs/poster.png" alt="The project poster, titled Four Weeks' Notice."></a></td>
    <td><a href="docs/paper.pdf"><img src="docs/paper.png" alt="First page of the paper, Forecasting Bangladesh's Dengue Outbreaks for Early Action."></a></td>
  </tr>
</table>

## What works today

| Part | Status | Details |
| :--- | :--- | :--- |
| Admissions and forecasts | Working | A published dataset up to 3 December 2026, then daily DGHS reports |
| Daily pull of new DGHS reports | Working | Runs every evening once `LIVE_FEED` is `on` ([setup](#switch-on-the-live-pull)) |
| Weather | Working | From NASA POWER, updated every day |
| Alert emails | **Off** | Built and tested on a local mail server ([setup](#emails)) |
| IV saline table | Two example weeks | The hospital bed list behind it [is not shared](#data-access-statement) |

The page shows the date of its latest report, and warns readers once that is more than a week old.

## How it works

*The action line is 1.5 times the median admissions for that calendar month in earlier years, and at least 20 admissions a week.* Crossing it means admissions are high for the time of year. It does not mean hospitals are full. The line rises after a bad year, so a division can be under it with thousands of patients.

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
python -m pip install -r requirements.txt
python Source/model/fit_district_alert.py
```

`requirements.txt` lists every Python library in the repository, including those for the notebooks. The forecast takes under a minute. It reads the district file, adds any new days in `data/live/division_daily.csv`, and writes `data/processed/district_forecast.json`. The count model's figures can move by a few percent between library versions. The three readings do not. The 2026 scores will move slightly as December's reports are added.

`Source/model/extract_first_version.py` copies the first dashboard's supply sites and trigger scores out of git history into `data/processed/first_version.json`. The training code for that version is not in this repository.

## Switch on the live pull

`Source/live/fetch_dghs.py` finds new reports on the [DGHS list](https://dghs.gov.bd/pages/miscellaneous-infos?filters=%7B%22miscellaneous_info_type%22%3A%226a9cf0471fa8cd87d1f50227%22%7D) and reads the division totals from each one. The Bangla names come out of the PDFs garbled, so it checks the arithmetic instead: districts must add up to divisions, and divisions to the national line, in all seven columns. A report that does not add up is skipped and its day stays missing.

1. **Try it once.** Open Actions, choose **Pull DGHS reports**, and press **Run workflow**. DGHS has refused some cloud servers. If it refuses GitHub, run `python Source/live/fetch_dghs.py` on a computer and commit `data/live/`. This needs `pdftotext`, which comes with [Poppler](https://poppler.freedesktop.org/).
2. **Turn on the daily schedule.** Under Settings → Secrets and variables → Actions → Variables, add `LIVE_FEED` with the value `on`. It then runs every evening, Dhaka time, and reruns the forecast whenever a report arrives.
3. **Turn on the emails.** Add the secrets `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_FROM`, `ALERT_TO` and `MAINTAINER_TO`, then the variable `SEND_ALERTS` with the value `on`.

DGHS often posts two to four days late and skips a day now and then. A week counts once six of its seven days are in. If DGHS moves its list, change `LIST_PAGE` at the top of `fetch_dghs.py`. PDFs saved by hand, with the date in the name such as `20261204_dengue_all.pdf`, can be read with `--folder reports`.

Weeks read this way have **division totals** only, so the district table is empty for them.

### Emails

A division gets one email at a warning and one when it crosses its line, from March to December. It stands down after four weeks with neither. If no report arrives for a week, the maintainers are told and division alerts wait for current data.

Replayed on 2023 to 2025, a warning email would have come before 9 of 21 onsets. That is lower than the 15 above, because several divisions were already over their line when the season began. To see a past season:

```powershell
python Source/live/send_alerts.py --replay 2025
```

>Before anyone acts on these emails they should run the model for a season alongside real life and agree with a partner.

## Weather on page

The small rain button under the map is off until pressed. It then rains on each division in proportion to the (selected) week's rainfall. Twice the rain is twice as dense! A chart of rain, temperature and humidity opens below. *Note, this data does not feed the forecast model.*

`Source/live/fetch_weather.py` pulls the data from NASA POWER, which needs no key. `.github/workflows/weather.yml` runs it every day and republishes the page. This is separate from the DGHS pull, so one can stop without the other. To pause it, open Actions, choose **Pull weather**, and disable the workflow from its menu.

The figures are **estimates** for one point at each division's main city, not rain-gauge readings.

## Checks and the live site

`.github/workflows/deploy.yml` runs on pull requests into `main` and on pushes to `main`. It checks that the Python, the JSON and the dashboard script parse, that the report reader matches a real DGHS table, and that every file the page loads is in the repository. The site is published only from `main`, and only after those checks pass.

For that to apply, **Settings → Pages → Build and deployment → Source** has to be **GitHub Actions**. Until then, GitHub Pages serves `index.html` straight from `main`.

```powershell
python .github/scripts/check_site.py --built
python Source/live/tests/test_fetch_dghs.py
```

## Known limits

- Admissions are counted at the hospital of treatment, not patient's home.
- A division holds millions of people. The forecast does not say which district will rise.
- The three hospitals for each division depend on population and travel time. They do not change with the forecast or with beds in use.
- High chances run too high. Weeks called near 98% were over the line about 83% of the time.

## Data access statement

The data behind the forecast, the page and the notebooks are in this repository, under `data/`, free to download without an account or request. They are counts by area, with no patient records. One source is not included and is named below.

**Who owns the data.** The admission counts come from the daily dengue press releases of the Directorate General of Health Services (DGHS), Government of Bangladesh. DGHS publishes them openly, but we found no licence stated, so this repository holds only the counts, not the PDFs. The compiled datasets belong to the authors named below. We own none of the source data.

| File | What it is | Owner, and where to get the original | Licence |
| --- | --- | --- | --- |
| `data/raw/cases/dengue_district_daily_2022_2026.csv` | Daily admissions by district. Used for the forecast and the page | Saha and Sahajee Prachi (2026), [doi:10.17632/xmkrm5mpjt.1](https://doi.org/10.17632/xmkrm5mpjt.1). It extends Naher (2026), [doi:10.17632/z5mvwrfgsz.1](https://doi.org/10.17632/z5mvwrfgsz.1) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `data/live/division_daily.csv` | New days since 3 December 2026, by division | Read from [DGHS press releases](https://dghs.gov.bd). Each row keeps the address of its report | Public government reports |
| `data/raw/cases/mendeley_division_monthly_2020_2025.xlsx` | Monthly admissions by division. The page uses 2020 and 2021 | Hasan, Ifti and Ifty (2025), [doi:10.17632/cgwjshkx5k.2](https://doi.org/10.17632/cgwjshkx5k.2) | CC BY 4.0 |
| `data/raw/cases/opendengue_SEARO_temporal_V1_3.csv` | National series. The page uses 2008 to 2024 | [OpenDengue](https://opendengue.org) V1.3, Clarke et al. (2024), [doi:10.1038/s41597-024-03120-7](https://doi.org/10.1038/s41597-024-03120-7) | CC BY 4.0 |
| `data/raw/cases/kaggle_daily_division_2022_2025.csv` | Daily admissions and weather by division. Used by the notebooks and to cross-check the district file | [Kaggle, brownsugar297](https://www.kaggle.com/datasets/brownsugar297/dengue-and-weather-data-bangladesh-20222025) | CC0, per its description |
| `data/raw/weather/division_daily.csv` | Daily rain, temperature and humidity. Shown on the page only | [NASA POWER](https://power.larc.nasa.gov) | CC BY 4.0 |
| `data/raw/geo/bgd_admin1.geojson`, `bgd_admin2.geojson` | Division and district boundaries | Bangladesh Bureau of Statistics, through [HDX](https://data.humdata.org/dataset/cod-ab-bgd) | [CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/) |
| `data/raw/geo/worldpop_bgd_2020_1km.tif` | Population in 2020 | [WorldPop](https://www.worldpop.org), University of Southampton | CC BY 4.0 |
| `data/raw/geo/map_motorized_friction_2020.tif` | Road travel time | [Malaria Atlas Project](https://malariaatlas.org), Weiss et al. (2020) | CC BY 4.0 |
| `data/raw/geo/osm_health_facilities.geojson` | Health facilities | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), through HDX | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |

**What we changed.** `data/processed/district_forecast.json` holds our weekly totals, action lines, forecasts and scores. We added district counts up to divisions and Monday-to-Sunday weeks, and scaled a week with six reported days up to seven. `data/raw/processes/weekly_dengue_cases.csv` is the Kaggle file added up by week. `data/processed/first_version.json` holds the supply sites and scores from the first dashboard.

**Not included.** The hospital bed list behind the supply sites is DGHS's, taken from a [Kaggle upload](https://www.kaggle.com/datasets/hasibur013/bangladesh-hospital-dataset) that states no licence. Only the chosen hospitals and their bed counts appear here.

**If you reuse the data,** credit the original owner, not this project, and follow the licence in the table. A database made from the OpenStreetMap file must be shared under ODbL too. A map or figure only needs the credit. The authors and licensors do not endorse this project. Full credits are in [`data/raw/SOURCES.md`](data/raw/SOURCES.md).

## Other work in this repository

`Cases Forecasting Experiments/` holds notebooks comparing a naive forecast, SARIMAX, and XGBoost for weekly patient counts. On the saved Dhaka holdout, none of them beat carrying the current week forward, so those forecasts are not used. The weekly input file is in `data/raw/processes/`.
