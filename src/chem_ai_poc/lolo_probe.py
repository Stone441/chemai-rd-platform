"""OPTIONAL lolopy interface check. Does not claim statistical calibration."""
import numpy as np
from .toy_data import FEATURE_COLUMNS, TARGET_COLUMN
from .baseline import split_by_family


def run_lolo_probe(df):
    from lolopy.learners import RandomForestRegressor as LoloRandomForestRegressor
    train, test = split_by_family(df)
    x = df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y = df[TARGET_COLUMN].to_numpy(dtype=float)
    model = LoloRandomForestRegressor()
    model.fit(x[train], y[train])
    mean, std = model.predict(x[test], return_std=True)
    mean = np.asarray(mean, dtype=float).reshape(-1)
    std = np.asarray(std, dtype=float).reshape(-1)
    if mean.shape != (len(test),) or std.shape != (len(test),):
        raise AssertionError(f"Unexpected mean/std shape: {mean.shape}, {std.shape}")
    if not (np.isfinite(mean).all() and np.isfinite(std).all() and (std >= 0).all()):
        raise AssertionError("Lolo outputs contain nonfinite or negative uncertainty values")
    return {"status": "pass", "n_test": len(test),
            "toy_heldout_mae": float(np.mean(np.abs(y[test]-mean))),
            "predicted_std_min": float(std.min()), "predicted_std_max": float(std.max()),
            "note": "Prediction std does not imply calibrated uncertainty or real-world performance"}
