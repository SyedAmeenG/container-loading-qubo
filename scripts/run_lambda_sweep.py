"""Lambda penalty sweep on medium and large instances."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.candidates import generate_candidates
from src.dataset import load_instance_json
from src.hybrid import run_hybrid
from src.qubo import build_mwis_qubo

LAM_FACTORS = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0]
SWEEP_INSTANCES = ("medium", "large")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run global lambda sweep + per_edge comparison.")
    parser.add_argument("--quick", action="store_true", help="Fewer seeds/reads for dev runs.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    seeds = [0, 1] if args.quick else [0, 1, 2, 3, 4]
    num_reads = 30 if args.quick else 100
    num_sweeps = 200 if args.quick else 400

    processed_dir = REPO_ROOT / "data" / "processed"
    out_csv = REPO_ROOT / "experiments" / "results" / "lambda_sweep.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []
    for inst_name in SWEEP_INSTANCES:
        container, packages, _ = load_instance_json(processed_dir / f"{inst_name}.json")
        # Use fixed candidate set per (instance, seed) so lambda effect is isolated cleanly
        for seed in seeds:
            cset = generate_candidates(
                container,
                packages,
                k_per_box=40,
                n_random=15 if args.quick else 30,
                min_support=0.75,
                seed=seed,
            )
            configs: list[tuple[str, float]] = [("global", f) for f in LAM_FACTORS] + [
                ("per_edge", 0.0)
            ]
            for mode, factor in configs:
                qubo_model = build_mwis_qubo(cset, penalty_mode=mode, lam_factor=factor)
                res = run_hybrid(
                    container,
                    packages,
                    variant="hybrid_cold",
                    backend="sa",
                    seed=seed,
                    num_reads=num_reads,
                    k_repair=10,
                    min_support=0.75,
                    penalty_mode=mode,
                    lam_factor=factor,
                    num_sweeps=num_sweeps,
                    precomputed_cset=cset,
                    precomputed_qubo=qubo_model,
                )
                rows.append(
                    {
                        "instance": inst_name,
                        "penalty_mode": mode,
                        "lam_factor": factor if mode == "global" else float("nan"),
                        "seed": seed,
                        "raw_feasible_rate": res.raw_feasible_rate,
                        "mean_raw_energy": float(res.solution.metadata.get("mean_raw_energy", 0.0)),
                        "final_util_pct": res.utilisation_pct,
                        "n_packed": res.n_packed,
                        "raw_overlap_pairs": res.raw_overlap_pairs,
                        "raw_duplicate_boxes": res.raw_duplicate_boxes,
                        "raw_unsupported_boxes": res.raw_unsupported_boxes,
                        "final_violations": res.final_violations,
                        "t_total": res.t_total,
                    }
                )

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    print("\n=== Lambda Sweep Summary (mean over seeds) ===")
    grouped = (
        df.groupby(["instance", "penalty_mode", "lam_factor"], dropna=False)[
            ["raw_feasible_rate", "mean_raw_energy", "final_util_pct"]
        ]
        .mean()
        .reset_index()
    )
    print(grouped.to_string(index=False))
    print(f"\nSaved: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
