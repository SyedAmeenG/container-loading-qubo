"""Tests verifying Stage A experiment CSVs and per-(instance, method) solution JSONs."""

import json
from pathlib import Path

import pandas as pd

from src.baseline import placement_support_ratio
from src.dataset import load_instance_json
from src.feasibility import check_solution
from src.model import PackingSolution, Placement

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "experiments" / "results"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
SOLUTIONS_DIR = RESULTS_DIR / "solutions"


def test_experiment_csvs_exist_and_valid() -> None:
    for fname in (
        "baseline_results.csv",
        "exact_results.csv",
        "hybrid_results.csv",
        "summary.csv",
        "lambda_sweep.csv",
        "embedding.csv",
    ):
        path = RESULTS_DIR / fname
        assert path.exists(), f"Missing CSV: {path}"
        df = pd.read_csv(path)
        assert len(df) > 0

    hybrid_df = pd.read_csv(RESULTS_DIR / "hybrid_results.csv")
    assert (hybrid_df["final_violations"] == 0).all()
    assert (hybrid_df["support_min"] + 1e-9 >= 0.75).all()
    stoch = hybrid_df[hybrid_df["method"] != "baseline_meta"]
    assert {0, 1, 2, 3, 4}.issubset(set(stoch["seed"].unique()))

    summary_df = pd.read_csv(RESULTS_DIR / "summary.csv")
    assert (summary_df["final_violations"] == 0).all()


def test_saved_solution_jsons_pass_check_solution_and_support() -> None:
    json_files = sorted(SOLUTIONS_DIR.glob("*.json"))
    assert len(json_files) >= 16  # 4 instances x (baseline_meta + 3+ hybrid variants)

    for jpath in json_files:
        data = json.loads(jpath.read_text(encoding="utf-8"))
        inst_name = data["instance"]
        container, packages, _ = load_instance_json(PROCESSED_DIR / f"{inst_name}.json")
        placements = [
            Placement(
                package_id=p["package_id"],
                x=int(p["x"]),
                y=int(p["y"]),
                z=int(p["z"]),
                dx=int(p["dx"]),
                dy=int(p["dy"]),
                dz=int(p["dz"]),
            )
            for p in data["placements"]
        ]
        sol = PackingSolution(container=container, placements=placements, method_name=data["method"])
        report = check_solution(sol, packages)
        assert report.is_feasible is True, f"{jpath.name} infeasible: {report}"
        for idx, pl in enumerate(placements):
            sup = placement_support_ratio(pl, placements[:idx] + placements[idx + 1 :])
            assert sup + 1e-9 >= 0.75, f"{jpath.name} box {pl.package_id} support {sup:.3f} < 0.75"
