"""Run baseline, exact reference, and hybrid QUBO variants across all instances and seeds."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.baseline import pack_meta_baseline
from src.candidates import generate_candidates
from src.dataset import load_instance_json
from src.exact import run_all_exact
from src.feasibility import check_solution
from src.hybrid import evaluate_raw_sample, run_hybrid
from src.metrics import summarise
from src.qubo import build_mwis_qubo

INSTANCES = ("small", "medium", "large", "large_weight_stress")
DEFAULT_SEEDS = [0, 1, 2, 3, 4]


def _serialize_solution(sol, instance_name: str, method_name: str, util_pct: float) -> dict:
    return {
        "instance": instance_name,
        "method": method_name,
        "utilisation_pct": util_pct,
        "n_packed": len(sol.placements),
        "placements": [
            {
                "package_id": pl.package_id,
                "x": pl.x,
                "y": pl.y,
                "z": pl.z,
                "dx": pl.dx,
                "dy": pl.dy,
                "dz": pl.dz,
            }
            for pl in sol.placements
        ],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Day 4 hybrid vs baseline experiments.")
    parser.add_argument("--quick", action="store_true", help="Fewer seeds/reads for fast dev runs.")
    parser.add_argument("--seeds", nargs="+", type=int, default=None)
    parser.add_argument("--num-reads", type=int, default=None)
    parser.add_argument("--include-tabu", action="store_true", default=True)
    parser.add_argument("--no-tabu", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    seeds = args.seeds if args.seeds is not None else ([0, 1] if args.quick else DEFAULT_SEEDS)
    num_reads = args.num_reads if args.num_reads is not None else (30 if args.quick else 100)
    include_tabu = False if args.no_tabu else (False if args.quick else args.include_tabu)

    processed_dir = REPO_ROOT / "data" / "processed"
    results_dir = REPO_ROOT / "experiments" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    exact_csv = results_dir / "exact_results.csv"
    if not exact_csv.exists():
        run_all_exact(processed_dir, exact_csv, time_limit_s=15.0 if args.quick else 60.0, num_workers=8)
    exact_df = pd.read_csv(exact_csv)
    exact_bounds = {row["instance"]: float(row["bound_pct"]) for _, row in exact_df.iterrows()}
    exact_rows_by_inst = {row["instance"]: row for _, row in exact_df.iterrows()}

    run_rows: list[dict[str, object]] = []
    best_layouts: dict[str, dict[str, object]] = {}

    for inst_name in INSTANCES:
        container, packages, _ = load_instance_json(processed_dir / f"{inst_name}.json")
        best_layouts[inst_name] = {}

        # Deterministic baseline_meta (min_support = 0.75)
        t0 = time.perf_counter()
        base_sol, all_base = pack_meta_baseline(container, packages, min_support=0.75)
        base_runtime = sum(float(s.metadata["runtime_s"]) for s in all_base)
        base_sum = summarise(base_sol, packages)
        if not base_sum["is_feasible"]:
            raise RuntimeError(f"Baseline infeasible on {inst_name}")

        best_layouts[inst_name]["baseline_meta"] = _serialize_solution(
            base_sol, inst_name, "baseline_meta", float(base_sum["utilisation_pct"])
        )
        run_rows.append(
            {
                "instance": inst_name,
                "method": "baseline_meta",
                "backend": "ep",
                "seed": -1,
                "min_support": 0.75,
                "utilisation_pct": float(base_sum["utilisation_pct"]),
                "n_packed": int(base_sum["n_packed"]),
                "n_total": len(packages),
                "total_weight_kg": float(base_sum["total_weight_kg"]),
                "raw_feasible_rate": 1.0,
                "raw_overlap_pairs": 0,
                "raw_duplicate_boxes": 0,
                "raw_unsupported_boxes": 0,
                "raw_weight_excess_kg": 0.0,
                "raw_total_violations": 0,
                "raw_utilisation_pct": float(base_sum["utilisation_pct"]),
                "final_violations": 0,
                "support_mean": float(base_sum["support_mean"]),
                "support_min": float(base_sum["support_min"]),
                "t_candidates": 0.0,
                "t_qubo": 0.0,
                "t_solver": base_runtime,
                "t_repair": 0.0,
                "t_total": base_runtime,
                "n_vars": 0,
                "n_edges": 0,
                "density": 0.0,
                "exact_bound_pct": exact_bounds[inst_name],
                "gap_to_exact_bound_pct": exact_bounds[inst_name] - float(base_sum["utilisation_pct"]),
            }
        )

        variants_to_run: list[tuple[str, str, str]] = [
            ("hybrid_cold", "hybrid_cold", "sa"),
            ("hybrid_warm", "hybrid_warm", "sa"),
            ("hybrid_iter", "hybrid_iter", "sa"),
        ]
        if include_tabu:
            variants_to_run.append(("hybrid_tabu", "hybrid_cold", "tabu"))

        for method_label, variant_name, backend_name in variants_to_run:
            best_util_for_method = -1.0
            for seed in seeds:
                res = run_hybrid(
                    container,
                    packages,
                    variant=variant_name,
                    backend=backend_name,
                    seed=seed,
                    num_reads=num_reads,
                    k_repair=10,
                    k_per_box=40,
                    n_random_candidates=15 if args.quick else 30,
                    min_support=0.75,
                )
                sol_sum = summarise(res.solution, packages)
                raw_total_viol = (
                    res.raw_overlap_pairs
                    + res.raw_duplicate_boxes
                    + res.raw_unsupported_boxes
                    + (1 if res.raw_weight_excess_kg > 1e-9 else 0)
                )

                run_rows.append(
                    {
                        "instance": inst_name,
                        "method": method_label,
                        "backend": backend_name,
                        "seed": seed,
                        "min_support": 0.75,
                        "utilisation_pct": res.utilisation_pct,
                        "n_packed": res.n_packed,
                        "n_total": len(packages),
                        "total_weight_kg": float(sol_sum["total_weight_kg"]),
                        "raw_feasible_rate": res.raw_feasible_rate,
                        "raw_overlap_pairs": res.raw_overlap_pairs,
                        "raw_duplicate_boxes": res.raw_duplicate_boxes,
                        "raw_unsupported_boxes": res.raw_unsupported_boxes,
                        "raw_weight_excess_kg": res.raw_weight_excess_kg,
                        "raw_total_violations": raw_total_viol,
                        "raw_utilisation_pct": res.raw_utilisation_pct,
                        "final_violations": res.final_violations,
                        "support_mean": float(sol_sum["support_mean"]),
                        "support_min": float(sol_sum["support_min"]),
                        "t_candidates": res.t_candidates,
                        "t_qubo": res.t_qubo,
                        "t_solver": res.t_solver,
                        "t_repair": res.t_repair,
                        "t_total": res.t_total,
                        "n_vars": res.n_vars,
                        "n_edges": res.n_edges,
                        "density": res.density,
                        "exact_bound_pct": exact_bounds[inst_name],
                        "gap_to_exact_bound_pct": exact_bounds[inst_name] - res.utilisation_pct,
                    }
                )
                if res.utilisation_pct > best_util_for_method:
                    best_util_for_method = res.utilisation_pct
                    best_layouts[inst_name][method_label] = _serialize_solution(
                        res.solution, inst_name, method_label, res.utilisation_pct
                    )

    hybrid_df = pd.DataFrame(run_rows)
    hybrid_csv = results_dir / "hybrid_results.csv"
    hybrid_df.to_csv(hybrid_csv, index=False)

    # Build summary.csv grouped by (instance, method) plus exact row
    summary_rows: list[dict[str, object]] = []
    for inst_name in INSTANCES:
        ex = exact_rows_by_inst[inst_name]
        summary_rows.append(
            {
                "instance": inst_name,
                "method": "exact",
                "util_mean": float(ex["utilisation_pct"]),
                "util_std": 0.0,
                "util_best": float(ex["utilisation_pct"]),
                "packed_mean": float(ex["n_packed"]),
                "packed_best": int(ex["n_packed"]),
                "n_total": int(ex["n_total"]),
                "runtime_total_mean": float(ex["runtime_s"]),
                "runtime_solver_mean": float(ex["runtime_s"]),
                "raw_feasible_rate_mean": 1.0,
                "raw_violations_mean": 0.0,
                "final_violations": 0,
                "exact_bound_pct": float(ex["bound_pct"]),
                "gap_to_exact_bound_pct": float(ex["bound_pct"]) - float(ex["utilisation_pct"]),
            }
        )

        inst_df = hybrid_df[hybrid_df["instance"] == inst_name]
        for method_name in inst_df["method"].unique():
            sub = inst_df[inst_df["method"] == method_name]
            util_best = float(sub["utilisation_pct"].max())
            util_mean = float(sub["utilisation_pct"].mean())
            util_std = float(sub["utilisation_pct"].std(ddof=1)) if len(sub) > 1 else 0.0
            summary_rows.append(
                {
                    "instance": inst_name,
                    "method": method_name,
                    "util_mean": util_mean,
                    "util_std": util_std,
                    "util_best": util_best,
                    "packed_mean": float(sub["n_packed"].mean()),
                    "packed_best": int(sub["n_packed"].max()),
                    "n_total": int(sub["n_total"].iloc[0]),
                    "runtime_total_mean": float(sub["t_total"].mean()),
                    "runtime_solver_mean": float(sub["t_solver"].mean()),
                    "raw_feasible_rate_mean": float(sub["raw_feasible_rate"].mean()),
                    "raw_violations_mean": float(sub["raw_total_violations"].mean()),
                    "final_violations": int(sub["final_violations"].sum()),
                    "exact_bound_pct": exact_bounds[inst_name],
                    "gap_to_exact_bound_pct": exact_bounds[inst_name] - util_mean,
                }
            )

    summary_df = pd.DataFrame(summary_rows)
    summary_csv = results_dir / "summary.csv"
    summary_df.to_csv(summary_csv, index=False)

    layouts_json = results_dir / "best_solutions.json"
    layouts_json.write_text(json.dumps(best_layouts, indent=2) + "\n", encoding="utf-8", newline="\n")

    sol_dir = results_dir / "solutions"
    sol_dir.mkdir(parents=True, exist_ok=True)
    for inst_name, methods_map in best_layouts.items():
        for m_name, payload in methods_map.items():
            (sol_dir / f"{inst_name}_{m_name}.json").write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n"
            )

    print("\n=== Experiment Summary ===")
    print(summary_df.to_string(index=False))
    print(f"\nSaved: {hybrid_csv}, {summary_csv}, {layouts_json}, {sol_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
