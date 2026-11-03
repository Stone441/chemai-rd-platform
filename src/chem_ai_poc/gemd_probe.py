"""OPTIONAL native GEMD probe. Requires pip install gemd; no Citrine API required.

Uses documented gemd 2.x classes; unavailable in the authoring runtime, so this
module is NOT claimed as runtime-validated here. Run `python run_all.py` after
installing optional dependencies to see a PASS or an explicit exception.
"""
from pathlib import Path


def run_gemd_probe(output_dir):
    from gemd import (
        ProcessSpec, ProcessRun, MaterialSpec, MaterialRun,
        IngredientSpec, IngredientRun, MeasurementSpec, MeasurementRun,
        Property, NominalReal,
    )
    from gemd import json as gemd_json

    namespace = "chem-ai-demo"
    entities = []
    raw_pairs = []
    for code in ["A", "B", "C"]:
        ps = ProcessSpec(f"receive toy component {code}", uids={namespace: f"receive-{code}-spec"})
        ms = MaterialSpec(f"toy component {code}", process=ps, uids={namespace: f"raw-{code}-spec"})
        pr = ProcessRun(f"receive toy component {code} batch", spec=ps, uids={namespace: f"receive-{code}-run"})
        mr = MaterialRun(f"toy component {code} batch", spec=ms, process=pr, uids={namespace: f"raw-{code}-run"})
        entities.extend([ps, ms, pr, mr])
        raw_pairs.append((ms, mr))

    recipe = [0.5, 0.3, 0.2]
    process_spec = ProcessSpec("mix toy batch", uids={namespace: "mix-spec"})
    process_run = ProcessRun("mix toy batch actual", spec=process_spec, uids={namespace: "mix-run"})
    entities.extend([process_spec, process_run])
    for idx, ((raw_spec, raw_run), fraction) in enumerate(zip(raw_pairs, recipe)):
        ispec = IngredientSpec(
            f"component {idx}", material=raw_spec, process=process_spec,
            mass_fraction=NominalReal(fraction, "dimensionless"),
            uids={namespace: f"ingredient-{idx}-spec"},
        )
        irun = IngredientRun(
            spec=ispec, material=raw_run, process=process_run,
            mass_fraction=NominalReal(fraction, "dimensionless"),
            uids={namespace: f"ingredient-{idx}-run"},
        )
        entities.extend([ispec, irun])

    output_spec = MaterialSpec("toy mixture", process=process_spec, uids={namespace: "output-spec"})
    output_run = MaterialRun("toy mixture batch", spec=output_spec, process=process_run,
                             sample_type="virtual", uids={namespace: "output-run"})
    measure_spec = MeasurementSpec("toy score measurement", uids={namespace: "measure-spec"})
    measure_run = MeasurementRun(
        "toy score measurement actual", spec=measure_spec, material=output_run,
        properties=[Property("toy score", value=NominalReal(40.0, "dimensionless"))],
        uids={namespace: "measure-run"},
    )
    entities.extend([output_spec, output_run, measure_spec, measure_run])
    # Serialization must keep a complete graph, rather than dumping only its terminal node.
    out = Path(output_dir) / "gemd_graph.json"
    with out.open("w", encoding="utf-8") as f:
        gemd_json.dump(entities, f, indent=2)
    with out.open(encoding="utf-8") as f:
        restored = gemd_json.load(f)
    if len(restored) != len(entities):
        raise AssertionError("GEMD roundtrip changed object count")
    original = {tuple(sorted(item.uids.items())): item for item in entities}
    reloaded = {tuple(sorted(item.uids.items())): item for item in restored}
    if set(original) != set(reloaded):
        raise AssertionError("GEMD roundtrip changed object identifiers")
    for key in original:
        if type(original[key]) is not type(reloaded[key]):
            raise AssertionError("GEMD roundtrip changed object type")
    # Verify the reconstructed graph has expected semantic relations.
    final = next(x for x in restored if x.uids.get(namespace) == "output-run")
    measured = next(x for x in restored if x.uids.get(namespace) == "measure-run")
    if final.name != "toy mixture batch" or measured.name != "toy score measurement actual":
        raise AssertionError("Expected run names missing")
    if getattr(measured.material, "uids", {}).get(namespace) != "output-run":
        raise AssertionError("Measurement lost material reference")
    return {"status": "pass", "object_count": len(entities), "graph_json": str(out.name),
            "measurement_to_material_link": "pass"}
