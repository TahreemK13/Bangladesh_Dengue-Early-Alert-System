# Daily District-Level Dengue Hospitalisations, Deaths and ERA5 Weather in Bangladesh, 2022–2026

Version 1 · Licence: CC BY 4.0 · doi:10.17632/xmkrm5mpjt.1

Daily dengue admissions, deaths, discharges and current hospital load for all 64 districts of Bangladesh and Dhaka City, 1 January 2022 to 3 December 2026, with daily ERA5 weather for each district. The counts come from the daily dengue press releases of the Directorate General of Health Services (DGHS), Bangladesh.

## How to cite

> Saha, Durjoy; Sahajee Prachi, Protiti (2026), "Daily District-Level Dengue Hospitalisations, Deaths and ERA5 Weather in Bangladesh, 2022–2026", Mendeley Data, V1, doi: 10.17632/xmkrm5mpjt.1

This dataset extends, and should be cited with:

> Naher, N. (2026). An Empirical Study of Dengue Outbreaks in Bangladesh Using Visibility Graph and Feature-Ranking Analysis. Mendeley Data, V1. doi:10.17632/z5mvwrfgsz.1

## Sources and licences

- DGHS daily dengue press releases, https://dghs.gov.bd (public government reports; counts only, PDFs not included). Archived copies: Internet Archive, https://web.archive.org
- Weather: contains modified Copernicus Climate Change Service information (2026); neither the European Commission nor ECMWF is responsible for any use of it. ERA5: Hersbach et al. (2020), doi:10.1002/qj.3803. Weather data by Open-Meteo.com (CC BY 4.0), doi:10.5281/zenodo.7970649
- District coordinates: GeoNames, https://www.geonames.org (CC BY 4.0)
- Base dataset (Naher, 2026): CC BY 4.0; used only for comparison, no values copied.

## Files

```
README.md
1_main_data/
  dengue_weather_district_daily.csv   START HERE: district counts + weather of the same day
  dengue_district_daily.csv           64 districts + Dhaka City
  dengue_division_daily.csv           8 divisions (Dhaka with and without Dhaka City)
  dengue_national_daily.csv           Bangladesh totals, with the totals DGHS printed
  weather_district_daily.csv          10 ERA5 daily variables per district
  Column_Descriptions.xlsx            definition, unit and source of every column
2_provenance_qc/
  source_manifest.csv                 one row per date: source URL, archive URL, SHA-256, status
  source_rows.csv                     every table row read from the PDFs, with page and position
  qc_checks.csv                       printed totals that do not equal the sum of their rows
  summary_division_counts.csv         counts read from the 4 one-page summary reports
  district_coordinates.csv            district headquarters coordinates
```

UTF-8 CSV, dates YYYY-MM-DD. Every date from 2022-01-01 to 2026-12-03 (1,798 dates) has a row in every dengue file.

## Key definitions

- **date**: report date; the 24 h window ends at 08:00 that day.
- **Dhaka**: Dhaka district outside the city corporations. **Dhaka City**: hospitals in the DNCC and DSCC areas.
- **new_gov_24h, new_pvt_24h, new_total_24h**: new admissions in the last 24 h (government, private, total).
- **cum_admitted, cum_deaths, cum_discharged**: totals since 1 January (restart each year). Kept as DGHS printed them, so cum_discharged can be negative early in the year and cumulative counts can fall after a DGHS revision.
- **currently_admitted**: patients in hospital at report time.
- **new_deaths_24h** (division and national files): daily change in cum_deaths.
- **qc_flag**: `ok`; `source_total_mismatch` (a printed total does not equal its rows, see qc_checks.csv; nothing corrected); `summary_only` (4 dates with only a one-page summary: district counts empty, division and national counts from its charts); `missing_report` (38 dates with no surviving report: counts empty, never interpolated).

Counts are hospital admissions reported to DGHS, not all infections. Some neighbouring districts share one ERA5 grid cell and have identical weather. Weather ends on 2026-12-01.

## Validation

1,709 of the 1,756 reports with a district table (97.3%) reconcile exactly with their printed totals. Summed to divisions, the data match the base dataset on 8,666 of 8,672 division-days (99.93%, 2022–2024). National totals match the DGHS 2023 year-end figures (321,179 admissions, 1,705 deaths) and figures published in the press for 2026.

## Steps to reproduce

1. Obtain the base dataset of Naher (2026), doi:10.17632/z5mvwrfgsz.1, for comparison with 2022–2024.
2. List the archived DGHS dengue press releases (dashboard.dghs.gov.bd/osource/images/docs/vpr/) with the Internet Archive CDX API (https://web.archive.org/cdx/search/cdx), keeping one capture per date from 1 January 2022 to 3 September 2026.
3. Download each PDF from its raw Wayback capture (https://web.archive.org/web/<timestamp>id_/<original URL>), and the releases from 4 September to 3 December 2026 from the DGHS website. Record the URL and SHA-256 hash of every PDF.
4. Extract the words and their positions from the district-table pages with Python and PyMuPDF; convert Bangla digits and normalise the text.
5. Group the words into table rows by position, read the 7 value columns, and match each Bangla row label to one of the 64 districts or Dhaka City.
6. Check every row and every printed district, division and national total against the sum of its rows; keep the row values and flag mismatches.
7. For the 4 one-page summary reports, read the division and national counts from the bar charts.
8. Build one row per date and region, leave missing dates empty, sum districts to divisions and to the national total, and derive daily deaths.
9. Download daily ERA5 weather for each district headquarters from the Open-Meteo Historical Weather API (models=era5, timezone Asia/Dhaka) and join it to the district table by date.
10. Validate: compare the division sums with the base dataset and the national totals with published DGHS and press figures.

## Tracing a value to its source

Example: Rangpur district, 28 October 2024.

1. In `source_manifest.csv`, the row for 2024-10-28 gives the archived PDF (https://web.archive.org/web/20261012094626id_/https://dashboard.dghs.gov.bd/osource/images/docs/vpr/20241028_dengue_all.pdf), its SHA-256 and the table pages (8, 9, 10). Check the downloaded file with `certutil -hashfile <file> SHA256` (Windows) or `sha256sum <file>` (Linux/macOS).
2. On page 10, Rangpur has two rows: serial 59 (2, 0, 2, 95, 0, 90, 5) and Rangpur Medical College Hospital (8, 0, 8, 94, 0, 81, 12). The 7 columns are: 24 h government, 24 h private, 24 h total, cumulative admitted, cumulative deaths, cumulative discharged, currently admitted.
3. Their sum (10, 0, 10, 189, 0, 171, 17) is the value in `dengue_district_daily.csv`. Every row read is listed in `source_rows.csv`.
4. Weather: open https://archive-api.open-meteo.com/v1/archive?latitude=25.74664&longitude=89.25166&start_date=2024-10-28&end_date=2024-10-28&models=era5&timezone=Asia%2FDhaka&daily=temperature_2m_max,precipitation_sum (sunshine is given in hours in the dataset; Open-Meteo gives seconds).

## Contact

Durjoy Saha (corresponding author), durjoy.saha1111@gmail.com
