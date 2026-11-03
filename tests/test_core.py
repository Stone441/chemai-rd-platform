import numpy as np
import pytest
from chem_ai_poc.toy_data import generate_toy_dataset, validate_data
from chem_ai_poc.baseline import fit_baselines, split_by_family
from chem_ai_poc.candidate import rank_feasible


def test_deterministic_data_and_fractions():
    a = generate_toy_dataset(n=48)
    b = generate_toy_dataset(n=48)
    assert a.equals(b)
    assert np.allclose(a[["component_a", "component_b", "component_c"]].sum(axis=1), 1.0)


def test_invalid_mass_balance_rejected():
    df = generate_toy_dataset(n=48)
    df.loc[0, "component_a"] = 1.2
    with pytest.raises(ValueError):
        validate_data(df)


def test_group_holdout_no_overlap():
    df = generate_toy_dataset(n=80)
    train, test = split_by_family(df)
    assert not set(df.iloc[train].recipe_family) & set(df.iloc[test].recipe_family)


def test_baselines_and_candidates_are_finite_and_feasible():
    df = generate_toy_dataset(n=80)
    report = fit_baselines(df)
    for values in report["metrics"].values():
        assert np.isfinite(values["heldout_mae"])
        assert np.isfinite(values["heldout_rmse"])
    top = rank_feasible(report["models"][report["winning_model"]])
    assert len(top) == 5
    assert np.allclose(top[["component_a", "component_b", "component_c"]].sum(axis=1), 1)
    assert (top.component_c <= 0.50).all()
    assert (top.mix_minutes <= 36).all()


def test_optional_gemd_when_installed(tmp_path):
    pytest.importorskip("gemd")
    from chem_ai_poc.gemd_probe import run_gemd_probe
    assert run_gemd_probe(tmp_path)["status"] == "pass"


def test_optional_lolopy_when_installed():
    pytest.importorskip("lolopy")
    from chem_ai_poc.lolo_probe import run_lolo_probe
    assert run_lolo_probe(generate_toy_dataset(n=80))["status"] == "pass"
