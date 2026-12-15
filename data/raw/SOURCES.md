# Data sources

One line per raw file. "To confirm" means the licence was not visible to us. Check it on the source page before republishing the file.

| File | Source | Licence |
| --- | --- | --- |
| `cases/dengue_district_daily_2022_2026.csv` | Saha, D. and Sahajee Prachi, P. (2026), Mendeley Data, V1, [doi:10.17632/xmkrm5mpjt.1](https://doi.org/10.17632/xmkrm5mpjt.1). Compiled from DGHS daily press releases, 1 January 2022 to 3 December 2026 | CC BY 4.0 |
| `cases/mendeley_division_monthly_2020_2025.xlsx` | Mendeley Data, V2, [doi:10.17632/cgwjshkx5k.2](https://data.mendeley.com/datasets/cgwjshkx5k) | CC BY 4.0 |
| `cases/opendengue_SEARO_temporal_V1_3.csv` | [OpenDengue](https://opendengue.org) V1.3 | CC BY 4.0 |
| `cases/kaggle_daily_division_2022_2025.csv` | Kaggle, brownsugar297, [Dengue and Weather Data Bangladesh 2022–2025](https://www.kaggle.com/datasets/brownsugar297/dengue-and-weather-data-bangladesh-20222025) | **To confirm** |
| `cases/fazlyrabbi_national_monthly_2008_2019.csv` | Kaggle, fazlyrabbi, [Dengue Incidents and Weather Data of Bangladesh](https://www.kaggle.com/datasets/fazlyrabbi/dengue-incidents-weather-of-bangladesh) | **To confirm.** No longer used, so it can be deleted |
| `processes/weekly_dengue_cases.csv` | Weekly totals for the notebooks in `Cases Forecasting Experiments/`, made from the Kaggle daily file | Same as the Kaggle file |
| `geo/bgd_admin1.geojson`, `geo/bgd_admin2.geojson` | [HDX COD-AB Bangladesh](https://data.humdata.org/dataset/cod-ab-bgd), Bangladesh Bureau of Statistics | **To confirm.** Listed as public |
| `geo/worldpop_bgd_2020_1km.tif` | [WorldPop](https://www.worldpop.org) 2020, UN-adjusted, 1 km | CC BY 4.0 |
| `geo/map_motorized_friction_2020.tif` | [Malaria Atlas Project](https://malariaatlas.org), Weiss et al. 2020 | CC BY 4.0 |
| `geo/osm_health_facilities.geojson` | © OpenStreetMap contributors, HOT export through HDX | ODbL. Tables made from it must be shared under ODbL too |
| `weather/division_daily.csv` | [NASA POWER](https://power.larc.nasa.gov) daily data, pulled by `Source/live/fetch_weather.py`. Credit: "These data were obtained from the NASA Langley Research Center (LaRC) POWER Project funded through the NASA Earth Science/Applied Science Program." | Free to use with credit |

New days in `data/live/division_daily.csv` are read from DGHS daily dengue press releases. Each row keeps the address and SHA-256 of its report.

Not in this repository: the hospital bed list behind the supply sites. It came from a [Kaggle upload](https://www.kaggle.com/datasets/hasibur013/bangladesh-hospital-dataset) whose licence and original source were not confirmed.
