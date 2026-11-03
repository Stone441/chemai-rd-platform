"""Generate legally normalized demo candidates and rank with the fitted ML model."""
import numpy as np
import pandas as pd
from .toy_data import FEATURE_COLUMNS


def sample_candidates(n=400, seed=2026):
    rng = np.random.default_rng(seed)
    mix = rng.dirichlet([3.0, 3.0, 3.0], size=n)
    df = pd.DataFrame(mix, columns=FEATURE_COLUMNS[:3])
    df["mix_minutes"] = rng.uniform(10, 40, size=n)
    df["speed_index"] = rng.uniform(0.2, 0.9, size=n)
    return df


def rank_feasible(model, n=400, top_k=5, seed=2026):
    candidates = sample_candidates(n=n, seed=seed)
    # Software/demo-only rule, NOT a chemical safety or industrial feasibility check.
    keep = (candidates["component_c"] <= 0.50) & (candidates["mix_minutes"] <= 36.0)
    feasible = candidates.loc[keep].copy()
    if feasible.empty:
        raise RuntimeError("No feasible demo candidates")
    feasible["predicted_synthetic_score"] = model.predict(feasible[FEATURE_COLUMNS].to_numpy(dtype=float))
    feasible = feasible.sort_values("predicted_synthetic_score", ascending=False)
    return feasible.head(top_k).reset_index(drop=True)
