"""Reproduce frozen comparison; write only to stdout, never to D1 storage."""
import json
import time
from .domain import SEEDS
from .runner import run


def main():
    for strategy in ("random", "gp_ucb"):
        start = time.perf_counter()
        runs = [run(strategy, seed) for seed in SEEDS]
        elapsed = time.perf_counter() - start
        rows = [row for run_ in runs for row in run_["records"]]
        feedback = [row["feedback"] for row in rows if row["feedback"]]
        violations = sum(f["status"] == "success" and f["secondary"] < 0.55 for f in feedback)
        print(json.dumps({"strategy": strategy, "runs": len(runs),
              "successes": sum(r["stop_reason"] == "target_reached" for r in runs),
              "experiment_counts": [r["experiments"] for r in runs],
              "violations": violations, "experiments": len(feedback),
              "rejections": sum(not r["approved"] for r in rows), "proposals": len(rows),
              "wall_seconds": round(elapsed, 3)}, ensure_ascii=False))
        for run_ in runs:
            print(json.dumps(run_, ensure_ascii=False, sort_keys=True))

if __name__ == "__main__":
    main()
