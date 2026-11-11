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
    assert set(by_run) == {"R1", "R6"}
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
                               effective_at=AFTER, available_at=AFTER, evidence_id="fix",
                               change_reason="复核撤销"))
    after, _ = project(bundle, SCHEMA, AFTER)
    assert [x["run_id"] for x in after["observations"]] == ["R6"]
    assert project(bundle, SCHEMA, CUTOFF)[0] == before


def test_late_plan_correction_does_not_hide_execution_deviation(bundle):
    planned_charge = next(r for r in bundle["rows"] if r["id"] == "C2")
    bundle["rows"].append(dict(
        planned_charge, revision=2, amount=4, available_at=AFTER, evidence_id="fix",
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
