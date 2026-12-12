"""Generate docs/results.md markdown tables directly from CSV result files."""

from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_tables(results_dir: Path) -> tuple[str, str, str, str]:
    """Return formatted markdown strings for Tables 1-4 built strictly from CSVs."""
    summary_df = pd.read_csv(results_dir / "summary.csv")
    emb_df = pd.read_csv(results_dir / "embedding.csv")
    sweep_df = pd.read_csv(results_dir / "lambda_sweep.csv")

    # Table 1: Main comparison
    t1_lines = [
        "| Instance | Method | Util Mean (%) | Util Std (%) | Util Best (%) | Packed (mean / best) | Total Time (s) | Solver Time (s) | Raw Viol. (mean) | Final Viol. |",
        "| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for _, r in summary_df.iterrows():
        t1_lines.append(
            f"| {r['instance']} | {r['method']} | {r['util_mean']:.2f} | {r['util_std']:.2f} | "
            f"{r['util_best']:.2f} | {r['packed_mean']:.1f} / {int(r['packed_best'])}/{int(r['n_total'])} | "
            f"{r['runtime_total_mean']:.3f} | {r['runtime_solver_mean']:.3f} | "
            f"{r['raw_violations_mean']:.2f} | {int(r['final_violations'])} |"
        )
    table1 = "\n".join(t1_lines)

    # Table 2: Gap to CP-SAT bound
    t2_lines = [
        "| Instance | Method | Util Mean (%) | Exact Bound (%) | Gap to Bound (%) | Raw Feas. Rate |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for _, r in summary_df.iterrows():
        t2_lines.append(
            f"| {r['instance']} | {r['method']} | {r['util_mean']:.2f} | "
            f"{r['exact_bound_pct']:.2f} | {r['gap_to_exact_bound_pct']:.2f} | "
            f"{r['raw_feasible_rate_mean'] * 100:.1f}% |"
        )
    table2 = "\n".join(t2_lines)

    # Table 3: QUBO sizes + Pegasus(16) embedding
    full_emb = emb_df[emb_df["kind"] == "full_qubo"]
    t3_lines = [
        "| Instance | n_vars | n_edges | Density | Pegasus(16) Success | Qubits Used | Max Chain | Mean Chain | Note |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- |",
    ]
    for _, r in full_emb.iterrows():
        t3_lines.append(
            f"| {r['instance']} | {int(r['n_vars'])} | {int(r['n_edges'])} | {r['density']:.4f} | "
            f"{bool(r['success'])} | {int(r['qubits_used'])} | {int(r['max_chain_len'])} | "
            f"{r['mean_chain_len']:.2f} | {r['note']} |"
        )
    table3 = "\n".join(t3_lines)

    # Table 4: Lambda sweep summary
    grp = (
        sweep_df.groupby(["instance", "penalty_mode", "lam_factor"], dropna=False)[
            ["raw_feasible_rate", "mean_raw_energy", "final_util_pct"]
        ]
        .mean()
        .reset_index()
    )
    t4_lines = [
        "| Instance | Mode | lam Factor | Raw Feasible Rate | Mean Raw Energy | Final Util (%) |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for _, r in grp.iterrows():
        lam_str = "per_edge" if pd.isna(r["lam_factor"]) else f"{r['lam_factor']:.2f}"
        t4_lines.append(
            f"| {r['instance']} | {r['penalty_mode']} | {lam_str} | "
            f"{r['raw_feasible_rate'] * 100:.1f}% | {r['mean_raw_energy']:.4f} | "
            f"{r['final_util_pct']:.2f} |"
        )
    table4 = "\n".join(t4_lines)

    return table1, table2, table3, table4


def main() -> int:
    results_dir = REPO_ROOT / "experiments" / "results"
    out_md = REPO_ROOT / "docs" / "results.md"
    table1, table2, table3, table4 = build_tables(results_dir)

    doc = "\n\n".join(
        [
            "# Experiment Results (Generated from CSVs)",
            "## Table 1: Main Comparison",
            table1,
            "## Table 2: Gap to Unsupported CP-SAT Bound",
            table2,
            "## Table 3: QUBO Sizes and Pegasus(16) Minor Embedding",
            table3,
            "## Table 4: Lambda Penalty Sweep Summary",
            table4,
            "",
        ]
    )
    out_md.write_text(doc, encoding="utf-8", newline="\n")
    print(f"Generated tables in: {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
