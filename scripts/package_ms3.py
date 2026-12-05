"""Refresh the embedded development data and fit routines in notebooks/ms3.ipynb."""
from __future__ import annotations

import ast
import base64
import io
import os
from pathlib import Path
import sys

import nbformat
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import baseline as bl
import clean
import modeltable as mt
import sites
import sources

NOTEBOOK = ROOT / "notebooks" / "ms3.ipynb"
FIRST_DAY = "1997-07-01"
LAST_DAY = f"{mt.SPLIT_BOUNDS['val'][1]}-06-30"


def source_blocks(module, names):
    source = (ROOT / "src" / f"{module}.py").read_text()
    functions = {node.name: node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}
    return "\n\n\n".join(ast.get_source_segment(source, functions[name]) for name in names)


def embedded_methods():
    return "\n\n\n".join([
        source_blocks("parse", ["winter_of"]),
        source_blocks("modeltable", ["water_year_start", "day_of_water_year", "climatology"])
        .replace("parse.winter_of", "winter_of"),
        source_blocks("baseline", ["reference", "_fit_with_offset", "fit_predict", "mae", "winter_folds",
                                   "winter_cv", "scores"]).replace("mt.climatology", "climatology"),
    ])


def encode_table(table):
    buffer = io.BytesIO()
    table.to_parquet(buffer, compression="zstd")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def development_data():
    table = pd.read_parquet(ROOT / "data/processed/model_table.parquet")
    table = table[table.split.isin(["train", "val"])].reset_index(drop=True)
    snow = pd.read_parquet(ROOT / "data/processed/snotel_clean.parquet")
    station_ids = [station for config in sites.RESORTS.values() for station in config["stations"]]
    snow = snow.loc[snow.station.isin(station_ids) & snow.date.between(FIRST_DAY, LAST_DAY)]
    metadata = pd.DataFrame(sources.station_metadata()).set_index("stationTriplet")

    features = bl.feature_columns(table)
    docs = mt.feature_dictionary(features)
    weather_features = bl.weather_columns(features)
    snow_features = docs.loc[docs.source.eq("SNOTEL"), "column"].tolist()
    daily, delayed, past_only, originals = {}, [], [], []
    past_snow = clean.station_inputs(snow)
    original_snow = clean.station_inputs(snow, originals=True)
    for resort, config in sites.RESORTS.items():
        stations = config["stations"]
        rows = table[table.resort.eq(resort)]
        members = []
        for station in stations:
            location = metadata.loc[station]
            frame = sources.fetch_station(station, location.latitude, location.longitude,
                                          location.elevation * 0.3048)
            members.append(frame.loc[FIRST_DAY:LAST_DAY])
        weather = mt.resort_weather(members)
        daily[resort] = mt.resort_snotel(snow, stations)
        calendar = mt.build_features(weather.join(daily[resort]))
        pd.testing.assert_frame_equal(calendar.loc[rows.issue_date, weather_features].reset_index(drop=True),
                                      rows[weather_features].reset_index(drop=True))
        delayed.append(bl.lag_weather(rows, calendar, 5)[weather_features])
        for station_rows, output in [(past_snow, past_only), (original_snow, originals)]:
            resort_snow = mt.resort_snotel(station_rows, stations)
            rebuilt = mt.build_features(weather.join(resort_snow)).loc[rows.issue_date, snow_features]
            output.append(rebuilt.set_index(rows.index))

    measurements = pd.concat(daily, names=["resort", "date"])[["snwd", "snwd_measured"]].reset_index()
    variants = {"LAGGED": pd.concat(delayed), "PAST_ONLY": pd.concat(past_only), "ORIGINAL": pd.concat(originals)}
    return features, weather_features, {"T": table, "MEASUREMENTS": measurements, **variants}


def main():
    os.environ["SNOWPREDICT_OFFLINE"] = "1"
    features, weather, tables = development_data()
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    inputs = [f"FEATS = {features!r}", f"WEATHER_FEATS = {weather!r}"]
    inputs.extend(f'{name} = pd.read_parquet(BytesIO(b64decode("{encode_table(table)}")))'
                  for name, table in tables.items())
    updates = {"ms3-methods": embedded_methods(), "ms3-inputs": "\n".join(inputs)}
    for cell in notebook.cells:
        if cell.id in updates:
            cell.source = updates[cell.id]
            cell.outputs = []
            cell.execution_count = None
    nbformat.write(notebook, NOTEBOOK)


if __name__ == "__main__":
    main()
