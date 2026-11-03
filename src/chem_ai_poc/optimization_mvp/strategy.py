"""Strategies receive only public candidates and already-observed feedback."""
import numpy as np
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, WhiteKernel
from .domain import CONSTRAINT, finite_number


def recommend(name, candidates, observations, rng, constraint=CONSTRAINT):
    finite_number(constraint)
    for observation in observations:
        observation.validate()
    if not candidates:
        raise ValueError("no candidates")
    if name == "random":
        return rng.choice(candidates), "uniform random among untried candidates", "random-v1", {"mode": "uniform", "candidate_count": len(candidates)}
    if name != "gp_ucb":
        raise ValueError("unknown strategy")
    measured = [o for o in observations if o.status == "success" and o.objective is not None and o.secondary is not None]
    if len(measured) < 3:
        return rng.choice(candidates), "random warm-up: fewer than three complete observations", "gp-ucb-v2", {"mode": "warmup", "complete_observations": len(measured)}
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
    mask = secondary >= constraint
    fallback = not np.any(mask)
    index = int(np.argmax(secondary)) if fallback else int(np.argmax(np.where(mask, score, -np.inf)))
    reason = ("synthetic exploration allowed: no predicted-feasible candidate; maximize predicted secondary"
              if fallback else f"GP objective mean + 0.35 std; predicted secondary >= {constraint}")
    audit = {"mode": "constraint_exploration" if fallback else "feasible_ucb",
             "fallback_policy": "allow_synthetic_exploration", "constraint": constraint,
             "objective_mean": float(mean[index]), "objective_std": float(std[index]),
             "secondary_mean": float(secondary[index]), "ucb_score": float(score[index]),
             "predicted_feasible": bool(mask[index]), "complete_observations": len(measured),
             "kernel": str(kernel), "normalize_y": True, "optimizer": None, "ucb_weight": 0.35}
    return candidates[index], reason, "gp-ucb-v2", audit
