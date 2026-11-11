"""Independent v0.1 collection contract and offline synthetic projections."""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path


def timestamp(value):
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.utcoffset() is None:
        raise ValueError("timestamps require an explicit offset")
    return instant


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _check_type(value, kind):
    if kind == "integer":
        return type(value) is int and value > 0
    if kind == "number":
        return type(value) in (int, float) and math.isfinite(value)
    if not isinstance(value, str) or not value.strip():
        return False
    if kind == "time":
        timestamp(value)
    return "|" not in kind or value in kind.split("|")


def visible(rows, cutoff):
    instant = timestamp(cutoff)
    current = {}
    for row in rows:
        if max(timestamp(row["available_at"]), timestamp(row["effective_at"])) <= instant:
            key = (row["kind"], row["id"])
            if key not in current or row["revision"] > current[key]["revision"]:
                current[key] = row
    return {key: row for key, row in current.items() if row["action"] == "record"}


def validate(bundle, schema):
    if bundle.get("schema_version") != schema["version"] or bundle.get("data_kind") != "SYNTHETIC":
        raise ValueError("v0.1 validator accepts synthetic bundles only")
    histories = {}
    for row in bundle["rows"]:
        kind = row.get("kind")
        if kind not in schema["groups"]:
            raise ValueError(f"unknown kind {kind}")
        fields = dict(schema["common"])
        if kind == "evidence":
            fields.pop("evidence_id")
        if row.get("action") != "withdraw":
            fields.update(schema["groups"][kind]["fields"])
        if set(row) - set(fields) - {"kind"}:
            raise ValueError(f"unknown fields in {kind}")
        for key, rule in fields.items():
            if key not in row:
                if rule["required"]:
                    raise ValueError(f"{kind}.{key} required")
            elif not _check_type(row[key], rule["type"]):
                raise ValueError(f"invalid {kind}.{key}")
        if row["revision"] > 1 and not row.get("change_reason"):
            raise ValueError("append a reason for each correction or withdrawal")
        histories.setdefault((kind, row["id"]), []).append(row)
    for chain in histories.values():
        chain.sort(key=lambda row: row["revision"])
        if chain[0]["action"] != "record":
            raise ValueError("history must start with a record")
        for number, row in enumerate(chain, 1):
            if row["revision"] != number:
                raise ValueError("revisions must be unique and contiguous")
            if number > 1 and timestamp(row["available_at"]) <= timestamp(chain[number-2]["available_at"]):
                raise ValueError("revision availability must increase")
            # A correction may backdate effectiveness but not availability.
            if timestamp(row["effective_at"]) > timestamp(row["available_at"]):
                raise ValueError("effective time cannot follow availability in v0.1")
    for cutoff in sorted({row["available_at"] for row in bundle["rows"]}, key=timestamp):
        _validate_view(visible(bundle["rows"], cutoff), schema)


def verify_d1_materials(bundle, connection, org_id, site_id=None):
    """Read the existing D1 approval and evidence tables for each material row."""
    for row in bundle["rows"]:
        if row["kind"] != "material" or row["action"] != "record":
            continue
        evidence = visible(bundle["rows"], row["available_at"])[
            "evidence", row["evidence_id"]
        ]
        match = connection.execute(
            """
            SELECT approval.decided_at, locator.location, locator.source_id
            FROM material_revision AS revision
            JOIN material_approval AS approval
                ON approval.org_id=revision.org_id AND approval.revision_id=revision.revision_id
            JOIN source_locator AS locator
                ON locator.org_id=approval.org_id AND locator.locator_id=approval.locator_id
            WHERE revision.org_id=? AND revision.revision_id=? AND approval.approval_id=?
              AND (revision.site_id IS NULL OR revision.site_id=?)
              AND (locator.site_id IS NULL OR locator.site_id=?)
            """,
            (org_id, row["revision_ref"], row["approval_ref"], site_id, site_id),
        ).fetchone()
        if (not match or timestamp(match[0]) != timestamp(row["approved_at"])
                or match[1] != evidence["locator"] or match[2] != evidence["source_ref"]):
            raise ValueError(f"unverified D1 material approval or evidence: {row['id']}")

def _validate_view(view, schema):
    projects = [row for (kind, _), row in view.items() if kind == "project"]
    if len(projects) > 1:
        raise ValueError("one research project per bundle")
    if projects:
        project = projects[0]
        if project["mode"] == "optimization" and not project.get("baseline_ref"):
            raise ValueError("optimization requires an existing formulation reference")
        if project["mode"] == "replication" and not any(
            kind == "sample" and row["role"] == "reference" for (kind, _), row in view.items()
        ):
            raise ValueError("replication requires a reference sample")
    keys = set()
    for (kind, _), row in view.items():
        fields = schema["common"] | schema["groups"][kind]["fields"]
        for key, value in row.items():
            field = fields.get(key, {})
            if field.get("type", "").startswith("@") and (field["type"][1:], value) not in view:
                raise ValueError(f"missing reference {kind}.{key} -> {value}")
        if kind == "material" and timestamp(row["approved_at"]) > timestamp(row["available_at"]):
            raise ValueError("material approval cannot be future information")
        if kind == "plan" and timestamp(row["frozen_at"]) > timestamp(row["available_at"]):
            raise ValueError("freeze must precede plan availability")
        if kind == "run":
            plan = view["plan", row["plan_id"]]
            if timestamp(row["started_at"]) < timestamp(plan["frozen_at"]):
                raise ValueError("run starts before plan freeze")
            if timestamp(row["started_at"]) > timestamp(row["available_at"]):
                raise ValueError("actual run cannot be available before it starts")
            if row["status"] == "failed" and not row.get("reason"):
                raise ValueError("failed run needs reason")
        if kind == "target" and row["role"].endswith("_bound") != ("threshold" in row):
            raise ValueError("threshold required only for bound")
        if kind == "step":
            key = (kind, row["plan_id"], row.get("run_id"), row["seq"])
            if row.get("run_id"):
                if view["run", row["run_id"]]["plan_id"] != row["plan_id"]:
                    raise ValueError("step and execution plans differ")
                prior = view.get(("step", row.get("planned_step_id")))
                if prior and (prior.get("run_id") or prior["plan_id"] != row["plan_id"]):
                    raise ValueError("actual step must reference planned step from same plan")
            elif row.get("planned_step_id"):
                raise ValueError("planned step cannot have a planned counterpart")
            _unique(keys, key)
        if kind == "charge":
            step = view["step", row["step_id"]]
            if row["amount"] < 0:
                raise ValueError("negative charge")
            prior = view.get(("charge", row.get("planned_charge_id")))
            if prior and (not step.get("run_id") or prior["step_id"] != step.get("planned_step_id")):
                raise ValueError("charge must reference its planned step counterpart")
            _unique(keys, (kind, row["step_id"], row["seq"]))
        if kind == "sample" and (row["role"] == "product") != bool(row.get("run_id")):
            raise ValueError("product sample needs execution, reference sample is independent")
        if kind == "measurement":
            if row["status"] == "observed":
                if "value" not in row or not row.get("unit"):
                    raise ValueError("observed result requires value and unit")
            elif not row.get("reason") or "value" in row:
                raise ValueError("unobserved result requires reason and no exact value")


def _unique(keys, key):
    if key in keys:
        raise ValueError(f"duplicate order {key}")
    keys.add(key)


def _plan_inputs(view, plan_id):
    steps = {
        key: row for key, row in view.items()
        if key[0] == "step" and row["plan_id"] == plan_id and not row.get("run_id")
    }
    charges = {
        key: row for key, row in view.items()
        if key[0] == "charge" and ("step", row["step_id"]) in steps
    }
    materials = {
        ("material", row["material_id"]): view["material", row["material_id"]]
        for row in charges.values()
    }
    return steps | charges | materials


def project(bundle, schema, cutoff):
    """Produce both example outputs from exactly the same cutoff view."""
    validate(bundle, schema)
    view = visible(bundle["rows"], cutoff)
    if not any(kind == "project" for kind, _ in view):
        raise ValueError("projection requires one available research project")
    by_kind = {
        kind: sorted((r for (k, _), r in view.items() if k == kind), key=lambda r: r["id"])
        for kind in schema["groups"]
    }
    targets = by_kind["target"]

    def lineage(row):
        evidence = view["evidence", row["evidence_id"]]
        return {"id": row["id"], "revision": row["revision"], "evidence": evidence}

    def charge_signature(row):
        return tuple(row[k] for k in ("seq", "material_id", "amount", "unit", "basis"))

    accepted, excluded = [], []
    history_views = {}

    def view_at(instant):
        if instant not in history_views:
            history_views[instant] = visible(bundle["rows"], instant)
        return history_views[instant]

    for run in by_kind["run"]:
        planned = [s for s in by_kind["step"] if s["plan_id"] == run["plan_id"] and not s.get("run_id")]
        actual = [s for s in by_kind["step"] if s.get("run_id") == run["id"]]
        counterparts = {s.get("planned_step_id"): s for s in actual}
        reasons = []
        plan_key = ("plan", run["plan_id"])
        plan_at_start = view_at(run["started_at"]).get(plan_key)
        if plan_at_start is None:
            reasons.append("frozen_plan_unavailable_or_revised")
        else:
            frozen_view = view_at(plan_at_start["frozen_at"])
            if (frozen_view.get(plan_key) != view[plan_key]
                    or _plan_inputs(frozen_view, run["plan_id"]) != _plan_inputs(view, run["plan_id"])):
                reasons.append("frozen_plan_unavailable_or_revised")
        if run["status"] != "completed":
            reasons.append("failed_execution")
        if not planned or len(actual) != len(planned) or set(counterparts) != {s["id"] for s in planned}:
            reasons.append("step_deviation_or_unknown")
        inputs, outputs = {}, {}
        for step in planned:
            other = counterparts.get(step["id"])
            if not other:
                continue
            if any(step[k] != other[k] for k in ("seq", "operation", "condition")):
                reasons.append("step_deviation_or_unknown")
            want = sorted([c for c in by_kind["charge"] if c["step_id"] == step["id"]], key=lambda c: c["seq"])
            got = sorted([c for c in by_kind["charge"] if c["step_id"] == other["id"]], key=lambda c: c["seq"])
            if (not want or [charge_signature(c) for c in want] != [charge_signature(c) for c in got]
                    or [c["id"] for c in want] != [c.get("planned_charge_id") for c in got]):
                reasons.append("charge_deviation_or_unknown")
                continue
            for plan_charge, charge in zip(want, got):
                if charge["unit"] != "g" or charge["basis"] != "as_weighed_mass" or not charge.get("lot_ref"):
                    reasons.append("unsupported_basis_unit_or_unknown_lot")
                material = view["material", charge["material_id"]]
                if timestamp(material["approved_at"]) > timestamp(run["started_at"]):
                    reasons.append("material_approval_after_execution")
                inputs[f"step_{step['seq']}_charge_{charge['seq']}"] = {
                    "value": charge["amount"], "unit": charge["unit"], "basis": charge["basis"],
                    "material_revision": material["revision_ref"], "lot_ref": charge.get("lot_ref"),
                    "lineage": [lineage(r) for r in (view["plan", run["plan_id"]], step, other, plan_charge, charge, material)],
                }
        samples = [s for s in by_kind["sample"] if s.get("run_id") == run["id"]]
        if len(samples) != 1 or not targets:
            reasons.append("sample_or_objective_ambiguous")
        else:
            sample = samples[0]
            for target in targets:
                method = view["method", target["method_id"]]
                candidates = [r for r in by_kind["measurement"] if r["sample_id"] == sample["id"]
                              and r["method_id"] == target["method_id"]]
                if len(candidates) != 1 or candidates[0]["status"] != "observed" or candidates[0]["unit"] != method["unit"]:
                    reasons.append("target_missing_ambiguous_or_incomparable")
                    continue
                measured = candidates[0]
                threshold = target.get("threshold")
                violation = (target["role"] == "lower_bound" and measured["value"] < threshold
                             or target["role"] == "upper_bound" and measured["value"] > threshold)
                outputs[target["id"]] = {
                    "value": measured["value"], "unit": method["unit"], "method": method["method_ref"],
                    "role": target["role"], "threshold": threshold, "constraint_violated": violation,
                    "lineage": [lineage(r) for r in (run, sample, target, method, measured)],
                }
        if reasons:
            excluded.append({"run_id": run["id"], "reasons": sorted(set(reasons)), "lineage": lineage(run)})
        else:
            accepted.append({"run_id": run["id"], "replicate_group": run["group"], "inputs": inputs, "outputs": outputs})
    versions = {"schema": schema["version"], "schema_sha256": digest(schema), "projection": "synthetic-g-v0.1.1",
                "as_of": cutoff, "visible_records_sha256": digest(by_kind)}
    numeric = {"data_kind": bundle["data_kind"], "versions": versions,
               "observations": accepted, "excluded": excluded}
    numeric["snapshot_sha256"] = digest(numeric)
    context = {
        "data_kind": bundle["data_kind"], "versions": versions,
        "facts": {k: v for k, v in by_kind.items() if k not in {"hypothesis", "suggestion", "decision"}},
        "hypotheses": by_kind["hypothesis"], "model_suggestions": by_kind["suggestion"],
        "human_decisions": by_kind["decision"],
    }
    return numeric, context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    numeric, context = project(bundle, schema, args.cutoff)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, payload in (("numeric_snapshot.json", numeric), ("llm_context.json", context)):
        (args.output / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
