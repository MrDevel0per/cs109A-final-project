# SnowPredict

**Can machine learning predict ski-resort snow depth 30 days ahead more accurately than historical averages for
the same time of year?** CS1090A final project.

- **Weather inputs:** [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)
  (ERA5 / ERA5-Land reanalysis; model pinned, see `docs/DECISIONS.md` D-002).
- **Ground truth:** measured snow depth from [NRCS SNOTEL](https://www.nrcs.usda.gov/resources/data-and-reports/snow-and-climate-monitoring-predictive-tools)
  stations on or near the resorts, via the [AWDB REST API](https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html).
- **Resorts:** Aspen CO (fixed Kiln + Brumley composite), Brighton UT, and Heavenly CA (Sierra, lee side of Tahoe).
- **Evaluation:** models are trained on earlier winters and tested on later ones. The climatology baseline is computed from the training winters only.

## Run it

```bash
uv sync                               # Python 3.12 environment from pyproject.toml / uv.lock
uv run jupyter lab                    # open notebooks/snowpredict.ipynb
uv run pytest -q                     # offline unit tests
uv run python src/verify_raw.py       # check data/raw is byte-identical to what was downloaded
```

The notebook reads cached raw data from `data/raw/` and runs offline by default (`SNOWPREDICT_OFFLINE=1`);
set it to `0` to download any missing file. It runs top to bottom in about 10 seconds.
The target is station-measured depth near each resort; it does not measure groomed piste conditions or skiing quality.

`notebooks/ms3.ipynb` runs on its own with the Python packages listed in its first section. It embeds the cleaned development data. To refresh those inputs from the repo's offline cache, run `uv run python scripts/package_ms3.py` and then run all cells in the notebook.

## Data lineage

Every external request goes through `src/lineage.py`, which:
- stores the response body unmodified in `data/raw/`,
- logs the URL, time, size, SHA-256, HTTP status and User-Agent in `data/raw/MANIFEST.csv`,
- identifies itself with an honest User-Agent that points back to this repo.

## Where things are documented

| File | What's in it |
|---|---|
| `docs/DECISIONS.md` | every project decision: options, rationale, evidence, status |
| `docs/DATA_SOURCES.md` | what each API provides, quirks we found, and reproducible queries |
| `docs/MS2_CHECKLIST.md` | Milestone 2 requirements, where each is met, and its status |
| `docs/LOG.md` | dated work log |
| `docs/CODE_AUDIT.md` | correctness audit, requirement gaps, and recommended simplifications |
| `AGENTS.md` | working rules for humans and AI assistants in this repo |
| `notebooks/snowpredict.ipynb` | the Milestone 2 notebook: getting, understanding and cleaning the data, the modelling table, the revised question |
| `cs1090a_ms4_main_group37.ipynb` | the Milestone 4 main notebook: tunes, validates and tests the final models from `data/processed/`; dependencies in `requirements.txt` |
| `notebooks/ms3.ipynb` | the Milestone 3 notebook: EDA of the modelling table, the ridge baseline, validation results, the modelling pipeline (D-045) |

Docs written before 2026-11-10 cite "notebook 01 / 01b / 02 / 03"; those exploratory notebooks were merged into
`snowpredict.ipynb` (D-042) and remain available at commit `eca1c57` (`git show eca1c57:notebooks/<name>.ipynb`).
