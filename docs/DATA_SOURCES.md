# Data sources — what exists, what we tested, what we found

> **Note (2026-11-10):** references below to "notebook 01 / 01b / 02 / 03" point to the exploratory notebooks at commit `eca1c57`; they were merged into `notebooks/snowpredict.ipynb` (D-042).

All probes were run on 2026-11-09. "St. Anton" = 47.13, 10.27. "Independence Pass" = SNOTEL 542:CO:SNTL (39.07543, -106.61154, 10,570 ft / 3222 m).

---

## 1. Open-Meteo Historical Weather API (primary source; required by staff)

Endpoint: `https://archive-api.open-meteo.com/v1/archive`. Docs: https://open-meteo.com/en/docs/historical-weather-api
No API key is needed. Data is daily or hourly for any lat/lon.

### 1.1 Models (`models=` parameter), as tested

| Model | Coverage observed | Resolution | Snow depth | Snowfall | Sunshine/wind | Notes |
|---|---|---|---|---|---|---|
| `era5` | 1940 → ~5 days ago (last value 2026-11-03) | 0.25° (~25 km) | **no** | yes | yes | Consistent over the whole period |
| `era5_land` | 1950 → ~5 days ago | 0.1° (~9 km) | **yes** | no | no | Land-surface variables only (temp, snow depth) |
| `era5_seamless` | 1940 → present | mix | yes | yes | yes | Merges ERA5 + ERA5-Land. Stable, no switch in 2017 |
| `ecmwf_ifs` | **2017 →** present | ~9 km | only recent | yes | yes | Operational model, not a reanalysis |
| `cerra` | 1985 → **2021-06-30** | 5.5 km, **Europe only** | yes | yes | yes | Best resolution, but stops in 2021 |
| `best_match` | 1940 → present | varies | yes | yes | yes | **Switches to IFS in 2017. Do not use.** |

### 1.2 Variables confirmed returning values (`era5_seamless`, daily)
`weather_code, temperature_2m_max/min/mean, apparent_temperature_mean, precipitation_sum, rain_sum,
snowfall_sum, snowfall_water_equivalent_sum, precipitation_hours, sunshine_duration, daylight_duration,
wind_speed_10m_max, wind_gusts_10m_max, wind_direction_10m_dominant, shortwave_radiation_sum,
cloud_cover_mean, relative_humidity_2m_mean, pressure_msl_mean`
Hourly: `snow_depth` (m), `cloud_cover_low`, `boundary_layer_height`.
Returned **null** in the archive: `freezing_level_height`, `visibility`, `snow_depth_water_equivalent`.
**Correction (session 2):** snow depth is *also* available as daily `snow_depth_mean` / `snow_depth_max` (era5_land). Verified at 39.2, -106.9 on 2020-01-15: 0.70 / 0.71 m. The session-1 validation (§2.2) used hourly `snow_depth` at 12:00 local; later work uses the daily mean.

**Rate limits:** the free tier allows about 10k calls/day. Long date ranges and many variables count as multiple calls. We cache every response (D-011), so re-runs cost nothing.

### 1.3 ⚠ `best_match` has a structural break in 2017
St. Anton, Jan 15 daily mean temperature:

| Year | best_match | era5_land | ecmwf_ifs |
|---|---|---|---|
| 2016 | -8.2 | -8.2 | null |
| 2018 | **-1.9** | -9.3 | -1.9 |
| 2022 | **+9.6** | +1.3 | +9.6 |

From 2017 on, `best_match` equals IFS; before that it equals ERA5-Land. A model trained on 2005–2016 and tested on 2018+ would be learning a change in data source, not a change in weather. Hence the rule: pin the model.
Same day (2021-01-10, St. Anton): IFS gives -4.2°C and ERA5 gives -14.4°C. The disagreement between models is large in complex terrain.

### 1.4 The `elevation=` parameter
Open-Meteo applies a lapse-rate correction to **temperature only**. St. Anton, 2020-01-15, `era5_seamless`:

| elevation | T mean | snow_depth |
|---|---|---|
| 1300 m | -3.6 | 1.16 m |
| 2000 m | -8.1 | 1.16 m |
| 2800 m | -13.3 | 1.16 m |

**Snow depth and snowfall are grid-cell values and do not respond to elevation.** By default, the API uses the grid-cell terrain height (St. Anton = 1286 m, which is village level, not the slopes). This is the main weakness of reanalysis for ski conditions.

### 1.5 Other Open-Meteo APIs checked

| API | What it is | Usable for us? |
|---|---|---|
| Seasonal (`seasonal-api.open-meteo.com/v1/seasonal`) | ECMWF SEAS5 ensemble (51 members), 6+ months ahead | **Only from 2025-09-01 onward** (`start_date` error). No historical hindcasts, so we can't backtest against a real 30-day forecast over 20 winters. Could still serve as a one-season "live" comparison for 2025-26/2026-27. |
| Historical Forecast (`historical-forecast-api`) | Archived short-range forecast output | Starts ~2017 (null in 2016). Same values as IFS. Only short lead times, so not relevant at 30 days. |
| Previous Runs (`previous-runs-api`) | Forecasts issued N days before | Returned null for lags of 7/14 days in Jan 2024. Lags are at most a few days and coverage is recent only. Not useful. |
| Climate (`climate-api`, CMIP6) | Climate-model simulations, 1950–2050 | Free-running simulations, not tied to real weather dates. Not useful as observations. |

**Implication:** a real 30-day forecast product to compare against does not exist historically in Open-Meteo. Our baselines are climatology (required) and persistence.

---

## 2. NRCS SNOTEL (ground-truth station observations; supplementary)

REST API: `https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/` (no key). Info: https://www.nrcs.usda.gov/wps/portal/wcc/home/
Automated stations in US western mountains: **919** SNOTEL stations (UT 141, CO 118, MT 96, WY 90, ID 87, OR 82, WA 79, AK 78, NV 58, CA 36, NM 29, AZ 23).
Daily elements: `WTEQ` snow water equivalent (in), `SNWD` snow depth (in), `TAVG/TMAX/TMIN` (°F), `PREC` accumulated precipitation (in), `PRCP` increment.

Example: `.../data?stationTriplets=542:CO:SNTL&elements=SNWD,WTEQ,TAVG,PREC&duration=DAILY&beginDate=1980-10-01&endDate=2026-05-31`
Station list: `.../stations?stationTriplets=*:*:SNTL` (adding `returnStationElements=true` for all stations fails with a 400 "too many elements" error. Request it for a short list instead.)

⚠ The `beginDate` in station-element metadata is **not reliable** for record length. Snowbird's metadata says WTEQ starts in 2016, yet it returns values for 2000. Always count actual non-null values.

### 2.0 AWDB `/data` parameters that matter (from `https://wcc.sc.egov.usda.gov/awdbRestApi/v3/api-docs`)
| Param | Default | We use | Why |
|---|---|---|---|
| `returnFlags` | false | **true** | QC/QA flag per value |
| `returnOriginalValues` | false | **true** | adds `origValue`/`origQcFlag`, the value before NRCS edited it |
| `returnSuspectData` | **false** | **true** | the default silently drops suspect values, a hidden filter (D-009) |
| `periodRef` | END | END (explicit) | timestamp convention; alignment with Open-Meteo is checked via lag correlation |
| `centralTendencyType` | NONE | **never** | NRCS 30-yr normals include test years, so using them leaks (D-010) |

Example of an edit: Ivanhoe 547:CO, SNWD, 2010-01-02. The original value was 204 in (`origQcFlag` S); it was edited to 31 in (`qcFlag` E).

### 2.0b Flag definitions
Sources: the header of the NRCS Report Generator CSV (https://wcc.sc.egov.usda.gov/reportGenerator/) and the hourly SNOTEL dataset documentation (https://zenodo.org/records/7820056).

**QC flags (`qcFlag`)**
| Flag | Meaning |
|---|---|
| V | Valid: validated data |
| N | No profile for automated validation |
| E | Edit: minor adjustment for sensor noise |
| K | Estimate |
| C | Correction: a different equation was applied to the sensor voltage |
| B | Back-estimate: regression to homogenize snow-course and snow-pillow data |
| X | External estimate |
| S | Suspect |
| M | Missing |

**QA flags (`qaFlag`)**
| Flag | Meaning |
|---|---|
| P | Provisional: preliminary human review |
| A | Approved: processing and final review complete |
| R | Raw: no human review (reported by other sources) |
| F | Flagged: automated QC flag assigned (reported by other sources) |

Ivanhoe SNWD 1998–2026 (qcFlag, qaFlag) tally:

| (qcFlag, qaFlag) | Count |
|---|---|
| (V, –) | 6426 |
| (E, –) | 2598 |
| (V, A) | 422 |
| (E, A) | 253 |
| (V, P) | 185 |
| (K, A) | 56 |
| (E, P) | 56 |
| (K, P) | 33 |

About ⅓ of the values are edited or estimated.

### 2.0c Known caveat: SNOTEL temperature sensor change
In the mid-2000s, SNOTEL's temperature sensor change introduced an artificial warm bias at high elevations. See Oyler et al. (2015), *Geophysical Research Letters*, "Artificial amplification of warming trends across the mountains of the western United States." This is another structural-break risk, comparable to `best_match` (§1.3). We therefore prefer Open-Meteo temperature for features. NRCS issued a bias correction (the NOAA9 polynomial), which the Zenodo hourly dataset applies.

### 2.1 Usable record length: count of "good winters" (≥100 of 121 Dec–Mar days non-null)

**Aspen area** (distance from Aspen town):

| Station | Elev (ft) | km | WTEQ | SNWD | TAVG |
|---|---|---|---|---|---|
| 542 Independence Pass | 10,570 | 22 | 1981–2026 (46) | 2007–2026 (19) | 1986–2026 (40) |
| 556 Kiln | 9,610 | 23 | 1981–2026 (46) | 2004–2026 (23) | 1986–2026 (40) |
| 369 Brumley | 10,570 | 26 | 1981–2026 (46) | 2004–2026 (23) | 1986–2026 (41) |
| 547 Ivanhoe | 10,540 | 26 | 1992–2026 (35) | 1998–2026 (25) | 1992–2026 (33) |
| 658 Nast Lake | 8,710 | 22 | 1986–2026 (41) | 2004–2026 (22) | 1986–2026 (40) |
| 737 Schofield Pass | 10,640 | 28 | 1986–2026 (41) | 1998–2026 (28) | 1986–2026 (40) |
| 669 North Lost Trail | 9,190 | 31 | 1986–2026 (41) | 2004–2026 (21) | 1986–2026 (40) |
| 380 Butte (Crested Butte) | 10,190 | 35 | 1981–2026 (46) | 2004–2026 (22) | 1986–2026 (40) |
| 1101 Chapman Tunnel | 10,090 | 18 | 2008–2026 (19) | 2010–2026 (17) | 2008–2026 (19) |
| 1141 Upper Taylor | 10,710 | 23 | 2010–2026 (17) | 2010–2026 (17) | 2010–2026 (17) |
| 1326 Castle Peak | 11,510 | 21 | 2025 only | — | — |

**Other resort stations** (counted from 2001 onward only):

| Station | Resort | WTEQ | SNWD | TAVG |
|---|---|---|---|---|
| 766:UT Snowbird | Snowbird | 26 | 24 | 23 |
| 366:UT Brighton | Brighton | 26 | 26 | 20 |
| 842:CO Vail Mountain | Vail | 26 | 20 | 26 |
| 415:CO Copper Mountain | Copper | 26 | 21 | 26 |
| 784:CA Palisades Tahoe | Palisades | 26 | 24 | 25 |
| 590:MT Lone Mountain | Big Sky | 26 | 24 | 26 |
| 791:WA Stevens Pass | Stevens Pass | 26 | 23 | 25 |
| 1082:WY Grand Targhee | Targhee | 19 | 20 | 18 |

Other active stations named after resorts: Loveland Basin (602:CO), Tower/Steamboat (825:CO), Berthoud Summit (335:CO), Heavenly Valley (518:CA), Thaynes Canyon/Park City (814:UT), Mt Hood Test Site (651:OR), Wells Creek/Mt Baker (909:WA), Schweitzer Basin (738:ID).
**Pattern:** SWE and precipitation go back to roughly 1980. Snow-depth sensors were added around 1998–2007, so depth gives about 20 winters.

### 2.2 Validation: Open-Meteo vs SNOTEL at Independence Pass (Dec–Mar, 2007–2026)
Open-Meteo queried at the station's lat/lon with `elevation=3222`; snow depth taken at 12:00 local.

| Comparison | n days | Pearson r | Mean obs | Mean model |
|---|---|---|---|---|
| SNWD vs ERA5-Land `snow_depth` (inches) | 2271 | **0.936** | 39.2 | 30.8 (≈21% low) |
| TAVG vs ERA5-Land T2m (°C) | 2268 | 0.925 | -8.9 | -8.2 |
| TAVG vs ERA5 T2m (°C) | 2268 | 0.938 | -8.9 | -7.8 |

At this site Open-Meteo's reanalysis tracks real snow depth well, but it is biased low. We have checked one station only so far; the rest should be checked in the notebook.

---

## 3. Not pursued (and why)
- **Meteostat:** linked by mistake in the original proposal. Staff require Open-Meteo.
- **European in-situ snow data** (e.g. Austrian/Swiss/Italian station networks): fragmented across national agencies, often with access requests or non-English portals. No single free API equivalent to SNOTEL.
- **Resort-reported snow reports (OnTheSnow, etc.):** no historical API. Scraping is fragile, and resort figures are marketing numbers.

---

## 4. Notebook 01 results (2026-11-10). Full evidence is in `notebooks/01_data_source_eda.ipynb` §7
- `/stations?stationTriplets=*:*:SNTL` returns **only active stations** (919, all with endDate 2100). Use the `activeOnly=false` parameter (if needed) to see retired ones.
- Flag codes seen in the data but missing from our NRCS definition list: QC `G`, `T` (in `orig_qc_flag`) and QA `U`. They appear on missing/null rows (e.g. `M`/`U` on pre-record PRCP). Treat them as unknown and do not use them as quality evidence.
- QC flag `C` (sensor equation correction) is on ~56 % of SNOTEL temperature values. This is consistent with NRCS's temperature re-processing.
- Validation (Dec–Mar, 1995–2026, ERA5-Land at station lat/lon/elevation): depth r 0.85–0.96 except North Lost Trail 0.55; bias −4 % (Kiln) to −59 % (Snowbird); temperature r ≈ 0.9 except Butte 0.12, Nast Lake 0.67.
- **Date alignment:** SNOTEL value dated *t* best matches Open-Meteo `snow_depth_mean` of day *t+1* (19 of 20 stations; lag correlation of daily changes).
- Elevation test at Aspen: snow depth 0.69 → 0.73 m at 3400 m (an otherwise constant snow field). Possibly a different grid cell is chosen. Unverified.

## 5. Independent verification (notebook 01b, 2026-11-10)

**SNOTEL: our parser vs the NRCS Report Generator CSV** (an independent NRCS endpoint, fetched via `src/lineage_text.py`, removed in D-042; see commit `eca1c57` to reproduce).
Checked at Ivanhoe (547:CO, ~12.7k days) and Palisades Tahoe (784:CA, ~16.7k days):
- 100 % exact match for WTEQ, SNWD, TAVG, TMAX, TMIN and PRCP, and 99.73 % for PREC. **0 unexplained mismatches.**
- The leftover differences are fully explained:
  - (a) **PREC resets to 0 at the start of each water year (Oct 1)**, so difference it within a water year or use PRCP.
  - (b) **Suspect (S) values**, which AWDB returns only because we set `returnSuspectData=true` and which the Report Generator hides. Some are physically impossible, e.g. Ivanhoe TMIN = 2148.6 °F on 1994-10-01, so cleaning must drop S values.
- Report Generator URL format: `https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customSingleStationReport/daily/<triplet>%7Cid=%22%22%7Cname/POR_BEGIN,POR_END/<EL>::value,...`
- NRCS's own CSV header warns that data are "subject to revision regardless of indicated Quality Assurance level" and that "SNOTEL air temperature data contains a known bias".

**SNOTEL date semantics (checked directly).**
- SNWD, WTEQ and PREC are instantaneous midnight readings. With `periodRef=END`, the AWDB value dated *d* is the reading at the **end of day *d*** (SNWD END(*d*) = START(*d*+1)). The Report Generator labels the same reading "start of day *d*+1".
- Daily aggregates (TAVG/TMAX/TMIN/PRCP) carry the same date under either setting.
- **For modelling:** weather on day *d* pairs with SNWD dated *d*, and "depth 30 days after *t*" is SNWD dated *t*+30.
- This explains notebook 01's lag result: the end-of-day reading leads Open-Meteo's daily *mean* by about a day.
- SNOTEL stamps are in local *standard* time all year, while `timezone=auto` switches to daylight time in mid-March. The resulting ≤1 h offset is negligible for daily depth.

**Open-Meteo: daily vs hourly.** With `timezone=auto`, daily `snow_depth_mean/max` equal the **local-calendar-day** mean/max of the hourly `snow_depth` on 100 % of 182 days (ERA5-Land and ERA5-seamless, Aspen 2023-24). Aggregating by UTC day would disagree on 34–50 % of days, so always request `timezone=auto`.
- **Temperature (01b §3b, done 2026-11-10).** At two SNOTEL stations (station lat/lon and elevation, ERA5-Land, 2022-11-01 to 2023-04-30, 181 days each, 24 local hours every day), daily `temperature_2m_mean` matches the **local-day (00–23 h) mean** of the hourly `temperature_2m`:
  - max |diff| 0.071 °C, and 100 % of days are within 0.1 °C (one display step);
  - 85.6 % (Independence Pass 542:CO) and 80.1 % (Palisades Tahoe 784:CA) of days are within 0.05 °C;
  - the UTC-day mean agrees on only 4.4 % / 5.0 % of days (max |diff| 2.87 / 2.52 °C), and shifting the local window by ±1–2 h is also far worse (≤ 35 % within 0.05 °C).
  - The leftover differences have a constant **+0.02 °C bias** (daily minus mean of the rounded hourly values) that does not change when the window is shifted. So it comes from precision, not windowing: Open-Meteo most likely averages unrounded hourly values and then rounds to 0.1 °C. This is negligible.
  - The first attempts (2026-11-10 00:39–00:40Z) returned HTTP 429 and are logged but not cached. The 200 responses came at 02:42Z: `data/raw/open_meteo/aggcheck_542_CO_SNTL__9690c8fa34.json` and `aggcheck_784_CA_SNTL__27e91c3f70.json`.
  - Requests: `https://archive-api.open-meteo.com/v1/archive?daily=snow_depth_mean,temperature_2m_mean,snow_depth_max&elevation=3222.0&end_date=2023-04-30&hourly=snow_depth,temperature_2m&latitude=39.07543&longitude=-106.61154&models=era5_land&start_date=2022-11-01&timezone=auto` and `https://archive-api.open-meteo.com/v1/archive?daily=snow_depth_mean,temperature_2m_mean,snow_depth_max&elevation=2441.0&end_date=2023-04-30&hourly=snow_depth,temperature_2m&latitude=39.18986&longitude=-120.26576&models=era5_land&start_date=2022-11-01&timezone=auto`.

**Rate limits.** Besides the per-minute limit, Open-Meteo has an **hourly** limit ("Hourly API request limit exceeded"). A full notebook-01 run can reach it, and a 65 s back-off does not clear it. The cache means re-runs cost nothing.

**pandas 3 note:** missing flag strings come back as NaN, not None. Use `pd.isna`, never `is None`.

**Tests:** `uv run pytest` runs 24 offline tests covering lineage, offline mode, manifest migration, verify_raw, parse and `winter_of`.

## 6. Cleaning (notebook 02, 2026-11-10)
Evidence and rules are in `notebooks/02_cleaning_snotel.ipynb`. Each rule's rows affected are in `data/processed/cleaning_log.csv`. Decisions: D-016 to D-025.

**Missingness (SNWD)**
- 40.5 % of station-days are NaN, but 39.8 % are days before the sensor was installed.
- Missing while installed: 1.19 % (2,043 days; 1.36 % in Nov–Apr). After the causal ≤3-day fill: 0.75 %.
- Gaps cluster in each sensor's first winters (~2003–2010) and are near zero after 2011.
- They are mostly NRCS suspect (S) removals.
- They are **not depth-dependent**: depth the day before a gap is 42.1 in vs an in-season mean of 41.1 in.
- Only 35 % coincide with a temperature gap.
- Temperature: ~14 % before install, ~1.7 % missing while installed. SWE and precipitation are almost complete.

**Output:** `data/processed/snotel_clean.parquet`
- 285,778 rows × 49 columns, 4.51 MB; 20 stations, 1978-10-01 to 2026-07-31.
- SI units, plus provenance columns per variable: `_clean_flag`, `_imputed`, `_nrcs_qc`, `_nrcs_qa`, `_nrcs_orig`.
- 84,261 usable target station-days (in season, measured, not imputed); 2.5 % zeros; skew 1.07.

**Surprises**
- **NRCS edits can be wrong.** At Vail on 2008-03-17 and 2008-04-10, raw readings of ~199 in were "edited" to 0 in. The spike rule caught both.
- **Stuck temperature loggers:** ~1,300 flat-lined days per temperature variable, mostly 1985–1991 at Palisades, Stevens Pass, Heavenly and Brumley.
- **−60.3 °F sentinel:** appears ~187 times in the original readings, 131 of them at Independence Pass.
- **No QA flags before ~2023.** Recent winters are mostly provisional (P), so NRCS may still revise them (D-024).

## 7. Modelling table and weather-input checks (notebook 03, 2026-11-10)
Full evidence is in `notebooks/03_modelling_table.ipynb`. Every number below is printed there. Decisions D-029 to D-036 (the notebook is at commit `eca1c57`).

**Inputs and lineage**
- 48 Open-Meteo feature chunks, 4.11 MB, all re-hashed against MANIFEST. Every request had the model pinned (`era5` / `era5_land`), an explicit `elevation=` (station elevation in m: Kiln 2929, Brumley 3222, Brighton 2679, Heavenly 2603) and `timezone=auto`.
- Request template (from `src/features.py`):
  `https://archive-api.open-meteo.com/v1/archive?daily=<vars>&elevation=<m>&end_date=<chunk end>&latitude=<stn>&longitude=<stn>&models=<era5|era5_land>&start_date=<chunk start>&timezone=auto`
- Exact URLs are in MANIFEST rows named `feat_*`. One minutely 429 was logged and not cached.
- The clean SNOTEL input was `snotel_clean.parquet`, sha256 `a8166694…`.

**Grid cells** (`cell_selection` was not passed, so the default `land` applied: an elevation-matched land cell, not necessarily the nearest)

| Station | ERA5 cell | km from station | ERA5-Land cell | km from station |
|---|---|---|---|---|
| Kiln | 39.25, −106.50 | 12.4 | 39.30, −106.70 | 7.6 |
| Brumley | 39.00, −106.50 | 10.4 | 39.10, −106.50 | 3.9 |
| Brighton | 40.50, −111.50 | 13.0 | 40.60, −111.60 | 1.5 |
| Heavenly | 39.00, −120.00 | 11.1 | 38.90, −119.90 | 3.1 |

- Each station uses the same cell in every chunk.
- Kiln and Brumley share no cell.
- Time zones: America/Denver (UTC−7) and America/Los_Angeles (UTC−8), fixed standard-time offsets.

**Quality**
- 10,592 days per station, 0 NaN, no duplicate days at chunk seams.
- Zero violations of the physical checks (temperature ordering, non-negativity, RH/cloud 0–100, pressure 940–1080 hPa, sunshine ≤ CBM day length + 0.25 h).
- **Snowfall vs precipitation are inconsistent:**
  - `snowfall_sum` > 0.7 × `precipitation_sum` + 0.1 on 520–1,371 days per station (8.8–23.7 % of wet days, by precipitation band).
  - Maximum ratio 1.9–2.45.
  - 127–321 days per station with snowfall > 0 and precipitation = 0.
  - So the two are separately derived; never compute rain = precipitation − snowfall/0.7 (D-030).
- Largest daily precipitation totals line up with known storms. Heavenly: 2022-12-31 (97.1 mm), 2021-10-24 (90.2 mm), 2017-01-08 (84.1 mm).

**Agreement with SNOTEL** (in-season, each resort's modelled winters)

| | Aspen | Brighton | Heavenly |
|---|---|---|---|
| r(ERA5 tmean, SNOTEL tavg) | 0.94 | 0.87 | 0.88 |
| ERA5 − SNOTEL temperature bias (°C) | +0.41 | −1.73 | −0.82 |
| r(monthly precipitation) | 0.85 | 0.88 | 0.97 |
| r(daily precipitation) | 0.71 | 0.77 | 0.88 |
| ERA5 / SNOTEL precipitation total | 0.95 | **0.61** | 0.96 |
| r(ERA5-Land depth, SNWD) | 0.90 | 0.94 | 0.96 |
| ERA5-Land / SNWD mean depth | 1.00 | 0.75 | 0.64 |

**Consistency over time**
- ERA5 − ERA5-Land temperature has no step; the test-period shift is −0.26 to +0.16 °C, under 1 SD between winters.
- SNOTEL − ERA5 temperature at Aspen drifts about −1 °C from ~2013 (test mean −0.54 °C, about 1 SD). This is one more reason not to use SNOTEL temperatures as features.
- Brighton's SNOTEL temperature record starts in 2007.

**Target and table**
- Aspen composite: Kiln and Brumley are both present on 4,120 of 4,169 in-season days; 45 days have only Kiln and 4 only Brumley. r = 0.94; Kiln is 2.9 cm shallower on average.
- Modelling table: **14,319 rows × 61 columns** (2.0 MB parquet); 14,231 measured labels; 13,862 complete-case rows.
- Split rows (train / val / test):

| | Train | Val | Test |
|---|---|---|---|
| Aspen | 2,357 | 725 | 1,087 |
| Brighton | 3,444 | 725 | 1,087 |
| Heavenly | 3,082 | 725 | 1,087 |

**Raw NRCS originals:** frequent multi-day glitches (e.g. Brighton 2023-11-23: 208 in on a 10 in day). In training winters 1998–2016, an exploratory causal QC (since removed, D-042; code at commit `eca1c57`) rejects 137 readings at Kiln and 293 at Brighton, with 0 wrong at either.

## 8. Whole-project audit observations (2026-11-09 ET)

These are local checks on the preserved data, not new API pulls. Starting commit:
`419d753542206cacfc7660f722de9ea69a9d35e1`. Full interpretation and remedies: `CODE_AUDIT.md`.

- `uv run pytest -q`: **64 passed**.
- `uv run python src/verify_raw.py`: **135 cached files, 0 problems**.
- Every notebook passed a separate fresh kernel with `SNOWPREDICT_OFFLINE=1`. Executing copies in order 01, 01b, 02, 03
  reproduced all six files in `data/processed/` **byte for byte**. No numerical changes were made to the original outputs.
- The cache contains **163,089,990 bytes** (163.09 decimal MB), 135 cached files and 142 manifest rows. The 20 daily SNOTEL
  response files total **147,878,466 bytes**. Earlier notebook/checklist totals describe an earlier download state.
- The clean table is **285,778 × 49**, and the model table is **14,319 × 61**, with **14,231** non-null labels and no duplicate resort/issue-date key.
  Both data dictionaries match their saved tables. The cleaning log contains **40 entries**.
- Omitting only `prcp_sum_7` and `prcp_sum_30` from complete-case eligibility restores **230 Aspen rows**: 181 in test winter 2021,
  49 in validation winter 2020. Current complete cases include **zero** Aspen rows from winter 2021. Baselines currently include all 181.
  This coverage check did not compare test prediction errors.
- Post-fill, the full candidate table has **7** depth<SWE cases at SWE ≥1 in, **4** TMIN>TMAX cases, and **73** TAVG-outside-range cases
  using a ±1 °F tolerance. All 7 depth<SWE cases have imputed SNWD and occur outside the final four stations.
- “Measured” labels retain NRCS estimates: the label join includes **16 Aspen test station-days** flagged SNWD QC K and **6 Brighton
  station-days** (4 train, 1 validation, 1 test). These are station-day counts, not necessarily unique composite dates. Heavenly has none.

**Exact local query for these table/coverage findings** (run from the repository root):

```bash
uv run python - <<'PY'
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, 'src')
import sites

c = pd.read_parquet('data/processed/snotel_clean.parquet')
t = pd.read_parquet('data/processed/model_table.parquet')
m = pd.read_csv('data/raw/MANIFEST.csv')
cached = m[m.file.notna()].drop_duplicates('url', keep='last')
daily = cached[cached.source.eq('snotel') & cached.name.str.startswith('daily_')]
print('cache files, bytes, manifest rows, daily SNOTEL bytes:',
      len(cached), cached.bytes.sum(), len(m), daily.bytes.sum())
print('table shapes, labels, duplicate keys:', c.shape, t.shape,
      t.y.notna().sum(), t.duplicated(['resort', 'issue_date']).sum())
print('cleaning log entries:', len(pd.read_csv('data/processed/cleaning_log.csv')))
excluded = {'issue_date', 'resort', 'target_date', 'y', 'y_measured', 'winter', 'split'}
main = [x for x in t if x not in excluded and not x.startswith('rob_')]
reduced = [x for x in main if x not in {'prcp_sum_7', 'prcp_sum_30'}]
for r, cfg in sites.RESORTS.items():
    g = t[t.resort.eq(r) & t.y_measured & t.snwd_t.notna()]
    print(r, 'eligible/full/reduced:', len(g),
          len(g.dropna(subset=main)), len(g.dropna(subset=reduced)))
    if r == 'Aspen':
        print(g.groupby(['split', 'winter']).apply(lambda d: pd.Series({
            'eligible': len(d), 'full': len(d.dropna(subset=main)),
            'reduced': len(d.dropna(subset=reduced))})))
    j = c[c.station.isin(cfg['stations'])].merge(
        t[t.resort.eq(r)][['target_date', 'split', 'y_measured']],
        left_on='date', right_on='target_date')
    print(r, 'K target station-days:',
          j[j.y_measured & j.SNWD_nrcs_qc.eq('K')].groupby('split').size().to_dict())
bad_depth = (c.SNWD_cm < c.WTEQ_cm) & (c.WTEQ_cm >= 2.54)
print(c.loc[bad_depth, ['station', 'date', 'SNWD_cm', 'WTEQ_cm', 'SNWD_imputed']])
print('physical violations:', bad_depth.sum(), (c.TMIN_C > c.TMAX_C).sum(),
      ((c.TAVG_C < c.TMIN_C - 5/9) | (c.TAVG_C > c.TMAX_C + 5/9)).sum())
PY
```

**Causality counterexample:** unlike the existing value-only perturbation test, this query truncates the series and changes future missingness.

```bash
uv run python - <<'PY'
import sys
sys.path.insert(0, 'src')
import numpy as np
import pandas as pd
import clean

def series(values):
    i = pd.MultiIndex.from_product([['A'], pd.date_range('2020-01-01', periods=len(values))],
                                   names=['station', 'date'])
    return pd.Series(values, index=i, dtype=float)
s = series([5, np.nan, np.nan, 7])
print('full:', clean.ffill_short_gaps(s, 3)[0].tolist())
print('prefix:', clean.ffill_short_gaps(s.iloc[:3], 3)[0].tolist())
long_gap = series([5, np.nan, np.nan, np.nan, np.nan, 7])
print('same past, different future missingness:',
      clean.ffill_short_gaps(long_gap, 3)[0].iloc[:3].tolist())
PY
```

Observed: `full = [5, 5, 5, 7]`; `prefix = [5, NaN, NaN]`; changing future missingness also gives `[5, NaN, NaN]` for the same past dates.
This establishes a causality failure in gap *selection*, independent of the size of its effect on model errors. The latter has not been measured.

**Current external documentation checked during the audit:**
[Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api), data-source table and parameter definitions:
both pinned reanalysis products have a five-day publication delay; daily output aggregates hourly values; snow depth is in meters, snowfall in cm,
precipitation in mm and sunshine in seconds. The documented fixed-offset handling ignores DST changes inside a response. This supports the current
unit conversions and notebook 03's cached standard-time interpretation; the older 01b/DATA_SOURCES §5 claim that these responses switch at DST is inaccurate.
The primary target is still a station/composite observation, not resort-wide piste quality.

## 9. Milestone 3 validation checks (2026-12-04)

Ridge on reference error scored 12.54, 18.69 and 36.07 cm MAE at Aspen, Brighton and Heavenly. The same rows gave 12.54, 18.65 and 36.18 cm for the reference. Heavenly's ridge minus reference MAE ranged from −1.44 to +1.53 cm across the four validation winters. The full lasso fits kept four columns per resort, with three shared names. At the alpha selected in §3, refitting on the training side of each `winter_folds(TRAIN[resort])` split gave 4–7 nonzero coefficients in Aspen, 5–7 in Brighton and 4–6 in Heavenly.

Each sensitivity fit retunes ridge and compares it with a retuned main-input fit on the same dates when coverage differs. MAE is in centimetres. Each row uses the 2017–2020 validation block.

| Input check | Aspen | Brighton | Heavenly |
|---|---|---|---|
| Five-day weather delay, 725 dates each | 12.54 → 12.88 | 18.69 → 18.46 | 36.07 → 35.98 |
| Past-only gap fill, 725 dates each | 12.54 → 12.54 | 18.69 → 18.69 | 36.07 → 36.07 |
| Original SNOTEL inputs, matched dates | 12.34 → 12.37 (604) | 19.99 → 19.13 (683) | 37.98 → 37.95 (679) |
| Calendar and SNOTEL only, 725 dates each | 12.54 → 14.38 | 18.69 → 19.50 | 36.07 → 36.21 |

The initial lag used dates in the modelling table, which starts October 2 each winter and dropped 20 validation dates at each resort. The revised lookup uses the full daily calendar. The current water year's totals are zero if the last available date is in September.

For the originals check, the station inputs are `SNWD_nrcs_orig` and `WTEQ_nrcs_orig` in source inches. Depth in [−4, 0) is set to zero. We discard depth outside [−4, 400] and SWE outside [0, 100]. When same-day accepted depth is available, SWE of at least 1 inch that exceeds depth is discarded. Depth and SWE are checked against the median of their last seven accepted readings. Deviations above 40 and 15 inches respectively are dropped, with at least two accepted readings required and a reset after more than 30 days. This rule can accept a prolonged error after the reset. Both snow checks carry accepted readings forward for up to three days. The originals run rebuilds all nine retained SNOTEL predictors, including depth and SWE peaks, while evaluation targets and training climatology use the main NRCS series.

To reproduce the input tables from the cached requests defined in `src/sources.py`, run `uv run python scripts/package_ms3.py` from the repo root. Then run all cells of `notebooks/ms3.ipynb`. Section 4 gives the fit code, counts and scores. The 2021–2026 test winters are absent from the notebook data.

## 10. Aspen live forecast inputs (2026-12-06)

The six exact request URLs and response hashes are in [the raw manifest](../data/raw/MANIFEST.csv), in the
2026-12-06T19:00:01+00:00 rows (four `live_20261206_*` and two `daily_*_2026-10-01_2026-12-05`).
All six returned HTTP 200. AWDB's Dec 5 end-of-day SNWD/WTEQ (inches, QC flag V for both) were 16/3.2
at Kiln and 19/3.7 at Brumley. The fixed composite depth was 17.5 inches (44.45 cm). For both stations
and both pinned Open-Meteo products (Kiln elevation 2929 m, Brumley 3222 m), Oct 1 through Nov 29
was complete but every Nov 30 field was null. Nov 30 is the five-day-lag weather date for Dec 5.

Reproduce the Jan 4 forecast offline with
`SNOWPREDICT_OFFLINE=1 uv run python scripts/aspen_forecast.py 2026-12-06`.
The script used the MS3 calendar/SNOTEL-only ridge sensitivity fit rather than substituting weather from
a different model or issuing a forecast on an older snow observation. Its 2017–2020 Aspen validation MAE
was 14.38 cm on 725 rows. The point forecast was 67.79 cm, versus 66.71 cm for the training-only
seasonal average and 69.99 cm for the persistence-plus-seasonal-change reference. These are station
composite depths, not resort base depths or trail conditions.

## 11. Context for the 2017 validation winter (2026-12-08)

The MS4 notebook (§5) explains why most models lose to the reference in 2017. Resort-reported 2016–17 snowfall from OnTheSnow, read 2026-12-08:

| Resort | 2016–17 | Average listed | Page |
|---|---|---|---|
| Aspen Snowmass | 319 in | 280 in | https://www.onthesnow.com/colorado/aspen-snowmass/historical-snowfall |
| Brighton | 518 in | 394 in | https://www.onthesnow.com/utah/brighton-resort/historical-snowfall |
| Heavenly | 620 in | 249 in | https://www.onthesnow.com/california/heavenly-mountain-resort/historical-snowfall |

These are resort-reported figures (see §3 on why we do not use them as data), cited for context only. The SNOTEL composites agree on the ranking. Peak measured depth in 2017 was 124 cm at Aspen (training-winter median 116 cm; 6th of 17 winters to 2020), 234 cm at Brighton (median 183 cm; 4th of 23) and 371 cm at Heavenly (median 196 cm; 1st of 21). Computed from `data/processed/snotel_clean.parquet` with `modeltable.resort_snotel`, measured days only, maximum depth per winter.
