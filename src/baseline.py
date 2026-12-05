"""Reference forecast, whole-winter tuning and MS3 sensitivity checks."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import r2_score
from sklearn.model_selection import GroupKFold

import modeltable as mt

DROPPED = ["prcp_sum_7", "prcp_sum_30"]
WEATHER_TOTALS = ["snowfall_wy", "precip_wy", "pdd_wy"]


def feature_columns(table: pd.DataFrame) -> list[str]:
    documented = mt.feature_dictionary(table.columns, strict=False)
    return documented.loc[~documented.column.isin(["target_dowy", *DROPPED]), "column"].tolist()


def reference(rows: pd.DataFrame, clim: pd.Series) -> np.ndarray:
    """Today's depth plus the climatological change, floored at zero."""
    change = clim.reindex(rows.target_dowy).to_numpy() - clim.reindex(rows.dowy).to_numpy()
    return np.clip(rows.snwd_t.to_numpy() + change, 0, None)


def _fit_with_offset(model, x_train, y_train, x_eval, train_offset=0, eval_offset=0) -> np.ndarray:
    model.fit(x_train, y_train - train_offset)
    return np.clip(eval_offset + model.predict(x_eval), 0, None)


def fit_predict(model, train: pd.DataFrame, evaluation: pd.DataFrame, daily: pd.DataFrame,
                feats: list[str], target: str = "error", *, clim: pd.Series | None = None) -> np.ndarray:
    """Fit in place. A supplied climatology must use this fit's training winters."""
    if target == "depth":
        return _fit_with_offset(model, train[feats], train.y, evaluation[feats])
    if target != "error":
        raise ValueError(f"unknown target {target!r}")
    if clim is None:
        clim = mt.climatology(daily, train.winter.unique())
    return _fit_with_offset(model, train[feats], train.y, evaluation[feats],
                            reference(train, clim), reference(evaluation, clim))


def mae(y, forecast) -> float:
    return float(np.mean(np.abs(np.asarray(forecast) - np.asarray(y))))


def winter_folds(rows: pd.DataFrame, folds: int = 5) -> list:
    return list(GroupKFold(folds).split(rows, groups=rows.winter))


def winter_cv(models, rows: pd.DataFrame, daily: pd.DataFrame, feats: list[str], folds: int = 5):
    """Mean held-out MAE by alpha and for the reference, on the same folds."""
    errors = {name: [] for name in models}
    reference_errors = []
    for fit, held_out in winter_folds(rows, folds):
        train, evaluation = rows.iloc[fit], rows.iloc[held_out]
        clim = mt.climatology(daily, train.winter.unique())
        train_ref, eval_ref = reference(train, clim), reference(evaluation, clim)
        reference_errors.append(mae(evaluation.y, eval_ref))
        x_train, x_eval = train[feats], evaluation[feats]
        for name, (estimator, param, values, target) in models.items():
            offsets = (train_ref, eval_ref) if target == "error" else (0, 0)
            fold_errors = []
            for value in values:
                model = clone(estimator).set_params(**{param: value})
                forecast = _fit_with_offset(model, x_train, train.y, x_eval, *offsets)
                fold_errors.append(mae(evaluation.y, forecast))
            errors[name].append(fold_errors)

    curves = {name: pd.Series(np.mean(errors[name], axis=0), index=values, name="CV MAE (cm)")
              for name, (_, _, values, _) in models.items()}
    return curves, float(np.mean(reference_errors))


def scores(y, forecast) -> dict[str, float]:
    err = np.asarray(forecast) - np.asarray(y)
    return {"MAE": float(np.abs(err).mean()), "RMSE": float(np.sqrt(np.mean(err ** 2))),
            "bias": float(err.mean()), "R2": float(r2_score(y, forecast))}


def weather_columns(feats: list[str]) -> list[str]:
    docs = mt.feature_dictionary(feats)
    return docs.loc[docs.source.isin(["ERA5", "ERA5-Land"]), "column"].tolist()


def lag_weather(rows: pd.DataFrame, daily_features: pd.DataFrame, days: int) -> pd.DataFrame:
    """Use weather through t − days. Water-year totals start at zero on October 1."""
    if days < 0:
        raise ValueError("weather delay must be nonnegative")
    dates = pd.DatetimeIndex(rows.issue_date)
    available = dates - pd.Timedelta(days=days)
    weather = weather_columns(feature_columns(rows))
    delayed = daily_features[weather].reindex(available)
    reset = mt.day_of_water_year(dates) < days
    delayed.loc[reset, WEATHER_TOTALS] = 0
    out = rows.copy()
    out[weather] = delayed.to_numpy()
    return out
