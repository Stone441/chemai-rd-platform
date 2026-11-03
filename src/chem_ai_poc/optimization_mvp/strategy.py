"""Strategies receive only public candidates and already-observed feedback."""
import random
import numpy as np
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, WhiteKernel
from .domain import CONSTRAINT


def recommend(name, candidates, observations, rng):
    if not candidates:
        raise ValueError("no candidates")
    if name == "random":
        return rng.choice(candidates), "uniform random among untried candidates", "random-v1"
    if name != "gp_ucb":
        raise ValueError("unknown strategy")
    measured = [o for o in observations if o.status == "success" and o.objective is not None and o.secondary is not None]
    if len(measured) < 3:
        return rng.choice(candidates), "random warm-up: fewer than three complete observations", "gp-ucb-v1"
    x = np.array([o.point for o in measured], dtype=float) / 10
    query = np.array(candidates, dtype=float) / 10
    # Fixed hyperparameters make the toy model deterministic and avoid small-data fitting instability.
    kernel = ConstantKernel(1.0, "fixed") * RBF(0.3, "fixed") + WhiteKernel(0.0001, "fixed")
    models = []
    for values in ([o.objective for o in measured], [o.secondary for o in measured]):
        model = GaussianProcessRegressor(kernel=kernel, optimizer=None, normalize_y=True)
        model.fit(x, values)
        models.append(model.predict(query, return_std=True))
    (mean, std), (secondary, _) = models
    # Predicted feasibility is a heuristic; true constraint is known only after measurement.
    score = mean + 0.35 * std
    score = np.where(secondary >= CONSTRAINT, score, -1e9)
    index = int(np.argmax(score)) if np.any(secondary >= CONSTRAINT) else int(np.argmax(secondary))
    return candidates[index], "GP objective mean + 0.35 std; predicted secondary >= 0.55", "gp-ucb-v1"
