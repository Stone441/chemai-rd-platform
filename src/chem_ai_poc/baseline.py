"""Basic ML baseline with group-held-out evaluation on SYNTHETIC data."""
import numpy as np
from sklearn.model_selection import GroupShuffleSplit, GroupKFold
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from .toy_data import FEATURE_COLUMNS, TARGET_COLUMN, GROUP_COLUMN, validate_data


def split_by_family(df):
    validate_data(df)
    groups = df[GROUP_COLUMN].to_numpy()
    indices_train, indices_test = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=19).split(
        df[FEATURE_COLUMNS], df[TARGET_COLUMN], groups=groups))
    assert not set(groups[indices_train]).intersection(groups[indices_test])
    return indices_train, indices_test


def fit_baselines(df):
    train, test = split_by_family(df)
    groups = df[GROUP_COLUMN].to_numpy()
    X = df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y = df[TARGET_COLUMN].to_numpy(dtype=float)
    models = {
        "ridge": Pipeline([("scaler", StandardScaler()), ("regressor", Ridge(alpha=1.0))]),
        "random_forest": RandomForestRegressor(n_estimators=100, min_samples_leaf=2, random_state=42, n_jobs=1),
    }
    # Choose an algorithm by CV within the training groups ONLY; the held-out family
    # must not influence model selection. This is a software demo, not clinical/industrial validation.
    metrics = {}
    fitted = {}
    cv = GroupKFold(n_splits=3)
    for name, model in models.items():
        fold_mae = []
        for sub_train, sub_valid in cv.split(X[train], y[train], groups=groups[train]):
            from sklearn.base import clone
            candidate = clone(model)
            candidate.fit(X[train][sub_train], y[train][sub_train])
            y_valid_pred = candidate.predict(X[train][sub_valid])
            fold_mae.append(float(mean_absolute_error(y[train][sub_valid], y_valid_pred)))
        model.fit(X[train], y[train])
        pred = model.predict(X[test])
        metrics[name] = {
            "training_cv_mae_mean": float(np.mean(fold_mae)),
            "training_cv_mae_by_fold": fold_mae,
            "heldout_mae": float(mean_absolute_error(y[test], pred)),
            "heldout_rmse": float(np.sqrt(mean_squared_error(y[test], pred))),
            "n_train": int(len(train)),
            "n_test": int(len(test)),
            "held_out_families": sorted(set(df.iloc[test][GROUP_COLUMN])),
        }
        fitted[name] = model
    best = min(metrics, key=lambda name: metrics[name]["training_cv_mae_mean"])
    return {"metrics": metrics, "models": fitted, "winning_model": best,
            "train_index": train, "test_index": test}
