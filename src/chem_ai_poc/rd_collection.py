"""Independent v0.1 collection contract and offline synthetic projections."""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path

POLICIES = {
    "decision_replay": "decision-replay-v1",
    "retrospective": "reviewed-retrospective-v1",
}
PROJECTION = "synthetic-process-v1"
SCHEMA_VERSION = "0.1-rc.1"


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
        try:
            return type(value) in (int, float) and math.isfinite(value)
        except OverflowError:
            return False
    if not isinstance(value, str) or not value.strip():
        return False
    if kind == "time":
        timestamp(value)
    return "|" not in kind or value in kind.split("|")


def visible(rows, cutoff):
    instant = timestamp(cutoff)
    current = {}
    for row in rows:
        if timestamp(row["available_at"]) <= instant:
            key = (row["kind"], row["id"])
            if key not in current or row["revision"] > current[key]["revision"]:
                current[key] = row
    return {key: row for key, row in current.items() if row["action"] == "record"}


def _method_versions(rows, view, cutoff, policy=None):
    instant = timestamp(cutoff)
    return {
        (row["id"], row["revision"]): row for row in rows
        if row["kind"] == "method" and row["action"] == "record"
        and ("method", row["id"]) in view and ("evidence", row["evidence_id"]) in view
        and timestamp(row["available_at"]) <= instant
        and (policy != "decision_replay" or _known_by(row, instant))
    }


def _known_by(row, instant):
    return "known_at" in row and timestamp(row["known_at"]) <= instant


def _method_key(row):
    return row["method_id"], row["method_revision"]


def _references(row, schema):
    fields = schema["common"] | schema["groups"][row["kind"]]["fields"]
    for key, value in row.items():
        type_ = fields.get(key, {}).get("type", "")
        if type_.startswith("@"):
            yield key, (type_[1:], value)


def validate(bundle, schema):
    if bundle.get("schema_version") != SCHEMA_VERSION or schema["version"] != SCHEMA_VERSION:
        raise ValueError(f"schema and bundle must use {SCHEMA_VERSION}")
    if bundle.get("data_kind") != "SYNTHETIC":
        raise ValueError("validator accepts synthetic bundles only")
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
        available = timestamp(row["available_at"])
        if timestamp(row["entered_at"]) > available:
            raise ValueError("entry cannot follow system availability")
        if "reviewed_at" in row and not timestamp(row["entered_at"]) <= timestamp(row["reviewed_at"]) <= available:
            raise ValueError("review must follow entry and precede system availability")
        for key in ("effective_at", "recorded_at", "known_at", "occurred_at"):
            if key in row and timestamp(row[key]) > available:
                raise ValueError(f"{key} cannot follow system availability")
        event = row.get("occurred_at") or row.get("started_at")
        if event and "known_at" in row and timestamp(row["known_at"]) < timestamp(event):
            raise ValueError("a recorded outcome cannot be known before the event")
        if not any(key in row for key in ("recorded_at", "known_at", "time_note")):
            raise ValueError("unknown source time requires a note")
        histories.setdefault((kind, row["id"]), []).append(row)
    method_refs = set()
    for chain in histories.values():
        chain.sort(key=lambda row: row["revision"])
        if chain[0]["action"] != "record":
            raise ValueError("history must start with a record")
        for number, row in enumerate(chain, 1):
            if row["revision"] != number:
                raise ValueError("revisions must be unique and contiguous")
            if number > 1 and timestamp(row["available_at"]) <= timestamp(chain[number-2]["available_at"]):
                raise ValueError("revision availability must increase")
            if row["kind"] == "evidence" and row["action"] == "record":
                if any(row[key] != chain[0][key] for key in ("source_ref", "locator")):
                    raise ValueError("a new evidence location requires a new evidence ID")
            if row["kind"] == "method" and row["action"] == "record":
                previous = chain[number-2] if number > 1 else None
                change = row.get("method_change")
                if not previous and change:
                    raise ValueError("initial method cannot declare a change")
                if previous and (previous["action"] != "record" or not change):
                    raise ValueError("method change must describe replacement or correction")
                if change == "description_correction" and previous["method_ref"] != row["method_ref"]:
                    raise ValueError("method correction preserves the source method version")
                if change != "description_correction":
                    _unique(method_refs, row["method_ref"], "duplicate method version reference")
    for cutoff in sorted({row["available_at"] for row in bundle["rows"]}, key=timestamp):
        view = visible(bundle["rows"], cutoff)
        _validate_view(view, schema, _method_versions(bundle["rows"], view, cutoff))
        for row in bundle["rows"]:
            if row["action"] == "withdraw" and row["available_at"] == cutoff and "evidence_id" in row:
                if ("evidence", row["evidence_id"]) not in view:
                    raise ValueError("withdrawal requires available evidence")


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

def _validate_view(view, schema, methods):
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
        for key, reference in _references(row, schema):
            if reference not in view:
                raise ValueError(f"missing reference {kind}.{key} -> {reference[1]}")
        if kind in {"measurement", "target"}:
            method = methods.get(_method_key(row))
            if method is None or timestamp(method["available_at"]) > timestamp(row["available_at"]):
                raise ValueError(f"{kind} requires an available pinned method revision")
            if (kind == "measurement" and "occurred_at" in row and "effective_at" in method
                    and method.get("method_change") != "description_correction"
                    and timestamp(row["occurred_at"]) < timestamp(method["effective_at"])):
                raise ValueError("measurement precedes the effective date of its method")
        if kind == "material" and timestamp(row["approved_at"]) > timestamp(row["available_at"]):
            raise ValueError("material approval cannot be future information")
        if kind == "plan":
            if "frozen_at" in row and timestamp(row["frozen_at"]) > timestamp(row["available_at"]):
                raise ValueError("freeze must precede plan availability")
            if "frozen_at" not in row and "time_note" not in row:
                raise ValueError("unknown plan freeze requires a note")
        if kind == "run":
            plan = view["plan", row["plan_id"]]
            if "started_at" in row:
                if "frozen_at" in plan and timestamp(row["started_at"]) < timestamp(plan["frozen_at"]):
                    raise ValueError("run starts before plan freeze")
                if timestamp(row["started_at"]) > timestamp(row["available_at"]):
                    raise ValueError("actual run cannot be available before it starts")
            elif not row.get("time_note"):
                raise ValueError("unknown run start requires a note")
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
            if "amount" in row and row["amount"] < 0:
                raise ValueError("negative charge")
            if not {"amount", "unit", "basis"} <= row.keys() and not row.get("missing_reason"):
                raise ValueError("incomplete charge requires a reason")
            if not step.get("run_id") and "lot_ref" in row:
                raise ValueError("actual lot belongs to actual charge")
            prior = view.get(("charge", row.get("planned_charge_id")))
            if prior and (not step.get("run_id") or prior["step_id"] != step.get("planned_step_id")):
                raise ValueError("charge must reference its planned step counterpart")
            _unique(keys, (kind, row["step_id"], row["seq"]))
        if kind == "parameter":
            step = view["step", row["step_id"]]
            if (row["phase"] == "actual") != bool(step.get("run_id")):
                raise ValueError("parameter phase must match its step")
            point = "value" in row
            bounds = {"min_value", "max_value"} & row.keys()
            if point and bounds or len(bounds) == 1:
                raise ValueError("parameter requires a point or two ordered bounds")
            if bounds and row["min_value"] > row["max_value"]:
                raise ValueError("parameter range is inverted")
            if (point or bounds) and not {"parameter_key", "unit"} <= row.keys():
                raise ValueError("structured parameter needs a definition and unit")
            if not (point or bounds) and not row.get("reason"):
                raise ValueError("unstructured parameter requires a reason")
            if "parameter_key" in row:
                _unique(keys, (kind, row["step_id"], row["parameter_key"]))
        if kind == "sample" and (row["role"] == "product") != bool(row.get("run_id")):
            raise ValueError("product sample needs execution, reference sample is independent")
        if kind == "measurement":
            sample = view["sample", row["sample_id"]]
            if row["status"] == "observed":
                if "value" not in row or not row.get("unit"):
                    raise ValueError("observed result requires value and unit")
            elif not row.get("reason") or "value" in row:
                raise ValueError("unobserved result requires reason and no exact value")
            if row["status"] in {"observed", "censored"} and not {"occurred_at", "time_note"} & row.keys():
                raise ValueError("unknown measurement time requires a note")
            limit = {"limit_value", "qualifier"} & row.keys()
            if limit and (len(limit) != 2 or row["status"] != "censored" or "unit" not in row):
                raise ValueError("structured limit requires censored status, qualifier and unit")
            if row["status"] == "censored" and not (limit or row.get("raw_result")):
                raise ValueError("censored result requires a limit or its original expression")
            if row.get("repeat_of"):
                prior = view["measurement", row["repeat_of"]]
                if prior["sample_id"] != row["sample_id"]:
                    raise ValueError("repeat must be on the same sample")
                ancestors = {row["id"]}
                while prior:
                    if prior["id"] in ancestors:
                        raise ValueError("repeat links must be acyclic")
                    ancestors.add(prior["id"])
                    prior = view.get(("measurement", prior.get("repeat_of")))
            if sample.get("run_id") and "occurred_at" in row:
                run = view["run", sample["run_id"]]
                if "started_at" in run and timestamp(row["occurred_at"]) < timestamp(run["started_at"]):
                    raise ValueError("measurement precedes its experiment")


def _unique(keys, key, message="duplicate order"):
    if key in keys:
        raise ValueError(f"{message}: {key}")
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
        ("material", row["material_id"]): view.get(("material", row["material_id"]))
        for row in charges.values()
    }
    parameters = {
        key: row for key, row in view.items()
        if key[0] == "parameter" and ("step", row["step_id"]) in steps
    }
    return steps | charges | materials | parameters


def _projection_view(rows, schema, cutoff, policy):
    view = visible(rows, cutoff)
    methods = _method_versions(rows, view, cutoff, policy)
    instant = timestamp(cutoff)
    view = {key: row for key, row in view.items() if "reviewed_at" in row
            and (policy != "decision_replay" or _known_by(row, instant))}
    methods = {key: row for key, row in methods.items() if "reviewed_at" in row
               and ("evidence", row["evidence_id"]) in view}
    # Omit facts whose required provenance or associations cannot be proven at this cutoff.
    while True:
        kept = {}
        for key, row in view.items():
            if key[0] in {"measurement", "target"} and _method_key(row) not in methods:
                continue
            if all(name == "method_id" and key[0] in {"measurement", "target"} or ref in view
                   for name, ref in _references(row, schema)):
                kept[key] = row
        if len(kept) == len(view):
            return kept, methods
        view = kept


def _frozen_plan_matches(rows, view, run, cutoff, policy):
    if "started_at" not in run:
        return False
    plan_key = ("plan", run["plan_id"])
    current = view[plan_key]
    # Retrospective use may verify a contemporaneous plan transcribed after the run.
    # A dated correction is usable here only if the source proves it was known by freeze.
    if policy == "retrospective":
        eligible = [row for row in rows if timestamp(row["available_at"]) <= timestamp(cutoff)]

        def plan_view(at):
            instant = timestamp(at)
            snapshot = visible((row | {"available_at": row["known_at"]}
                                for row in eligible if _known_by(row, instant)), at)
            return {key: row for key, row in snapshot.items() if "reviewed_at" in row
                    and (key[0] == "evidence" or ("evidence", row.get("evidence_id")) in snapshot)}

        def record_ids(snapshot):
            return {key: row["revision"] if row else None for key, row in snapshot.items()}

        at_start = plan_view(run["started_at"]).get(plan_key)
        if not at_start or "frozen_at" not in at_start or at_start["revision"] != current["revision"]:
            return False
        frozen = plan_view(at_start["frozen_at"])
        expected = _plan_inputs(view, run["plan_id"])
        # Unknown/nonexistent plan bindings cannot serve as a retrospective freeze.
        if any(key not in frozen for key in expected):
            return False
        frozen_plan = frozen.get(plan_key)
        return (frozen_plan is not None and frozen_plan["revision"] == current["revision"]
                and record_ids(_plan_inputs(frozen, run["plan_id"])) == record_ids(expected))

    at_start = visible(rows, run["started_at"]).get(plan_key)
    if not at_start or "frozen_at" not in at_start:
        return False
    frozen = visible(rows, at_start["frozen_at"])
    expected = _plan_inputs(view, run["plan_id"])
    return (frozen.get(plan_key) == current and _known_by(current, timestamp(at_start["frozen_at"]))
            and _plan_inputs(frozen, run["plan_id"]) == expected
            and all(_known_by(row, timestamp(at_start["frozen_at"])) for row in expected.values()))


def _process_values(step, parameters):
    if step["condition_coverage"] == "none" and not parameters and not step.get("condition"):
        return {}
    if step["condition_coverage"] != "structured" or not parameters:
        return None
    values = {}
    for row in parameters:
        if (row.get("parameter_key") != "SYN-duration@1" or row.get("unit") != "s"
                or "value" not in row or row["value"] < 0 or row.get("reason")):
            return None
        values[row["parameter_key"]] = row
    return values


def _run_members(view, run_id):
    steps = {row["id"] for (kind, _), row in view.items() if kind == "step" and row.get("run_id") == run_id}
    samples = {row["id"] for (kind, _), row in view.items() if kind == "sample" and row.get("run_id") == run_id}
    return ({("step", key) for key in steps} | {("sample", key) for key in samples}
            | {key for key, row in view.items() if key[0] in {"parameter", "charge"} and row["step_id"] in steps}
            | {key for key, row in view.items() if key[0] == "measurement" and row["sample_id"] in samples})


def project(bundle, schema, cutoff, policy="decision_replay"):
    """Produce both example outputs from exactly the same cutoff view."""
    if policy not in POLICIES:
        raise ValueError("unknown projection policy")
    validate(bundle, schema)
    view, methods = _projection_view(bundle["rows"], schema, cutoff, policy)
    available = visible(bundle["rows"], cutoff)
    unprojected_targets = any(key[0] == "target" and key not in view for key in available)
    if not any(kind == "project" for kind, _ in view):
        raise ValueError("projection requires one available research project")
    by_kind = {
        kind: sorted((r for (k, _), r in view.items() if k == kind), key=lambda r: r["id"])
        for kind in schema["groups"]
    }
    targets = by_kind["target"]
    parameters = {}
    for parameter in by_kind["parameter"]:
        parameters.setdefault(parameter["step_id"], []).append(parameter)

    def lineage(row):
        evidence = view["evidence", row["evidence_id"]]
        return {"kind": row["kind"], "id": row["id"], "revision": row["revision"],
                "reviewed": "reviewed_at" in row and "reviewed_at" in evidence, "evidence": evidence}

    def charge_signature(row):
        return tuple(row.get(k) for k in ("seq", "material_id", "amount", "unit", "basis"))

    accepted, excluded = [], []
    for run in by_kind["run"]:
        planned = [s for s in by_kind["step"] if s["plan_id"] == run["plan_id"] and not s.get("run_id")]
        actual = [s for s in by_kind["step"] if s.get("run_id") == run["id"]]
        counterparts = {s.get("planned_step_id"): s for s in actual}
        reasons = []
        if _run_members(available, run["id"]) - view.keys() or unprojected_targets:
            reasons.append("required_information_unproven_or_unreviewed")
        if not _frozen_plan_matches(bundle["rows"], view, run, cutoff, policy):
            reasons.append("frozen_plan_unavailable_or_revised")
        if run["status"] != "completed":
            reasons.append("failed_execution")
        if not planned or len(actual) != len(planned) or set(counterparts) != {s["id"] for s in planned}:
            reasons.append("step_deviation_or_unknown")
        inputs, outputs = {}, {}
        process_inputs = {}
        for step in planned:
            other = counterparts.get(step["id"])
            if not other:
                continue
            if any(step[k] != other[k] for k in ("seq", "operation")):
                reasons.append("step_deviation_or_unknown")
            planned_values = _process_values(step, parameters.get(step["id"], []))
            actual_values = _process_values(other, parameters.get(other["id"], []))
            if planned_values is None or actual_values is None:
                reasons.append("process_parameter_unsupported_or_incomplete")
            elif ({k: (p["value"], p["unit"]) for k, p in planned_values.items()}
                  != {k: (p["value"], p["unit"]) for k, p in actual_values.items()}):
                reasons.append("process_parameter_deviation")
            else:
                for key, parameter in actual_values.items():
                    process_inputs[f"step_{step['seq']}_{key}"] = {
                        "value": parameter["value"], "unit": parameter["unit"], "definition": key,
                        "lineage": [lineage(r) for r in (step, other, planned_values[key], parameter)],
                    }
            want = sorted([c for c in by_kind["charge"] if c["step_id"] == step["id"]], key=lambda c: c["seq"])
            got = sorted([c for c in by_kind["charge"] if c["step_id"] == other["id"]], key=lambda c: c["seq"])
            if ([charge_signature(c) for c in want] != [charge_signature(c) for c in got]
                    or [c["id"] for c in want] != [c.get("planned_charge_id") for c in got]):
                reasons.append("charge_deviation_or_unknown")
                continue
            for plan_charge, charge in zip(want, got):
                if (charge.get("unit") != "g" or charge.get("basis") != "as_weighed_mass"
                        or "amount" not in charge or charge.get("missing_reason")
                        or plan_charge.get("missing_reason") or not charge.get("lot_ref")):
                    reasons.append("unsupported_basis_unit_or_unknown_lot")
                    continue
                material = view["material", charge["material_id"]]
                if (policy == "decision_replay" and "started_at" in run
                        and timestamp(material["approved_at"]) > timestamp(run["started_at"])):
                    reasons.append("material_approval_after_execution")
                inputs[f"step_{step['seq']}_charge_{charge['seq']}"] = {
                    "value": charge["amount"], "unit": charge["unit"], "basis": charge["basis"],
                    "material_revision": material["revision_ref"], "lot_ref": charge.get("lot_ref"),
                    "lineage": [lineage(r) for r in (view["plan", run["plan_id"]], step, other, plan_charge, charge, material)],
                }
        samples = [s for s in by_kind["sample"] if s.get("run_id") == run["id"]]
        if len(samples) != 1 or not any(t["role"] in {"maximize", "minimize"} for t in targets):
            reasons.append("sample_or_objective_ambiguous")
        else:
            sample = samples[0]
            for target in targets:
                method = methods[_method_key(target)]
                candidates = [r for r in by_kind["measurement"] if r["sample_id"] == sample["id"]
                              and _method_key(r) == _method_key(target)]
                if len(candidates) != 1 or candidates[0]["status"] != "observed" or candidates[0]["unit"] != method["unit"]:
                    reasons.append("target_missing_ambiguous_or_incomparable")
                    continue
                measured = candidates[0]
                if "occurred_at" not in measured:
                    reasons.append("measurement_time_unverified")
                threshold = target.get("threshold")
                violation = (target["role"] == "lower_bound" and measured["value"] < threshold
                             or target["role"] == "upper_bound" and measured["value"] > threshold)
                outputs[target["id"]] = {
                    "value": measured["value"], "unit": method["unit"], "method": method["method_ref"],
                    "method_id": method["id"], "method_revision": method["revision"],
                    "role": target["role"], "threshold": threshold, "constraint_violated": violation,
                    "lineage": [lineage(r) for r in (run, sample, target, method, measured)],
                }
        if not inputs:
            reasons.append("no_supported_charge_features")
        if reasons:
            excluded.append({"run_id": run["id"], "reasons": sorted(set(reasons)), "lineage": lineage(run)})
        else:
            accepted.append({"run_id": run["id"], "replicate_group": run["group"], "inputs": inputs,
                             "process_inputs": process_inputs, "outputs": outputs})
    method_history = [methods[key] for key in sorted(methods)]
    versions = {"schema": schema["version"], "schema_sha256": digest(schema), "projection": PROJECTION,
                "purpose": policy, "policy_version": POLICIES[policy], "as_of": cutoff,
                "visible_records_sha256": digest({"records": by_kind, "method_versions": method_history})}
    numeric = {"data_kind": bundle["data_kind"], "versions": versions,
               "observations": accepted, "excluded": excluded}
    numeric["snapshot_sha256"] = digest(numeric)
    context = {
        "data_kind": bundle["data_kind"], "versions": versions,
        "facts": {k: v for k, v in by_kind.items() if k not in {"method", "hypothesis", "suggestion", "decision"}},
        "pinned_method_versions": method_history,
        "hypotheses": by_kind["hypothesis"], "model_suggestions": by_kind["suggestion"],
        "human_decisions": by_kind["decision"],
    }
    return numeric, context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--policy", choices=POLICIES, default="decision_replay")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    numeric, context = project(bundle, schema, args.cutoff, args.policy)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, payload in (("numeric_snapshot.json", numeric), ("llm_context.json", context)):
        (args.output / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
