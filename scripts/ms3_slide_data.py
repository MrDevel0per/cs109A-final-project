"""Run notebooks/ms3.ipynb headlessly and save the numbers the Milestone 3 slides plot.

Every number on the slides comes from this pickle, so it traces to the submitted notebook.
Usage: uv run python scripts/ms3_slide_data.py  (writes data/processed/ms3_slide_data.pkl)
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/ms3_slide_data.pkl"


def main() -> None:
    cells = json.loads((ROOT / "notebooks/ms3.ipynb").read_text())["cells"]
    ns: dict = {}
    saved = {}
    for i, cell in enumerate(cells):
        if cell["cell_type"] != "code":
            continue
        exec("".join(cell["source"]), ns)
        ns["display"] = lambda *a, **k: None   # notebook calls display(); no output here
        plt.close("all")
        if "checks" in ns and "feature_checks" not in saved:
            saved["feature_checks"] = ns["checks"]  # cell 13; cell 25 reuses the name
        if "counts" in ns and "coverage" not in saved:
            saved["coverage"] = ns["counts"]

    RESORTS, TRAIN, VAL, MONTHS = ns["RESORTS"], ns["TRAIN"], ns["VAL"], ns["MONTHS"]
    out = {
        "resorts": list(RESORTS),
        "months": MONTHS,
        "reference_name": ns["REFERENCE"],
        "scatter": {r: TRAIN[r][["snwd_t", "y"]].reset_index(drop=True) for r in RESORTS},
        "change": {r: (TRAIN[r].y - TRAIN[r].snwd_t).groupby(TRAIN[r].target_date.dt.month)
                   .quantile([0.25, 0.5, 0.75]).unstack() for r in RESORTS},
        "cv": {r: (ref - curves["Ridge on error"], ref) for r, (curves, ref) in ns["CV"].items()},
        "best": ns["BEST"],
        "scores": ns["SCORES"],
        "monthly_mae": {r: ns["PREDICTIONS"][r].sub(VAL[r].y, axis="index").abs()
                        .groupby(VAL[r].target_date.dt.month).mean() for r in RESORTS},
        "winter_mae": ns["WINTER_MAE"],
        "input_checks": ns["checks"],
        "clim": {r: ns["CLIM"][r] for r in RESORTS},
        "n_train": {r: len(TRAIN[r]) for r in RESORTS},
        "n_val": {r: len(VAL[r]) for r in RESORTS},
        "n_feats": len(ns["FEATS"]),
        **saved,
    }
    OUT.write_bytes(pickle.dumps(out))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
