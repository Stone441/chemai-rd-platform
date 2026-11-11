"""Acceptance tests for issue #43 using synthetic records only."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from chem_ai_poc.rd_collection import digest, project, validate

DATA = Path(__file__).resolve().parents[1] / "data/rd_collection_v01"
SCHEMA = json.loads((DATA / "schema.json").read_text())
CUTOFF = "2026-11-05T23:59:00Z"
AFTER = "2026-11-07T00:00:00Z"


@pytest.fixture
def bundle():
    return json.loads((DATA / "synthetic.json").read_text())


def test_projections_and_source_chain(bundle):
    numeric, context = project(bundle, SCHEMA, CUTOFF)
    assert set(context) >= {"hypotheses", "model_suggestions", "human_decisions", "facts"}
    assert context["hypotheses"][0]["sample_id"] == "REF1"
    by_run = {row["run_id"]: row for row in numeric["observations"]}
    assert set(by_run) == {"R1", "R6", "R7"}
    assert by_run["R1"]["replicate_group"] == by_run["R6"]["replicate_group"]
    assert by_run["R6"]["outputs"]["T2"]["constraint_violated"]
    inputs = by_run["R1"]["inputs"]
    assert [v["value"] for v in inputs.values()] == [2, 3, 5]
    assert inputs["step_1_charge_1"]["material_revision"] == inputs["step_2_charge_1"]["material_revision"]
    for row in [*inputs.values(), *by_run["R1"]["outputs"].values()]:
        assert all(x["evidence"]["locator"] for x in row["lineage"])
    exclusions = {row["run_id"]: row["reasons"] for row in numeric["excluded"]}
    assert "failed_execution" in exclusions["R3"]
    assert "target_missing_ambiguous_or_incomparable" in exclusions["R2"]
    assert "target_missing_ambiguous_or_incomparable" in exclusions["R4"]
    assert "charge_deviation_or_unknown" in exclusions["R5"]
    signature = numeric.pop("snapshot_sha256")
    assert digest(numeric) == signature


@pytest.mark.parametrize(("kind", "row_id", "field", "value"), [
    ("charge", "R1-C1", "material_id", "unapproved-alias"),
    ("measurement", "X1", "sample_id", "absent-sample"),
    ("step", "R1-S1", "planned_step_id", "R2-S1"),
    ("charge", "R1-C1", "planned_charge_id", "C2"),
    ("parameter", "R1-S1-time", "phase", "planned"),
    ("run", "R1", "evidence_id", "absent-source"),
    ("run", "R1", "started_at", AFTER),
])
def test_invalid_record_fails(bundle, kind, row_id, field, value):
    row = next(r for r in bundle["rows"] if (r["kind"], r["id"]) == (kind, row_id))
    row[field] = value
    with pytest.raises(ValueError):
        validate(bundle, SCHEMA)


def test_correction_and_withdrawal_replay(bundle):
    original = deepcopy(bundle)
    original["rows"] = [r for r in original["rows"] if r["revision"] == 1]
    before, _ = project(bundle, SCHEMA, CUTOFF)
    assert project(original, SCHEMA, CUTOFF)[0] == before
    corrected, _ = project(bundle, SCHEMA, AFTER)
    assert corrected["observations"][0]["outputs"]["T1"]["value"] == 0.79
    bundle["rows"].append(dict(kind="measurement", id="X1", revision=3, action="withdraw",
                               effective_at=AFTER, available_at=AFTER, entered_at=AFTER, known_at=AFTER, evidence_id="fix",
                               change_reason="复核撤销"))
    after, _ = project(bundle, SCHEMA, AFTER)
    assert [x["run_id"] for x in after["observations"]] == ["R6", "R7"]
    assert project(bundle, SCHEMA, CUTOFF)[0] == before


def test_late_plan_correction_does_not_hide_execution_deviation(bundle):
    planned_charge = next(r for r in bundle["rows"] if r["id"] == "C2")
    bundle["rows"].append(dict(
        planned_charge, revision=2, amount=4, available_at=AFTER, entered_at=AFTER,
        recorded_at=AFTER, known_at=AFTER, reviewed_at=AFTER, evidence_id="fix",
        change_reason="事后修订计划投料",
    ))
    before, _ = project(bundle, SCHEMA, CUTOFF)
    after, context = project(bundle, SCHEMA, AFTER)
    before_exclusions = {r["run_id"]: r["reasons"] for r in before["excluded"]}
    after_exclusions = {r["run_id"]: r["reasons"] for r in after["excluded"]}
    assert "charge_deviation_or_unknown" in before_exclusions["R5"]
    assert "frozen_plan_unavailable_or_revised" in after_exclusions["R5"]
    assert all(r["run_id"] != "R5" for r in after["observations"])
    assert any(r["id"] == "C2" and r["revision"] == 2 for r in context["facts"]["charge"])


def test_replication_reference_and_hypothesis_are_not_training_targets(bundle):
    task = next(r for r in bundle["rows"] if r["kind"] == "project")
    task["mode"] = "replication"
    del task["baseline_ref"]
    numeric, context = project(bundle, SCHEMA, CUTOFF)
    assert "REF-X" not in json.dumps(numeric)
    assert any(r["id"] == "REF-X" for r in context["facts"]["measurement"])
    bundle["rows"] = [r for r in bundle["rows"] if r["id"] != "REF1"]
    with pytest.raises(ValueError, match="requires a reference"):
        validate(bundle, SCHEMA)


def test_existing_d1_approval_and_evidence_lookup(tmp_path):
    from uuid import uuid4

    from chem_ai_poc.d1.db import initialize
    from chem_ai_poc.d1.service import D1
    from chem_ai_poc.rd_collection import verify_d1_materials

    org_id = str(uuid4())
    connection = initialize(tmp_path / "synthetic.sqlite", org_id, "SYNTHETIC")
    try:
        service = D1(connection, org_id)
        site = service.add_site("SYNTHETIC site")
        source = service.add_source("SYNTHETIC", b"synthetic", site)
        locator = service.add_locator(source, "Sheet1!A1")
        material = service.add_material("SYNTHETIC", "mixture", site_id=site)
        revision = service.add_revision(material, 1, "SYNTHETIC specification")
        approval = service.approve_revision(revision, locator, "SYNTHETIC", "checked")
        decided_at = connection.execute("SELECT decided_at FROM material_approval").fetchone()[0]
        common = dict(action="record", revision=1, effective_at=decided_at, available_at=decided_at)
        record = dict(kind="material", id="m", evidence_id="e", revision_ref=revision,
                      approval_ref=approval, approved_at=decided_at, **common)
        evidence = dict(kind="evidence", id="e", source_ref=source, locator="Sheet1!A1", **common)
        bundle = {"rows": [record, evidence]}
        verify_d1_materials(bundle, connection, org_id, site)
        with pytest.raises(ValueError, match="unverified"):
            verify_d1_materials(bundle, connection, org_id)
        evidence["locator"] = "Sheet1!A2"
        with pytest.raises(ValueError, match="unverified"):
            verify_d1_materials(bundle, connection, org_id, site)
    finally:
        connection.close()


def _row(bundle, record_id, revision=1):
    return next(r for r in bundle["rows"] if (r["id"], r["revision"]) == (record_id, revision))


def _append_revision(bundle, record_id, **changes):
    row = _row(bundle, record_id)
    bundle["rows"].append(row | dict(
        revision=2, recorded_at=AFTER, entered_at=AFTER, reviewed_at=AFTER,
        known_at=AFTER, available_at=AFTER, evidence_id="fix", change_reason="合成复核",
    ) | changes)


def _observations(numeric):
    return {row["run_id"]: row for row in numeric["observations"]}


def _reasons(numeric, run_id):
    return next(row["reasons"] for row in numeric["excluded"] if row["run_id"] == run_id)


def test_replaced_method_does_not_relabel_old_measurements(bundle):
    before = project(bundle, SCHEMA, CUTOFF)
    _append_revision(bundle, "M1", method_change="replacement", method_ref="SYN-M1-NEW",
                     unit="different-unit", conditions="不同检测条件", effective_at=AFTER)
    numeric, context = project(bundle, SCHEMA, AFTER)
    result = _observations(numeric)["R1"]["outputs"]["T1"]
    assert (result["method"], result["method_revision"], result["unit"]) == ("SYN-M1", 1, "1")
    pins = {(row["id"], row["revision"]): row for row in context["pinned_method_versions"]}
    assert pins["M1", 2]["conditions"] == "不同检测条件"
    assert pins["M1", 1]["conditions"] != pins["M1", 2]["conditions"]
    assert project(bundle, SCHEMA, CUTOFF) == before
    _row(bundle, "X1")["method_revision"] = 2
    with pytest.raises(ValueError, match="pinned method"):
        validate(bundle, SCHEMA)
    _row(bundle, "X1")["method_revision"] = 1
    _row(bundle, "X1", 2).update(method_revision=2, available_at=AFTER, entered_at=AFTER,
                                 reviewed_at=AFTER, known_at=AFTER)
    with pytest.raises(ValueError, match="precedes the effective date"):
        validate(bundle, SCHEMA)


def test_method_description_correction_requires_explicit_rebinding(bundle):
    before = project(bundle, SCHEMA, CUTOFF)
    _append_revision(bundle, "M1", method_change="description_correction", conditions="有证据的说明更正")
    numeric, _ = project(bundle, SCHEMA, AFTER)
    assert _observations(numeric)["R1"]["outputs"]["T1"]["method_revision"] == 1
    _append_revision(bundle, "T1", method_revision=2)
    _row(bundle, "X1", 2).update(method_revision=2, available_at=AFTER, entered_at=AFTER,
                                 reviewed_at=AFTER, known_at=AFTER)
    numeric, context = project(bundle, SCHEMA, AFTER)
    output = _observations(numeric)["R1"]["outputs"]["T1"]
    assert output["method_revision"] == 2
    assert any(r["kind"] == "method" and r["evidence"]["source_ref"] == "SYN-fix" for r in output["lineage"])
    assert "target_missing_ambiguous_or_incomparable" in _reasons(numeric, "R6")
    assert project(bundle, SCHEMA, CUTOFF) == before
    _row(bundle, "M1", 2)["method_ref"] = "unrelated"
    with pytest.raises(ValueError, match="correction preserves"):
        validate(bundle, SCHEMA)


def test_same_formula_different_process_and_source_lineage(bundle):
    numeric, context = project(bundle, SCHEMA, CUTOFF)
    r1, r7 = (_observations(numeric)[key] for key in ("R1", "R7"))
    assert [(v["value"], v["material_revision"]) for v in r1["inputs"].values()] == [
        (v["value"], v["material_revision"]) for v in r7["inputs"].values()
    ]
    key = "step_1_SYN-duration@1"
    assert (r1["process_inputs"][key]["value"], r7["process_inputs"][key]["value"]) == (30, 45)
    assert numeric["versions"] == context["versions"]
    index = {(r["kind"], r["id"], r["revision"]): r for rows in context["facts"].values() for r in rows}
    index.update((("method", r["id"], r["revision"]), r) for r in context["pinned_method_versions"])
    for feature in (*r7["inputs"].values(), *r7["process_inputs"].values(), *r7["outputs"].values()):
        for ref in feature["lineage"]:
            source = index[ref["kind"], ref["id"], ref["revision"]]
            assert source["evidence_id"] == ref["evidence"]["id"]


@pytest.mark.parametrize("change,reason", [
    ({"value": 50}, "process_parameter_deviation"),
    ({"unit": "unknown-unit"}, "process_parameter_unsupported_or_incomplete"),
    ({"parameter_key": "unvalidated@1"}, "process_parameter_unsupported_or_incomplete"),
])
def test_process_parameter_policy_excludes_without_discarding_fact(bundle, change, reason):
    _row(bundle, "R1-S1-time").update(change)
    numeric, context = project(bundle, SCHEMA, CUTOFF)
    assert reason in _reasons(numeric, "R1")
    assert any(r["id"] == "R1-S1-time" for r in context["facts"]["parameter"])


def test_process_ranges_and_raw_conditions_are_preserved(bundle):
    parameter = _row(bundle, "R1-S1-time")
    del parameter["value"]
    parameter.update(min_value=25, max_value=35, raw="25–35 s")
    _row(bundle, "R6-S1").update(condition_coverage="incomplete", condition="历史台账只写‘适量’")
    numeric, context = project(bundle, SCHEMA, CUTOFF)
    for run in ("R1", "R6"):
        assert "process_parameter_unsupported_or_incomplete" in _reasons(numeric, run)
    assert any(r.get("raw") == "25–35 s" for r in context["facts"]["parameter"])
    parameter["min_value"] = 36
    with pytest.raises(ValueError, match="range is inverted"):
        validate(bundle, SCHEMA)


def test_historical_backfill_and_unknown_time_are_distinct(bundle):
    measurement = _row(bundle, "X6")
    measurement.update(entered_at=AFTER, reviewed_at=AFTER, available_at=AFTER)
    del measurement["known_at"]  # The document date does not prove when the result was known.
    old, old_context = project(bundle, SCHEMA, CUTOFF)
    replay, replay_context = project(bundle, SCHEMA, AFTER)
    current, context = project(bundle, SCHEMA, AFTER, "retrospective")
    assert "R6" not in _observations(old) and "R6" not in _observations(replay)
    assert all(r["id"] != "X6" for r in old_context["facts"]["measurement"] + replay_context["facts"]["measurement"])
    assert "R6" in _observations(current) and any(r["id"] == "X6" for r in context["facts"]["measurement"])
    assert current["versions"]["policy_version"] == "reviewed-retrospective-v1"
    assert replay["versions"]["policy_version"] == "decision-replay-v1"
    del measurement["occurred_at"]
    measurement["time_note"] = "2026年11月，原件未注明日期及当地时区"
    numeric, context = project(bundle, SCHEMA, AFTER, "retrospective")
    assert "measurement_time_unverified" in _reasons(numeric, "R6")
    assert any("当地时区" in r.get("time_note", "") for r in context["facts"]["measurement"])
    assert project(bundle, SCHEMA, CUTOFF) == (old, old_context)


def test_late_transcription_of_original_frozen_plan_is_usable_retrospectively(bundle):
    # Import the whole source batch together today, preserving the demonstrated original known times.
    for row in bundle["rows"]:
        if row["kind"] in {"material", "plan", "step", "charge", "parameter", "run",
                           "sample", "measurement", "decision", "suggestion", "hypothesis"}:
            row["available_at"] = row["entered_at"] = row["reviewed_at"] = (
                "2026-11-07T00:00:01Z" if row["revision"] > 1 else AFTER
            )
        if row["kind"] == "material":
            row["approved_at"] = AFTER
    cutoff = "2026-11-08T00:00:00Z"
    replay, _ = project(bundle, SCHEMA, cutoff)
    current, _ = project(bundle, SCHEMA, cutoff, "retrospective")
    assert not _observations(replay)
    assert set(_observations(current)) == {"R1", "R6", "R7"}
    assert "charge_deviation_or_unknown" in _reasons(current, "R5")


def test_repeat_censor_and_unquantified_charge_survive_standardization(bundle):
    original = _row(bundle, "X1")
    bundle["rows"].append(original | dict(
        id="X1-repeat", repeat_of="X1", status="censored", qualifier="<", limit_value=0.01,
        raw_result="<0.01", reason="低于合成检测限",
    ))
    del bundle["rows"][-1]["value"]
    charge = _row(bundle, "R6-C2")
    del charge["amount"]
    charge.update(raw_amount="称量记录缺页", missing_reason="原件未提供数值")
    numeric, context = project(bundle, SCHEMA, CUTOFF)
    assert "target_missing_ambiguous_or_incomparable" in _reasons(numeric, "R1")
    assert "charge_deviation_or_unknown" in _reasons(numeric, "R6")
    assert any(r.get("limit_value") == 0.01 and r.get("repeat_of") == "X1"
               for r in context["facts"]["measurement"])


def test_unreviewed_and_unproven_inputs_do_not_silently_disappear(bundle):
    parameter = _row(bundle, "R1-S1-time")
    extra = parameter | dict(id="unreviewed", parameter_key="unvalidated@1")
    del extra["reviewed_at"]
    bundle["rows"].append(extra)
    for policy in ("decision_replay", "retrospective"):
        numeric, context = project(bundle, SCHEMA, CUTOFF, policy)
        assert "required_information_unproven_or_unreviewed" in _reasons(numeric, "R1")
        assert all(r["id"] != "unreviewed" for r in context["facts"]["parameter"])
    assert _row(bundle, "unreviewed")["raw"] == parameter["raw"]


@pytest.mark.parametrize("invalid", [float("inf"), float("nan"), True])
def test_parameter_values_must_be_finite_numbers(bundle, invalid):
    _row(bundle, "R1-S1-time")["value"] = invalid
    with pytest.raises(ValueError, match="invalid parameter.value"):
        validate(bundle, SCHEMA)
