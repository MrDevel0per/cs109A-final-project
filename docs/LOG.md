# Work log

## 2026-11-09 — Session 1: data-source exploration
**Done**
- Read the original proposal, the Milestone 2 spec and the staff comments. Recorded the staff constraints in AGENTS.md.
- Probed the Open-Meteo archive API: compared models (best_match, era5, era5_land, era5_seamless, ecmwf_ifs, cerra), date coverage, the effect of the elevation parameter, and which variables are available.
- Probed the other Open-Meteo APIs (seasonal, historical-forecast, previous-runs, climate).
- Found NRCS SNOTEL as a ground-truth source. Inventoried stations near ski resorts and near Aspen, and counted the usable winters for each.
- First validation: Open-Meteo vs SNOTEL at Independence Pass.

**Learned** (details in DATA_SOURCES.md)
- `best_match` has a model switch in 2017, so we must pin models (D-002).
- Reanalysis snow depth ignores the elevation parameter.
- No historical 30-day forecast exists to benchmark against (D-004).
- SNOTEL has about 20 winters of snow depth and 40+ of SWE and temperature at Aspen-area stations. ERA5-Land snow depth tracks Independence Pass with r = 0.94 but runs about 21% low.

**Created:** AGENTS.md, CLAUDE.md (imports AGENTS.md), docs/DATA_SOURCES.md, docs/DECISIONS.md (D-001…D-004), docs/LOG.md.
Throwaway probe outputs were in the session scratchpad, not the repo. The queries needed to reproduce every finding are recorded in DATA_SOURCES.md.

**Next** (as of the end of session 1)
- Group decides D-003 and Q1–Q4.
- Write the fetch script/notebook section: Open-Meteo (pinned models) plus SNOTEL for the chosen sites, cached to data/raw/.

## 2026-11-09 — Session 2: decisions + lineage infrastructure
**User decisions this session**
- Target: leaning toward SNOTEL measured snow depth (SNWD) as ground truth, but "not sure" → D-005 (PROPOSED).
- Use as many winters as possible → D-006 (ACCEPTED).
- Separate models, maybe 3 resorts → D-007 (separate models accepted; resort choice proposed).
- Aspen treated as one resort → D-003 ACCEPTED. How to represent it → D-008 (open).
- Data lineage is crucial: track absolutely everything → D-011.
- Public GitHub repo MrDevel0per/cs109A-final-project, with collaborators mlehuray246 and nxt-txms → D-013.
- Use subagents where helpful.

**Done**
- `src/lineage.py`: cached, manifest-logged fetching. Raw bytes are stored unmodified; 429/5xx responses are logged but not cached.
- `src/sites.py`: ski-area reference points, 20 candidate SNOTEL stations, elements, and date range.
- uv environment (`pyproject.toml`, `uv.lock`, Python 3.12) → D-012.
- Investigated SNOTEL flags. Found that `returnSuspectData` defaults to false (a hidden filter), found the `origValue` field, and found the official flag definitions → D-009. NRCS normals are excluded → D-010.
- Corrected DATA_SOURCES: Open-Meteo has daily `snow_depth_mean`/`snow_depth_max`.
- Added the SNOTEL temperature-sensor bias caveat (Oyler et al. 2015).
- Created `docs/MS2_CHECKLIST.md`, which maps every MS2 requirement to its status.
- In progress: `notebooks/01_data_source_eda.ipynb`, which reproduces every session-1 probe as notebook code.

**Next** (as of the end of session 2)
- Finish notebook 01.
- Settle D-005, D-007 and D-008 with evidence from 01.
- Start notebook 02 (cleaning). See the checklist.

## 2026-11-10 — Session 3: EDA results, verification, cleaning, final site choices
**Done**
- **Notebook 01 executed in full** (81 requests, 157.5 MB raw). Findings in §7:
  - The `best_match` break is exact: 100 % ERA5-Land through 2016, 100 % IFS from 2017.
  - ERA5-Land depth r 0.85–0.96 vs SNOTEL, biased low by −4 % to −59 %.
  - SNOTEL date *t* lines up with Open-Meteo day *t*+1.
  - Palisades' usable SNWD starts in 2003, not 1998 (D-007 corrected).
- **Honest User-Agent** (D-014). The manifest now has a `user_agent` column, back-filled with the exact legacy UA. Raw data is committed to git (D-015).
- **Verification fork → notebook 01b + tests:**
  - Our AWDB parser matches the independent NRCS Report Generator CSV 100 % (PREC 99.73 %), with 0 unexplained mismatches.
  - SNWD dated *d* is the end-of-day-*d* reading. PREC resets each Oct 1.
  - Open-Meteo daily values are local-day aggregates when `timezone=auto` is set.
  - The temperature version of that check is pending (hourly rate limit).
  - Added `src/lineage_text.py`; `verify_raw` now scans all file types.
- **Cleaning fork → notebook 02 + `src/clean.py`:** 39 logged rules (D-016 to D-025). The first draft's two-sided linear interpolation was replaced by a **causal forward fill** (D-022), with a causality unit test. 32 tests pass.
- Offline mode (`SNOWPREDICT_OFFLINE=1`) for downstream notebooks.
- Commits: `7909c97` (scaffolding), `5d80831` (notebook 01 + raw data).

**User decisions this session**
- D-005 ACCEPTED: measured SNWD is the primary target.
- The user asked about estimating both depth and SWE, or a two-pass model with a quality score. That became D-026 (PROPOSED): depth = SWE / density, plus the ski-condition index as a secondary output.
- D-008 ACCEPTED: Aspen = Kiln + Brumley, 2004–2026 (the only complete Aspen-area stations).
- D-007 ACCEPTED: maritime slot = "the one with the best data" → Heavenly (27 winters, r 0.955). Final resorts: Aspen, Brighton, Heavenly.
- D-013 ACCEPTED: `Original Proposal/` stays out of the public repo.
- Group 37: Nat Toms, Owen Cruz-Abrams, Martha le Huray.

**Next**
- Open-Meteo feature fetch for the 3 resorts, then the modelling table.
- Group names in every notebook header; re-run 01b §3b; fresh-kernel run of all notebooks.
- Slides and the revised proposal. See MS2_CHECKLIST.md.

## 2026-11-10 — Session 3b: Open-Meteo feature download, robustness
- The feature download was blocked by Open-Meteo's **hourly** limit, which notebook 01's run had exhausted. Trimmed ERA5 to 10 variables (D-027) to cut the cost from about 7,300 to about 6,000 calls.
- Made collection disconnect- and crash-safe (D-028): atomic writes, network retries, an unattended prefetch that sleeps through rate limits, and a detached `nohup caffeinate` run. 37 tests pass.
- Check progress with `tail data/prefetch_features.log`. Restart (safe at any time) with `caffeinate -i nohup uv run python scripts/prefetch_features.py >> data/prefetch_features.log 2>&1 &`.
- **Download complete (2026-11-10 01:12Z).** After one hourly-limit wait (00:50→01:02Z) it fetched all 4 stations (Kiln, Brumley, Brighton, Heavenly) in about 10 minutes. Each station has 10,592 days (1997-07-01 to 2026-06-30) × 14 variables and 0 NaN cells. That is 48 raw chunk files, 4.0 MB. `verify_raw`: 133 files, 0 problems. 37 tests pass. My estimate of a spill past the daily reset was too pessimistic.
- Next: notebook 03 (modelling table, offline).
- **01b §3b done (after the quota reset).** Re-executed 01b with network access; only the 2 `aggcheck_*` requests were downloaded. Daily `temperature_2m_mean` = local-day (00–23 h) mean of hourly `temperature_2m`: max |diff| 0.071 °C, 100 % of 181 days within 0.1 °C, 85.6 % / 80.1 % within 0.05 °C. The UTC-day mean agrees on 4–5 % of days. The residual is a constant +0.02 °C precision bias, not a windowing issue. Updated the 01b builder (result cell + summary row), DATA_SOURCES §5 and MS2_CHECKLIST.

## 2026-11-10 — Session 4: notebook 03 (weather-input checks, modelling table, split, baselines)
**Done**
- Added `src/modeltable.py`, the single home for resort series, causal features, labels, climatology and the split. Its leakage guarantees are tested in `tests/test_modeltable.py` (truncation, future perturbation, label alignment, climatology poisoning, composite rules, causal QC). The suite now has 64 tests.
- Added `notebooks/03_modelling_table.ipynb` (89 cells, offline). Its sections:
  1. Lineage audit of the 48 feature chunks.
  2. Open-Meteo quality checks: grid cells; completeness and chunk seams; physical checks; distributions and extremes; consistency over time; agreement with SNOTEL; Kiln vs Brumley.
  3. The target and the Aspen composite.
  4. The feature catalogue, a leakage audit on real data, and the upstream look-ahead table.
  5. Labels and row accounting.
  6. The split, with the random-vs-grouped CV demonstration.
  7. Baselines, with the leak and half-width checks.
  8. EDA on training winters, collinearity and scale.
  9. Robustness inputs.
  10. Outputs.
  11. Decisions D-029 to D-037.
- Outputs:
  - `data/processed/model_table.parquet`: 14,319 × 61, 2.0 MB.
  - `model_table_columns.csv` and `baseline_scores.csv`.
  - 9 slide PNGs in `figures/`.
- Test MAE (cm) to beat, using persistence + climatological change: Aspen 11.3, Brighton 23.3, Heavenly 31.5. Climatology and persistence each win at some resorts and lose at others.

**Learned**
- Open-Meteo `snowfall_sum` and `precipitation_sum` are not mutually consistent (D-030).
- The default `cell_selection=land` picks an elevation-matched cell, 1.5–13 km from each station (D-036).
- ERA5 sees only 61 % of Brighton's gauge precipitation.
- Aspen's SNOTEL − ERA5 temperature drifts about −1 °C after ~2013.
- The test winters include the record 2023 and the shallowest-on-record 2026, at Aspen and Brighton.
- A random split flatters the error by 15–24 %.
- Raw NRCS originals are full of multi-day glitches, so they need causal QC (D-037).
- I wrote about ten statements in the notebook before seeing the outputs, and the outputs contradicted them. All are corrected. Always check the prose against the executed outputs.

**Independent audit:** a separate agent reviewed the leakage logic. No result-changing leak was found. Six fixes were applied; see DECISIONS, "Independent audit of notebook 03".

**Next**
- Group review of D-029 to D-037.
- Slides and the revised proposal.
- Fresh-kernel run of all notebooks; decide whether to submit four notebooks or one combined notebook.
- Milestone 3: ridge/lasso and random forest with winter-grouped CV; robustness runs (D-024/D-037 originals, D-034 lagged weather).

## 2026-11-09 ET — Whole-project code and requirements audit

**Done**
- Audited all source modules, prefetch script, tests, all four notebooks, processed tables/dictionaries, requirements and supporting documentation.
- Existing tests: 64 passed. Raw integrity: 135 cached files, 0 problems. All four notebooks passed fresh-kernel execution offline in a temporary
  project; all six processed files regenerated byte for byte. Original numerical artifacts were not overwritten.
- Wrote `docs/CODE_AUDIT.md`, with prioritized findings, a requirement-by-requirement verdict, and scope recommendations.
- Recorded reproducible local queries and current counts in DATA_SOURCES §8; added D-038 to D-041 as PROPOSED only.
- Fixed notebook 01b's TODO group header and the README's stale resort list; updated the checklist to reflect missing artifacts, completed reruns,
  incomplete robustness experiments and open leakage issues. No numerical source code, raw data, split, tables or figures changed.

**Learned**
- Gap filling uses future missingness to decide eligibility, so its past-only fill values do not make the transformation causal.
- Test winters 2021–2026 have already been explored and scored. Proper baselines do exclude them when fitting, but they are not an unseen holdout.
- The originals robustness plan replaces only three depth columns and leaves other revised SNOTEL feature paths available; no final robustness model run exists yet.
- Complete-case eligibility loses every Aspen winter-2021 row. Omitting two station precipitation predictors would recover 230 Aspen rows across splits,
  with no extra imputer or external data. All 181 winter-2021 rows would return.
- Slides and revised proposal PDFs are missing; the specification's earlier presentation-time deadline also applies.

**Next**
- Finish the ordered submission notebook and both PDFs; confirm presentation arrangements, speaking roles and Canvas upload responsibility.
- Group review of D-038 to D-041, then implement causal inputs, explicit robustness coverage and a frozen evaluation procedure.
- Keep the ridge/random forest experiment compact; defer density reconstruction. Compare models and baselines on identical resort/date keys.

## 2026-11-09 ET — Milestone scope clarification and repository publication

- Clarified CODE_AUDIT and MS2_CHECKLIST: trained models, tuning and robustness model runs are Milestone 3 work, not Milestone 2 requirements.
- Milestone 2 submission work is the ordered data/cleaning notebook and revised question, slides PDF, and 1–2-page revised proposal PDF.
- User requested committing and pushing all outstanding project changes. Publication includes the audit, evidence/decision/work logs, checklist,
  README correction and notebook 01b group header; numerical code and data are unchanged.

## 2026-11-10 — Simplification: one notebook (D-042)
**Done**
- Merged notebooks 01, 01b, 02 and 03 into `notebooks/snowpredict.ipynb`, ordered as the Milestone 2 spec asks (get → understand → clean → modelling table → revised question). It runs offline in ~10 s and asserts raw-data integrity (`verify_raw`).
- src: removed `lineage_text.py` and the manifest migration; `features.py` → `sources.py` (all request definitions); removed the partial `rob_*` robustness inputs; feature dictionary now in `modeltable.FEATURE_DOCS`. Tests updated (59 pass).
- Baselines are now scored on validation winters only (D-039). The old `figures/03_*.png` were replaced by the notebook's new figures.
- Kept the random-split demonstration in §4.4 (Owen): a random split flatters the same ridge model by 15–24 %.
- Two independent adversarial reviews (code; notebook). No data or leakage defects found. Fixed: St. Anton best_match direction (warmer, not colder) and the boundary it hits (train/validation, 2017); "almost every gap is S" → about two-thirds; target-shape claim (only Heavenly is right-skewed); leakage-table caveat on gap selection; disclosed that cleaning thresholds used all winters (D-039); added training-winter feature ranges, the clean-table dictionary, an Open-Meteo column table; wrong D-021 citation → D-031; per-feature units and a safer placeholder substitution in `FEATURE_DOCS`; D-037 marked superseded.

**Learned**
- Verified against a snapshot of `data/processed/`: clean table byte-identical, modelling table identical apart from the dropped columns, all 40 cleaning counts identical.
- At Aspen the `best_match` switch moves temperature by about 1 °C, not "several °C" (that was St. Anton). The notebook now says so.

**Next**
- D-042 accepted by Owen. Group review of D-029 to D-041. Slides and revised proposal PDFs. Older docs cite "notebook 0x §y", which refers to commit `eca1c57`.


## 2026-11-13 — Notebook: one-sentence reasons for group-steered choices
**Done**
- Added a short "why" to `notebooks/snowpredict.ipynb` markdown wherever a choice was ours rather than forced by the data:
  US West / Aspen anchor (D-003), raw data in git (D-015), resumable prefetch (D-028), every good winter (D-006),
  one model per resort and Heavenly for the best record (D-007), the fixed Kiln + Brumley pair from 2004 (D-008),
  target-date anchoring (D-029), keeping the random-split demo (D-042), one notebook (D-042), and depth over the index (D-005, D-026).
- Markdown only; no code or outputs changed. The notebook re-executes offline without error.
- Second pass: reasons for every implemented decision that lacked one in the notebook: D-014 (User-Agent), D-016 (flag policy),
  D-027 (dropped variables), D-036 (grid cells), D-043 (MAE, 30-day horizon), D-031 (Aspen weather, strict windows),
  D-034 (5-day reanalysis latency caveat), D-044 (complete case), D-032 (split boundaries), D-035 (±7-day pooling).
- Trimmed repetition: the duplicate SNOTEL summary table in §2.1 (same numbers as the reshaped table), the doubled
  "class imbalance" line in §3.8, and the random-split argument in §4.4 that the demonstration below already makes.
  Re-executed offline: `data/processed/` and `figures/` unchanged.

**Next**
- Group read-through of the new sentences before submission.

## 2026-12-04 — Milestone 3 kickoff
**Done**
- Saved the Milestone 3 spec to `Milestone 3/Milestone 3.md` (git-ignored, like `Original Proposal/`, D-013). Due Sat 2026-12-05, 9:59 pm ET.
- Copied the `human-voice` writing-check skill into `.claude/skills/` (local only; `.claude/` is git-ignored) to check slide and notebook prose.
- Moved the MS2 deck to `Milestone 2/SnowPredict_MS2.pptx` (it had been dropped in the MS3 folder); `Milestone 2/` is git-ignored.
- Gap review against the spec: data, cleaning, modelling table, split and the three reference baselines are done (MS2). Missing: EDA on the
  cleaned table, a trained baseline model (ridge, per resort) with validation results, a pipeline description, slides PDF, MS3 checklist.

- Decisions D-045 to D-050 with Owen. New `src/baseline.py` (reference forecast, `fit_predict`, whole-winter CV, scores, weather lag),
  `tests/test_baseline.py` (3 tests; a deliberate leak of test-winter depths into climatology makes the leakage test fail),
  `notebooks/ms3.ipynb` (runs offline in ~15 s), `data/processed/ms3_validation_scores.csv`, `figures/ms3_*.png`, `docs/MS3_CHECKLIST.md`.

**Learned**
- RidgeCV's default (leave-one-out) tuning picked small alphas and scored 20.4 cm at Aspen against the reference's 12.5. Tuned on whole
  winters it picks alpha in the thousands and ties the reference. Another instance of D-033.
- Individual feature correlations with the reference's error stay under 0.3 in magnitude. Recent snowfall is associated with overprediction. The full lasso fits keep four features at each resort, with three shared names.
- Dropping the gauge totals brings back Aspen validation rows (676 → 725), not only test rows as first thought.
- Heavenly's 2017 peak (371 cm) is the deepest since 2000; 2019 reached 295 cm. All forecasts there are too shallow on validation.

**Next**
- Independent review of the notebook and module; Owen runs a Codex review. Slides. Random forest (D-050).

## 2026-12-04 — Milestone 3 notebook review

- Ran every MS3 code cell in a fresh IPython session in a scratch copy. The scores CSV and seven figures matched byte for byte. All 62 tests passed, and the raw verifier found zero problems in 135 files. Checked the rendered notebook's contents links, ran `human-voice` on the rendered prose and read the captions against their outputs.
- Reproduced the gap-selection look-ahead from audit A-02. The current notebook should call the experiment a retrospective hindcast and disclose the earlier exploratory test access from D-039.
- Recreated the weather lag on the full daily calendar, compared ridge fits with and without weather, and checked lasso feature selection across folds. The results and reproduction commands are in `DATA_SOURCES.md` §9. The reported ridge and reference MAEs are close, while lasso's selected columns vary across folds.
- The notebook, analysis code and saved outputs are unchanged. Before submission, correct the availability and validation claims, revise the monthly-error caption and reconcile D-024 with the pending NRCS-originals run.

## 2026-12-04 — Standalone MS3 notebook

- Embedded the cleaned development data, alternative feature tables and fit routines in `ms3.ipynb`. Kept the four plots that support the model or explain its performance. Tests, packaging and input preparation stay in the repo.
- Reused fold climatologies across models and alphas, selected documented predictors and checked MS2 reference parity outside the notebook. The standalone run reproduced the primary validation scores.
- Scored the full-calendar weather lag, the past-only gap fill and the original station inputs on matched dates. The past-only fill leaves MAE unchanged to two decimals. Original readings lose 42–121 validation dates per resort. See `DATA_SOURCES.md` §9.

## 2026-12-04 — MS3 chart polish

- Styled the four notebook plots and their PNG exports. The ridge plot now shows MAE improvement over the seasonal reference on the same folds. The tables use aligned numbers and consistent headers.
- Reran the standalone notebook and checked the plots and score export.

## 2026-12-04 — Milestone 3 slide deck (draft)

- `scripts/ms3_slide_data.py` runs every code cell of `notebooks/ms3.ipynb` headlessly and saves the plotted numbers to `data/processed/ms3_slide_data.pkl` (git-ignored). `scripts/build_ms3_slides.py` redraws the charts in the deck's style (`figures/slides/`) and writes `Milestone 3/SnowPredict_MS3.pptx` and `.pdf`. Every number on a slide and in the speaker notes is read from that pickle, so it traces to the notebook. Checked against `ms3_validation_scores.csv` before building.
- 16 slides in the order the MS3 spec suggests: recap, EDA (3), reference, decisions D-046 and D-047, baseline, tuning, results, misses by month and by winter, input checks, pipeline, next steps and TF questions. Speaker notes come to about 1,340 words, roughly 9 minutes.
- Design moved away from the MS2 dark template: warm off-white page, Georgia titles, Helvetica Neue text, rules instead of cards. Resort colours (Aspen `#2964A0`, Brighton `#B8671E`, Heavenly `#118C72`) pass the dataviz palette validator on the page colour. One accent (`#B42A45`) marks ridge on error throughout.
- Homebrew LibreOffice finds fonts through fontconfig and silently swapped in Linux Libertine. The build points fontconfig at the macOS font folders; the PDF now embeds Georgia and Helvetica Neue.
- Slide 2's speaker notes disclose the earlier exploratory test access (D-039).

**Next**
- Group rewrites slide text, fills in owners on slide 16, splits the speaking parts.

## 2026-12-05 — Slide scripts made local-only

- Removed `scripts/ms3_slide_data.py` and `scripts/build_ms3_slides.py` from the repo at the user's request. Both stay on the local machine and are now git-ignored, like the deck they build. `figures/slides/` stays in the repo.

## 2026-12-06 — Aspen 30-day forecast

- Fetched and logged current-winter NRCS and Open-Meteo inputs for Kiln and Brumley. Dec 5 snow was
  available at both, but the Nov 30 weather required by the tested five-day-lag fit was not yet published.
- Refit the existing MS3 SNOTEL/calendar sensitivity model on training winters only and issued the 30-day
  Jan 4 forecast. Added a rerunnable script and documented the coverage and forecast in DATA_SOURCES §10.
  The held-out test winters were not scored or used to fit the model.
- For a future run, check the reanalysis coverage again before using the five-day-lag fit.

## 2026-12-08 — Milestone 4 main notebook (first pass)

- Saved the MS4 spec to `Milestone 4/Milestone 4.md` (git-ignored, D-013) and started `docs/MS4_CHECKLIST.md`. The MS3 deck the group presented is in `Milestone 3/` (git-ignored).
- New `cs1090a_ms4_main_group37.ipynb` at the repo root, written in the style of the course section notebooks (sec04 cross-validation loop, sec05 ridge/lasso pipelines, `sns.set_theme`). It starts from `data/processed/`, refits the MS3 ridge baseline, tunes ridge, lasso and a 500-tree random forest on five folds of whole training winters (climatology refit in each fold, D-047), chooses per resort on validation MAE (D-050), and has a §7 that refits on winters through 2020 and scores 2021–2026. `requirements.txt` is exported from `uv.lock`.
- Ran §1–§6 only. §7 was checked by running it with the validation winters standing in for test rows, with outputs and figures discarded. The real test winters have not been scored.

**Learned**
- Validation MAE reproduces the MS3 deck exactly (ridge 12.54 / 18.69 / 36.07 cm; lasso 12.29 / 18.76 / 36.31 cm).
- The random forest is best in whole-winter CV at all three resorts (gain over the reference 0.5–0.8 cm, shallow trees at Brighton and Heavenly), but 0.9–1.1 cm worse than the reference on the validation winters.
- The validation rule chooses lasso at Aspen and ridge at Brighton and Heavenly. Brighton's ridge is 0.04 cm worse than the reference. No model beats the reference in all four validation winters.
- Run time is about 3 minutes, nearly all of it forest tuning.

**Next**
- Group edits the notebook; decide whether the reference can be the chosen forecast where no model beats it, and the snow-input policy (D-052). Then freeze and run all once, which scores the test winters.
- Rewrote the predictor definitions in `src/modeltable.py::FEATURE_DOCS` in plain words, one row per predictor (e.g. separate rows for daily high, low and mean temperature). Updated the 51 feature rows of `data/processed/model_table_columns.csv` to match; no data changed. The MS4 notebook prints these definitions under the importance plot and beside the coefficients.

## 2026-12-08 — Test winters scored (D-053)

- Froze the protocol (D-053: D-050 choice rule, NRCS-edited snow inputs) and ran the MS4 notebook top to bottom once, in 212 s, without errors. This is the one scoring of 2021–2026.
- Test MAE, final model vs. reference: Aspen 10.81 vs. 11.30 cm, Brighton 22.63 vs. 23.25, Heavenly 31.30 vs. 31.52. Climatology: 14.05 / 36.53 / 50.96. The final model beats the reference in 5 of 6 test winters at Aspen and 4 of 6 at Brighton and Heavenly, and loses in 2026 at all three. At Aspen the MS3 ridge (10.74) did slightly better than the chosen lasso.
- Saved `data/processed/ms4_{cv_results,validation_scores,test_scores}.csv` and `figures/ms4_*.png`. Wrote the §7 interpretations from these outputs.
