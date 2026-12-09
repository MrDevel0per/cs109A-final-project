"""Run Aspen's MS3 five-day-weather-lag ridge with the latest completed snow day."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import baseline as bl
import clean
from lineage import open_meteo
import modeltable as mt
import parse
import sites
import sources


def main(as_of: date):
    stations = sites.RESORTS["Aspen"]["stations"]
    start = date(as_of.year - (as_of.month < 10), 10, 1)
    end = as_of - timedelta(days=1)
    weather_end = end - timedelta(days=5)
    metadata = pd.DataFrame(sources.station_metadata()).set_index("stationTriplet")

    def pull(station, model):
        if model == "snow":
            return sources.snotel_daily(station, (str(start), str(end)), retries=1)
        loc = metadata.loc[station]
        query = sources.station_request(loc.latitude, loc.longitude, loc.elevation * 0.3048,
                                        model, str(start), str(weather_end))
        name = f"live_{as_of:%Y%m%d}_{model}_{station.replace(':', '_')}"
        return parse.open_meteo_daily(open_meteo(query, name, retries=1)).add_prefix(f"{model}__")

    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {(s, m): pool.submit(pull, s, m) for s in stations for m in ("snow", *sources.MODEL_VARS)}
    inputs = {}
    for key, job in jobs.items():
        try:
            inputs[key] = job.result()
        except Exception as err:
            print(f"{key}: {err}", file=sys.stderr)

    snow = clean.long_to_wide(pd.concat([inputs[s, "snow"] for s in stations]), ["SNWD", "WTEQ"])
    snow = clean.complete_calendar(snow).reset_index()
    snow["SNWD_cm"] = snow.SNWD.where(snow.SNWD.between(-4, 400)).clip(lower=0) * clean.IN_TO_CM
    snow["WTEQ_cm"] = snow.WTEQ.where(snow.WTEQ.between(0, 100)).mask(
        (snow.WTEQ >= 1) & (snow.WTEQ > snow.SNWD.clip(lower=0))) * clean.IN_TO_CM
    snow["PRCP_mm"] = np.nan  # Not used in MS3 regressions.
    snow["SNWD_imputed"] = snow["WTEQ_imputed"] = False
    print(snow.groupby("station").tail(2)[["station", "date", "SNWD", "WTEQ", "SNWD_nrcs_qc",
                                          "WTEQ_nrcs_qc"]].to_string(index=False))
    composite = mt.resort_snotel(clean.station_inputs(snow), stations)
    members = [pd.concat([inputs[s, m] for m in sources.MODEL_VARS], axis=1) for s in stations] if all(
        (s, m) in inputs for s in stations for m in sources.MODEL_VARS) else []
    calendar = pd.date_range(start, end, name="date")
    # Require both stations for every used weather input. Never silently average one station.
    combined = mt.resort_weather(members).where(pd.concat(members).notna().groupby(level=0).all()
        .rename(columns={key: value[0] for key, value in mt.OM_RENAME.items()})) if members else pd.DataFrame(
            np.nan, index=calendar, columns=[v[0] for v in mt.OM_RENAME.values()])
    # Cumulative weather totals require a complete October-to-issue-lag calendar.
    wx = combined.reindex(calendar)
    last_weather = wx.notna().all(axis=1).cummin()
    daily = mt.build_features(composite.reindex(calendar).join(wx))
    candidates = daily.loc[composite.snwd_measured.reindex(calendar, fill_value=False)].copy()
    candidates["issue_date"] = candidates.index
    lagged = bl.lag_weather(candidates, daily, 5)

    # Decode only the Aspen-use development inputs from the standalone notebook. No test scoring.
    notebook = json.loads((ROOT / "notebooks/ms3.ipynb").read_text())
    cell = next(c for c in notebook["cells"] if c["id"] == "ms3-inputs")
    from base64 import b64decode
    from io import BytesIO
    ns = {"pd": pd, "b64decode": b64decode, "BytesIO": BytesIO}
    lines = "".join(cell["source"]).splitlines()
    exec("\n".join(line for line in lines if line.split(" = ")[0] in {
        "FEATS", "WEATHER_FEATS", "T", "MEASUREMENTS", "LAGGED"}), ns)
    features, wx_features = ns["FEATS"], ns["WEATHER_FEATS"]
    rows = ns["T"].query("resort == 'Aspen' and y_measured").dropna(subset=features).copy()
    hist = ns["MEASUREMENTS"].query("resort == 'Aspen'").set_index("date")
    has_weather = lagged.index - pd.Timedelta(days=5)
    usable = lagged.loc[last_weather.reindex(has_weather, fill_value=False).to_numpy()].dropna(subset=features)
    if not usable.empty and usable.index[-1] == candidates.index[-1]:
        rows[wx_features] = ns["LAGGED"].loc[rows.index, wx_features]
        operational = usable.tail(1)
        mode = "MS3 ridge on reference error, five-day weather lag"
    else:
        features = [f for f in features if f not in wx_features]
        operational = candidates.dropna(subset=features).tail(1)
        mode = "MS3 ridge on reference error, SNOTEL and calendar only"
    if operational.empty:
        raise RuntimeError("No complete issue row with measured composite depth.")
    train = rows[rows.split.eq("train")].dropna(subset=features)
    val = rows[rows.split.eq("val")].dropna(subset=features)
    ridge = make_pipeline(StandardScaler(), Ridge())
    curves, _ = bl.winter_cv({"ridge": (ridge, "ridge__alpha", np.logspace(-1, 5, 25), "error")},
                             train, hist, features)
    alpha = float(curves["ridge"].idxmin())
    ridge.set_params(ridge__alpha=alpha)
    clim = mt.climatology(hist, train.winter.unique())
    validation = bl.fit_predict(ridge, train, val, hist, features, clim=clim)
    issue = operational.index[0]
    target = issue + pd.Timedelta(days=mt.HORIZON)
    forecast = float(np.clip(bl.reference(operational, clim) + ridge.predict(operational[features]), 0, None)[0])
    print(json.dumps(dict(model=mode, issue=str(issue.date()), target=str(target.date()),
        weather_through=str((issue - pd.Timedelta(days=5)).date()) if len(features) == len(ns["FEATS"]) else None,
        alpha=alpha, train_rows=len(train), validation_rows=len(val), measured_cm=float(operational.snwd_t.iloc[0]),
        reference_cm=float(bl.reference(operational, clim)[0]), forecast_cm=forecast,
        normal_cm=float(clim.loc[operational.target_dowy.iloc[0]]),
        validation_mae_cm=bl.mae(val.y, validation)), indent=2))


if __name__ == "__main__":
    main(date.fromisoformat(sys.argv[1]))
