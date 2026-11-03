"""Orchestrator mediates observations, review and simulator calls."""
import random
import platform
import sklearn
import numpy as np
from dataclasses import asdict
from .domain import BUDGET, GRID, INITIAL, TARGET, VERSION, CONSTRAINT, Feedback, finite_number
from .simulator import experiment
from .strategy import recommend


def review(point):
    if point not in GRID:
        return False, "public parameter constraint violated"
    # Synthetic reviewer demonstrates refusal; it is not an engineering safety review.
    if point[0] == 10:
        return False, "synthetic reviewer rejects boundary x=1.0"
    return True, "synthetic reviewer approved"


def run(strategy, seed, budget=BUDGET, target=TARGET, constraint=CONSTRAINT):
    finite_number(target)
    finite_number(constraint)
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    if strategy not in ("random", "gp_ucb"):
        raise ValueError("unknown strategy")
    if type(budget) is not int or budget < len(INITIAL):
        raise ValueError("budget must include the three initial experiments")
    rng = random.Random(seed)
    observed, records, attempted = [], [], set()
    initial_index = 0
    config = {"target": target, "budget": budget, "constraint": constraint,
              "data_version": VERSION, "runner_version": "p0-v2", "simulator_version": VERSION,
              "initial_points": [list(p) for p in INITIAL], "candidate_space": "grid-0..10-sum<=15-v1",
              "fallback_policy": "allow_synthetic_exploration",
              "python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__}
    stop = None
    while stop is None:
        if len(observed) >= budget:
            stop = "budget_exhausted"
            break
        choices = [p for p in GRID if p not in attempted]
        if not choices:
            stop = "candidates_exhausted"
            break
        if initial_index < len(INITIAL):
            point, reason, model = INITIAL[initial_index], "shared initial observation", "initial-v1"
            initial_index += 1
            audit = {"mode": "initial", "initial_index": initial_index - 1}
        else:
            point, reason, model, audit = recommend(strategy, choices, tuple(observed), rng, constraint=constraint)
        if point not in choices:
            raise ValueError("unavailable initial or recommended point")
        attempted.add(point)
        approved, review_reason = review(point)
        experiment_id = f"{strategy}:{seed}:{len(records) + 1}"
        row = {"experiment_id": experiment_id, "decision": audit, "config": config,
               "round": len(records) + 1, "point": list(point), "input_version": VERSION,
               "evidence_count": len(observed), "reason": reason, "model_version": model,
               "reviewer": "simulated reviewer", "approved": approved, "review_reason": review_reason,
               "seed": seed, "feedback": None, "stop_reason": None}
        if approved:
            result = experiment(point, seed, experiment_id=experiment_id)
            if not isinstance(result, Feedback):
                raise ValueError("experiment must return Feedback")
            result.validate(point, experiment_id)
            observed.append(result)
            row["feedback"] = asdict(result)
            if result.is_feasible(constraint) and result.objective >= target:
                stop = "target_reached"
        records.append(row)
    if records:
        records[-1]["stop_reason"] = stop
    return {"config": config, "strategy": strategy, "seed": seed, "budget": budget, "stop_reason": stop,
            "experiments": len(observed), "records": records}
