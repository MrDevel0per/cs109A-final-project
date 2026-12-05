"""Leakage tests for src/baseline.py (offline, synthetic data).

A forecast for a row must not depend on that row's target, nor on any snow depth from the winters it is scored on.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import Ridge

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import baseline as bl  # noqa: E402
import modeltable as mt  # noqa: E402
from test_modeltable import synthetic_daily  # noqa: E402


def synthetic_table():
    d = synthetic_daily(start="1999-07-01", end="2004-06-30")
    t = mt.model_table(d, "X", 2000, 2004).reset_index().rename(columns={"date": "issue_date"})
    t = t[t.y_measured].dropna(subset=bl.feature_columns(t)).reset_index(drop=True)
    return d, t


def forecasts(d, t, target):
    train, test = t[t.winter <= 2002], t[t.winter > 2002]
    return bl.fit_predict(Ridge(1.0), train, test, d, bl.feature_columns(t), target)


def test_forecast_ignores_test_targets_and_test_winter_depths():
    d, t = synthetic_table()
    for target in ["error", "depth"]:
        before = forecasts(d, t, target)
        t2, d2 = t.copy(), d.copy()
        t2.loc[t2.winter > 2002, "y"] = 1e4
        d2.loc["2002-10-01":, "snwd"] = 1e4                # every later depth; features are taken from t, not d
        assert np.allclose(before, forecasts(d2, t2, target))


def test_reference_is_depth_plus_climatological_change_floored_at_zero():
    rows = pd.DataFrame({"snwd_t": [50.0, 5.0], "dowy": [10, 10], "target_dowy": [40, 40]})
    clim = pd.Series([100.0] * 41)
    clim[40] = 80.0                                      # the usual change from day 10 to day 40 is −20 cm
    assert list(bl.reference(rows, clim)) == [30.0, 0.0]


def test_lag_weather_shifts_only_weather_features():
    daily, _ = synthetic_table()
    t = mt.model_table(daily, "X", 2000, 2004).reset_index().rename(columns={"date": "issue_date"})
    calendar = mt.build_features(daily)
    lagged = bl.lag_weather(t, calendar, 5)
    weather = bl.weather_columns(bl.feature_columns(t))
    assert "snowfall_sum_7" in weather and "snwd_t" not in weather
    np.testing.assert_allclose(lagged.tmean_t, calendar.loc[t.issue_date - pd.Timedelta(days=5), "tmean_t"])
    pd.testing.assert_frame_equal(t.drop(columns=weather), lagged.drop(columns=weather))
    first_day = t.index[t.issue_date.eq("2000-10-02")][0]
    assert lagged.loc[first_day, "tmean_t"] == calendar.loc["2000-09-27", "tmean_t"]
    assert (lagged.loc[first_day, bl.WEATHER_TOTALS] == 0).all()
    next_week = t.index[t.issue_date.eq("2000-10-07")][0]
    assert lagged.loc[next_week, "snowfall_wy"] == calendar.loc["2000-10-02", "snowfall_wy"]
    with pytest.raises(ValueError, match="nonnegative"):
        bl.lag_weather(t, calendar, -1)


def test_uses_documented_predictors_only():
    _, t = synthetic_table()
    assert len(bl.feature_columns(t)) == 48
    assert bl.feature_columns(t.assign(future_depth=t.y)) == bl.feature_columns(t)
    assert not set(["target_dowy", *bl.DROPPED]) & set(bl.feature_columns(t))


def test_winter_cv_matches_individual_fits_and_reference():
    daily, rows = synthetic_table()
    features = bl.feature_columns(rows)
    models = {"ridge": (Ridge(), "alpha", [0.1, 10], "error")}
    curves, ref_mae = bl.winter_cv(models, rows, daily, features)
    fold_mae, fold_ref_mae = [], []
    for fit, evaluation in bl.winter_folds(rows):
        train, val = rows.iloc[fit], rows.iloc[evaluation]
        assert set(train.winter).isdisjoint(val.winter)
        clim = mt.climatology(daily, train.winter.unique())
        fold_ref_mae.append(bl.mae(val.y, bl.reference(val, clim)))
        fold_mae.append([bl.mae(val.y, bl.fit_predict(Ridge(alpha), train, val, daily, features))
                         for alpha in models["ridge"][2]])
    np.testing.assert_allclose(curves["ridge"], np.mean(fold_mae, axis=0))
    assert ref_mae == pytest.approx(np.mean(fold_ref_mae))


def test_saved_ms3_references_match_ms2_coverage_and_mae():
    data = Path(__file__).resolve().parents[1] / "data/processed"
    expected = pd.read_csv(data / "baseline_scores.csv").set_index(["resort", "baseline"])[["n", "MAE"]]
    scores = pd.read_csv(data / "ms3_validation_scores.csv").rename(columns={"forecast": "baseline"})
    references = scores[scores.baseline.isin(["climatology", "persistence", "persistence + clim. change"])]
    actual = references.set_index(["resort", "baseline"])[["n", "MAE"]]
    pd.testing.assert_frame_equal(actual.sort_index(), expected.sort_index())
