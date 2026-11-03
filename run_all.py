#!/usr/bin/env python3
"""Run core demo and optional dependency probes. Always label missing packages."""
import argparse
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from chem_ai_poc.toy_data import generate_toy_dataset
from chem_ai_poc.baseline import fit_baselines
from chem_ai_poc.candidate import rank_feasible


def try_probe(name, module_name, callback):
    if importlib.util.find_spec(module_name) is None:
        return {"status": "not_run_missing_dependency", "dependency": module_name}
    try:
        return callback()
    except Exception as exc:
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc(limit=8)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "outputs")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    df = generate_toy_dataset()
    df.to_csv(out / "synthetic_experiments.csv", index=False)
    result = fit_baselines(df)
    top = rank_feasible(result["models"][result["winning_model"]])
    top.to_csv(out / "synthetic_candidates.csv", index=False)

    from chem_ai_poc.gemd_probe import run_gemd_probe
    from chem_ai_poc.lolo_probe import run_lolo_probe
    report = {
        "data_disclaimer": "100% synthetic toy data, no physical experiments and no material science validity", 
        "environment": {"python": platform.python_version(), "os": platform.platform()},
        "synthetic_data_count": len(df),
        "core_model": {"status": "pass", "selected_by_training_group_cv_mae": result["winning_model"],
                       "metrics": result["metrics"], "top_candidate_count": len(top)},
        "gemd": try_probe("gemd", "gemd", lambda: run_gemd_probe(out)),
        "lolopy": try_probe("lolopy", "lolopy", lambda: run_lolo_probe(df)),
    }
    (out / "verification_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if any(report[k]["status"] == "failed" for k in ("gemd", "lolopy")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
