"""Synthetic-only contract, isolation and loop tests for issue #40."""
import ast
import random
from pathlib import Path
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
    assert not Feedback((1, 1), "missing", 1.0, None).feasible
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
    monkeypatch.setattr(runner, "experiment", lambda *_: next(values))
    result = runner.run("random", 1)
    assert result["experiments"] == 3
    assert result["stop_reason"] == "target_reached"
    assert result["records"][1]["feedback"]["status"] == "missing"


def test_rejection_failure_missing_are_recorded_and_not_retried(monkeypatch):
    suggestions = iter([(10, 2), (9, 5), (8, 6), (3, 3)])
    monkeypatch.setattr(runner, "recommend", lambda *args: (next(suggestions), "test", "test-v1"))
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
        point, reason, version = recommend(strategy, [(1, 1), (3, 3)], observations, random.Random(0))
        assert point in [(1, 1), (3, 3)] and reason and version
    tree = ast.parse(Path(__file__).resolve().parents[1].joinpath("src/chem_ai_poc/optimization_mvp/strategy.py").read_text())
    imports = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    assert not any("simulator" in name or "runner" in name for name in imports)
