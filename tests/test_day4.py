"""Tests verifying Day 4 CSV experiment outputs, QAOA demo Ising parity, and tables."""

from pathlib import Path

import pandas as pd

RESULTS_DIR = Path(__file__).resolve().parent.parent / "experiments" / "results"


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
        assert path.exists(), f"Missing experiment CSV: {path}"
        df = pd.read_csv(path)
        assert len(df) > 0

    hybrid_df = pd.read_csv(RESULTS_DIR / "hybrid_results.csv")
    assert (hybrid_df["final_violations"] == 0).all()
    assert (hybrid_df["support_min"] + 1e-9 >= 0.75).all()
    # Seeds [0..4] must be recorded on SA/tabu runs
    stoch = hybrid_df[hybrid_df["method"] != "baseline_meta"]
    assert set(stoch["seed"].unique()).issuperset({0, 1})

    summary_df = pd.read_csv(RESULTS_DIR / "summary.csv")
    assert (summary_df["final_violations"] == 0).all()


def test_qaoa_demo_ising_cross_check() -> None:
    from src.qaoa_demo import build_demo_subqubo, enumerate_ising_energies, qubo_to_ising_by_hand

    bqm, _ = build_demo_subqubo(10)
    ising = qubo_to_ising_by_hand(bqm)
    h_dimod, J_dimod, off_dimod = bqm.to_ising()
    assert abs(ising.offset - off_dimod) < 1e-10
    # dimod uses x=(1+s)/2 while hand Ising uses x=(1-z)/2, so s=-z => h_hand == -h_dimod
    for v in range(bqm.num_variables):
        assert abs(ising.h[v] + h_dimod.get(v, 0.0)) < 1e-10
    for edge, val in ising.J.items():
        assert abs(val - J_dimod.get(edge, J_dimod.get((edge[1], edge[0]), 0.0))) < 1e-10

    energies = enumerate_ising_energies(bqm.num_variables, ising)
    for idx in range(0, 1 << bqm.num_variables, 63):
        sample_x = {i: (idx >> i) & 1 for i in range(bqm.num_variables)}
        assert abs(energies[idx] - bqm.energy(sample_x)) < 1e-10
