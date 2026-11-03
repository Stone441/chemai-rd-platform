"""Synthetic data ONLY: no industrial formulation or chemistry is implied."""
import numpy as np
import pandas as pd

FEATURE_COLUMNS = ["component_a", "component_b", "component_c", "mix_minutes", "speed_index"]
GROUP_COLUMN = "recipe_family"
TARGET_COLUMN = "synthetic_performance_score"


def generate_toy_dataset(n=120, seed=42):
    """Generate simulated mixtures whose fractions sum to one; target is an invented formula."""
    if n < 16:
        raise ValueError("n must be at least 16 for this demonstration")
    rng = np.random.default_rng(seed)
    labels = np.array(["family_a", "family_b", "family_c", "family_d"])
    alpha = np.array([[5, 2, 2], [2, 5, 2], [2, 2, 5], [3, 3, 3]], dtype=float)
    families = np.arange(n) % 4
    proportions = np.vstack([rng.dirichlet(alpha[f]) for f in families])
    minutes = rng.uniform(10, 40, n)
    speed = rng.uniform(0.2, 0.9, n)
    # Toy mathematical ground truth for software tests; NOT measured coating performance.
    score = (20 + 30 * proportions[:, 0] + 13 * proportions[:, 1]
             - 9 * proportions[:, 2]
             + 7 * np.sin(minutes / 15) + 8 * speed
             - 4 * (proportions[:, 0] - 0.55) ** 2
             + rng.normal(0, 1.6, n))
    df = pd.DataFrame({
        "experiment_id": [f"SIM-{i:04d}" for i in range(n)],
        "recipe_family": labels[families],
        "component_a": proportions[:, 0],
        "component_b": proportions[:, 1],
        "component_c": proportions[:, 2],
        "mix_minutes": minutes,
        "speed_index": speed,
        "synthetic_performance_score": score,
        "source_kind": ["synthetic_only"] * n,
    })
    validate_data(df)
    return df


def validate_data(df):
    required = ["experiment_id", GROUP_COLUMN, *FEATURE_COLUMNS, TARGET_COLUMN]
    missing = sorted(set(required) - set(df.columns))
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    if df[required].isnull().any().any():
        raise ValueError("Missing values in this minimal demo are not supported")
    if df.experiment_id.duplicated().any():
        raise ValueError("experiment_id must be unique")
    fractions = df[["component_a", "component_b", "component_c"]].to_numpy(dtype=float)
    if not np.isfinite(fractions).all() or (fractions < 0).any() or (fractions > 1).any():
        raise ValueError("Component fractions must lie within [0,1]")
    if not np.allclose(fractions.sum(axis=1), 1, atol=1e-8):
        raise ValueError("Mass fractions must sum to one")
    for col in ["mix_minutes", "speed_index", TARGET_COLUMN]:
        if not np.isfinite(df[col].to_numpy(dtype=float)).all():
            raise ValueError(f"Non-finite numeric value in {col}")
    if (df.mix_minutes <= 0).any() or (df.speed_index < 0).any() or (df.speed_index > 1).any():
        raise ValueError("Process variables violate demo bounds")
    return True
