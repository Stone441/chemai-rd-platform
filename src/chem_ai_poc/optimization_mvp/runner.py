"""Orchestrator mediates observations, review and simulator calls."""
import random
from dataclasses import asdict
from .domain import BUDGET, GRID, INITIAL, TARGET, VERSION
from .simulator import experiment
from .strategy import recommend


def review(point):
    if point not in GRID:
        return False, "public parameter constraint violated"
    # Synthetic reviewer demonstrates refusal; it is not an engineering safety review.
    if point[0] == 10:
        return False, "synthetic reviewer rejects boundary x=1.0"
    return True, "synthetic reviewer approved"


def run(strategy, seed, budget=BUDGET, target=TARGET):
    if budget < len(INITIAL):
        raise ValueError("budget must include the three initial experiments")
    rng = random.Random(seed)
    observed, records, attempted = [], [], set()
    stop = None
    while stop is None:
        if len(observed) >= budget:
            stop = "budget_exhausted"
            break
        choices = [p for p in GRID if p not in attempted]
        if not choices:
            stop = "candidates_exhausted"
            break
        index = len(observed)
        if index < len(INITIAL):
            point, reason, model = INITIAL[index], "shared initial observation", "initial-v1"
        else:
            point, reason, model = recommend(strategy, choices, tuple(observed), rng)
            if point not in choices:
                raise ValueError("strategy returned an unavailable candidate")
        attempted.add(point)
        approved, review_reason = review(point)
        row = {"round": len(records) + 1, "point": list(point), "input_version": VERSION,
               "evidence_count": len(observed), "reason": reason, "model_version": model,
               "reviewer": "simulated reviewer", "approved": approved, "review_reason": review_reason,
               "seed": seed, "feedback": None, "stop_reason": None}
        if approved:
            result = experiment(point, seed)
            observed.append(result)
            row["feedback"] = asdict(result)
            if result.feasible and result.objective >= target:
                stop = "target_reached"
        records.append(row)
    if records:
        records[-1]["stop_reason"] = stop
    return {"strategy": strategy, "seed": seed, "budget": budget, "stop_reason": stop,
            "experiments": len(observed), "records": records}
