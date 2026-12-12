"""Run Extreme-Point baseline experiments across processed instances."""

from __future__ import annotations

import argparse
from datetime import datetime
from glob import glob
from pathlib import Path
import platform
import statistics
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.baseline import pack_extreme_point, pack_meta_baseline
from src.dataset import load_instance_json
from src.feasibility import check_solution
from src.metrics import summarise
from src.plots import plot_packing_png
from src.viz import plot_packing


def _resolve_instance_paths(patterns: list[str]) -> list[Path]:
    paths: list[Path] = []
    seen: set[Path] = set()
    for pat in patterns:
        matches = sorted(glob(pat))
        candidates = [Path(m) for m in matches] if matches else [Path(pat)]
        for p in candidates:
            resolved = p.resolve()
            if not p.exists():
                raise FileNotFoundError(f"Instance file not found: {p}")
            if resolved not in seen:
                seen.add(resolved)
                paths.append(p)
    return paths


def _figure_path(figures_dir: Path, instance_name: str, min_support: float) -> Path:
    if abs(min_support - 0.75) < 1e-9:
        return figures_dir / f"baseline_{instance_name}.html"
    if abs(min_support - 0.0) < 1e-9:
        return figures_dir / f"baseline_{instance_name}_nosupport.html"
    return figures_dir / f"baseline_{instance_name}_sup{min_support:.2f}.html"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run deterministic Extreme-Point baseline across processed instances."
    )
    parser.add_argument(
        "--instances",
        nargs="+",
        default=["data/processed/*.json"],
        help="Processed JSON instance paths or glob patterns.",
    )
    parser.add_argument(
        "--rules",
        nargs="+",
        default=["volume", "linf", "l1", "l2"],
        help="Sort rules to evaluate.",
    )
    parser.add_argument(
        "--min-support",
        nargs="+",
        type=float,
        default=[0.75, 0.0],
        help="Minimum base-support ratios to evaluate (0.75 is primary; 0.0 saved as _nosupport).",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=5,
        help="Number of timing repeats per (instance, min_support, rule) to verify determinism.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.repeats < 1:
        raise ValueError(f"--repeats must be >= 1, got {args.repeats}")

    instance_paths = _resolve_instance_paths(args.instances)
    rules = tuple(args.rules)
    support_settings = list(args.min_support)
    py_version = platform.python_version()
    timestamp = datetime.now().isoformat(timespec="seconds")

    results_dir = REPO_ROOT / "experiments" / "results"
    figures_dir = REPO_ROOT / "experiments" / "figures"
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []

    for min_support in support_settings:
        for inst_path in instance_paths:
            instance_name = inst_path.stem
            container, packages, _ = load_instance_json(inst_path)

            for rule in rules:
                runtimes: list[float] = []
                first_solution = None
                for rep in range(args.repeats):
                    sol = pack_extreme_point(
                        container, packages, sort_rule=rule, min_support=min_support
                    )
                    report = check_solution(sol, packages)
                    if not report.is_feasible:
                        raise RuntimeError(
                            f"INFEASIBLE solution for {instance_name} "
                            f"(min_support={min_support}, {rule}, repeat {rep}): {report}"
                        )
                    if first_solution is None:
                        first_solution = sol
                    elif sol.placements != first_solution.placements:
                        raise AssertionError(
                            f"Non-deterministic placements for {instance_name} "
                            f"(min_support={min_support}, {rule}, repeat {rep})"
                        )
                    runtimes.append(float(sol.metadata["runtime_s"]))

                assert first_solution is not None
                row: dict[str, object] = {
                    "instance": instance_name,
                    "min_support": float(min_support),
                }
                row.update(summarise(first_solution, packages))
                row["runtime_mean_s"] = statistics.mean(runtimes)
                row["runtime_min_s"] = min(runtimes)
                row["repeats"] = args.repeats
                row["python_version"] = py_version
                row["timestamp"] = timestamp
                rows.append(row)

            # Meta-baseline across all configured rules for this (instance, min_support)
            meta_runtimes: list[float] = []
            first_best = None
            for rep in range(args.repeats):
                best_sol, all_sols = pack_meta_baseline(
                    container, packages, rules=rules, min_support=min_support
                )
                report = check_solution(best_sol, packages)
                if not report.is_feasible:
                    raise RuntimeError(
                        f"INFEASIBLE meta solution for {instance_name} "
                        f"(min_support={min_support}, repeat {rep}): {report}"
                    )
                if first_best is None:
                    first_best = best_sol
                elif best_sol.placements != first_best.placements:
                    raise AssertionError(
                        f"Non-deterministic meta placements for {instance_name} "
                        f"(min_support={min_support}, repeat {rep})"
                    )
                meta_runtimes.append(sum(float(s.metadata["runtime_s"]) for s in all_sols))

            assert first_best is not None
            meta_row: dict[str, object] = {
                "instance": instance_name,
                "min_support": float(min_support),
            }
            meta_summary = summarise(first_best, packages)
            meta_summary["method"] = "meta"
            meta_summary["sort_rule"] = f"best:{first_best.metadata['sort_rule']}"
            meta_summary["runtime_s"] = statistics.mean(meta_runtimes)
            meta_row.update(meta_summary)
            meta_row["runtime_mean_s"] = statistics.mean(meta_runtimes)
            meta_row["runtime_min_s"] = min(meta_runtimes)
            meta_row["repeats"] = args.repeats
            meta_row["python_version"] = py_version
            meta_row["timestamp"] = timestamp
            rows.append(meta_row)

            fig_path = _figure_path(figures_dir, instance_name, min_support)
            sup_label = "primary, min_support=0.75" if abs(min_support - 0.75) < 1e-9 else f"min_support={min_support:.2f}"
            title_str = f"EP Baseline ({instance_name}, {sup_label}, best={first_best.metadata['sort_rule']})"
            plot_packing(
                first_best,
                packages,
                title=title_str,
                out_html=fig_path,
            )
            plot_packing_png(
                first_best,
                packages,
                title=title_str,
                path=fig_path.with_suffix(".png"),
            )

    df = pd.DataFrame(rows)
    csv_path = results_dir / "baseline_results.csv"
    df.to_csv(csv_path, index=False)

    display_cols = [
        "instance",
        "min_support",
        "method",
        "sort_rule",
        "n_packed",
        "n_total",
        "utilisation_pct",
        "upper_bound_pct",
        "gap_pct",
        "total_weight_kg",
        "weight_ok",
        "support_mean",
        "support_min",
        "runtime_min_s",
        "is_feasible",
    ]
    printable = df[display_cols].copy()
    printable["min_support"] = printable["min_support"].map(lambda v: f"{v:.2f}")
    for col in ("utilisation_pct", "upper_bound_pct", "gap_pct"):
        printable[col] = printable[col].map(lambda v: f"{v:.2f}")
    printable["total_weight_kg"] = printable["total_weight_kg"].map(lambda v: f"{v:.1f}")
    for col in ("support_mean", "support_min"):
        printable[col] = printable[col].map(lambda v: f"{v:.3f}")
    printable["runtime_min_s"] = printable["runtime_min_s"].map(lambda v: f"{v:.5f}")

    print("\n=== Extreme-Point Baseline Summary ===")
    print(printable.to_string(index=False))
    print(f"\nSaved CSV: {csv_path}")
    print(f"Saved 3D HTML figures to: {figures_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
