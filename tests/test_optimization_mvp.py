"""Synthetic-only contract, isolation and loop tests for issue #40."""
import ast
import random
from pathlib import Path
from dataclasses import replace
import pytest
from chem_ai_poc.optimization_mvp.domain import Feedback, GRID, INITIAL
from chem_ai_poc.optimization_mvp.simulator import experiment
from chem_ai_poc.optimization_mvp import runner
from chem_ai_poc.optimization_mvp.strategy import recommend


def test_simulator_outcomes_and_public_constraint():
    assert experiment((2, 2), 1).status == "success"
    assert experiment((9, 5), 1).status == "failed"
    assert experiment((8, 6), 1).status == "missing"
    with pytest.raises(ValueError):
        experiment((10, 10), 1)
    assert experiment((2, 2), 1) == experiment((2, 2), 1)


def test_review_and_measured_constraint():
    assert runner.review((10, 2))[0] is False
    assert runner.review((10, 10))[0] is False
    assert not Feedback((1, 1), "success", 1.0, 0.54).feasible
    assert not Feedback((1, 1), "missing", 1.0, None, reason="missing secondary").feasible
    assert Feedback((1, 1), "success", 0.9, 0.55).feasible


def test_reproducible_and_budget_stops():
    a = runner.run("random", 12, budget=6, target=10)
    assert a == runner.run("random", 12, budget=6, target=10)
    assert a["stop_reason"] == "budget_exhausted"
    assert a["experiments"] == 6
    assert a["records"][-1]["stop_reason"] == "budget_exhausted"
    with pytest.raises(ValueError):
        runner.run("random", 1, budget=2)


def test_target_stops_only_for_feasible_feedback(monkeypatch):
    values = iter([Feedback(INITIAL[0], "success", 1.0, 0.1),
                   Feedback(INITIAL[1], "missing", reason="missing"),
                   Feedback(INITIAL[2], "success", 1.0, 0.9)])
    monkeypatch.setattr(runner, "experiment", lambda *args, **kwargs: replace(next(values), experiment_id=kwargs["experiment_id"]))
    result = runner.run("random", 1)
    assert result["experiments"] == 3
    assert result["stop_reason"] == "target_reached"
    assert result["records"][1]["feedback"]["status"] == "missing"


def test_rejection_failure_missing_are_recorded_and_not_retried(monkeypatch):
    suggestions = iter([(10, 2), (9, 5), (8, 6), (3, 3)])
    monkeypatch.setattr(runner, "recommend", lambda *args, **kwargs: (next(suggestions), "test", "test-v1", {"mode": "test"}))
    result = runner.run("random", 1, budget=6, target=10)
    rows = result["records"][3:]
    assert [r["approved"] for r in rows] == [False, True, True, True]
    assert rows[0]["feedback"] is None
    assert [r["feedback"]["status"] for r in rows[1:3]] == ["failed", "missing"]
    assert result["experiments"] == 6
    assert len({tuple(r["point"]) for r in result["records"]}) == len(result["records"])


def test_recommender_uses_only_passed_observations_and_public_candidates():
    observations = tuple(experiment(p, 0) for p in INITIAL)
    for strategy in ("random", "gp_ucb"):
        point, reason, version, audit = recommend(strategy, [(1, 1), (3, 3)], observations, random.Random(0))
        assert point in [(1, 1), (3, 3)] and reason and version
    tree = ast.parse(Path(__file__).resolve().parents[1].joinpath("src/chem_ai_poc/optimization_mvp/strategy.py").read_text())
    imports = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not any("simulator" in name or "runner" in name for name in imports)


def test_initial_rejection_advances_and_all_rejected_exhausts(monkeypatch):
    monkeypatch.setattr(runner, "review", lambda p: (p != INITIAL[0], "synthetic test"))
    result = runner.run("random", 0, budget=3, target=10)
    assert [tuple(r["point"]) for r in result["records"][:3]] == list(INITIAL)
    assert result["experiments"] == 3
    monkeypatch.setattr(runner, "review", lambda p: (False, "synthetic rejection"))
    result = runner.run("gp_ucb", 0)
    assert result["stop_reason"] == "candidates_exhausted"
    assert result["experiments"] == 0
    assert len(result["records"]) == len(GRID)
    assert len({tuple(r["point"]) for r in result["records"]}) == len(GRID)


@pytest.mark.parametrize("change", [
    {"point": (3, 3)}, {"point": (True, 2)}, {"experiment_id": "stale"},
    {"status": "unknown"}, {"objective": None}, {"secondary": None},
    {"objective": float("nan")}, {"secondary": float("inf")},
    {"objective": -float("inf")}, {"objective": "0.9"}, {"secondary": True},
    {"status": "failed", "reason": "error"}, {"status": "missing", "reason": "error"},
])
def test_corrupt_feedback_rejected_before_history_or_recommendation(monkeypatch, change):
    def corrupt(point, seed, experiment_id):
        return replace(Feedback(point, "success", 1.0, 1.0, experiment_id=experiment_id), **change)
    monkeypatch.setattr(runner, "experiment", corrupt)
    monkeypatch.setattr(runner, "recommend", lambda *a, **k: pytest.fail("must not fit corrupt feedback"))
    with pytest.raises(ValueError):
        runner.run("random", 0)


def test_feedback_contract_for_failed_partial_and_direct_strategy():
    Feedback((2, 2), "missing", 0.9, reason="secondary absent").validate()
    Feedback((2, 2), "failed", reason="equipment").validate()
    with pytest.raises(ValueError):
        Feedback((2, 2), "failed").validate()
    with pytest.raises(ValueError):
        recommend("gp_ucb", [(3, 3)], [Feedback((2, 2), "success", float("nan"), 1)], random.Random(0))


def test_fallback_is_explicit_and_auditable():
    observations = tuple(Feedback(p, "success", 0.2 + i / 10, 0.1) for i, p in enumerate(INITIAL))
    point, reason, version, audit = recommend("gp_ucb", [(3, 3), (5, 4)], observations, random.Random(0))
    assert "no predicted-feasible" in reason
    assert audit["mode"] == "constraint_exploration"
    assert audit["predicted_feasible"] is False
    assert audit["secondary_mean"] < audit["constraint"]
    assert audit["fallback_policy"] == "allow_synthetic_exploration"


def test_actual_config_and_model_decision_audit():
    result = runner.run("gp_ucb", 0, budget=5, target=10, constraint=0.54)
    assert result["config"]["target"] == 10
    assert result["config"]["constraint"] == 0.54
    assert result["config"]["budget"] == 5
    last = result["records"][-1]
    assert last["config"] == result["config"]
    assert last["feedback"]["experiment_id"] == last["experiment_id"]
    assert last["model_version"] == "gp-ucb-v2"
    assert {"kernel", "normalize_y", "objective_mean", "secondary_mean", "ucb_score"} <= last["decision"].keys()
    assert last["evidence_count"] == 4  # second fit sees exactly the four preceding experiments


@pytest.mark.parametrize("config", [{"target": float("nan")}, {"constraint": True}, {"budget": 3.5}])
def test_invalid_config(config):
    with pytest.raises(ValueError):
        runner.run("random", 0, **config)


def test_runtime_constraint_controls_success(monkeypatch):
    monkeypatch.setattr(runner, "experiment", lambda p, s, experiment_id:
                        Feedback(p, "success", 1.0, 0.6, experiment_id=experiment_id))
    assert runner.run("random", 0, constraint=0.7, budget=3)["stop_reason"] == "budget_exhausted"
    assert runner.run("random", 0, constraint=0.5, budget=3)["stop_reason"] == "target_reached"


def test_non_feedback_return_is_rejected(monkeypatch):
    monkeypatch.setattr(runner, "experiment", lambda *a, **k: {"status": "success"})
    with pytest.raises(ValueError, match="must return Feedback"):
        runner.run("random", 0)
