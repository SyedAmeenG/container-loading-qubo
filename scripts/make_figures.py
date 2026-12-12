"""Generate all Day 4 PNG figures and rotating GIFs strictly from CSV/JSON outputs."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.dataset import load_instance_json
from src.model import PackingSolution, Placement
from src.plots import (
    CB_PALETTE,
    HATCH_PATTERNS,
    draw_isometric_ax,
    make_rotating_gif,
    plot_packing_png,
    type_color_map,
)

INSTANCES = ("small", "medium", "large", "large_weight_stress")
CORE_METHODS = ("baseline_meta", "hybrid_cold", "hybrid_warm", "hybrid_iter")
METHOD_LABELS = {
    "baseline_meta": "Baseline (Meta)",
    "hybrid_cold": "Hybrid Cold (SA)",
    "hybrid_warm": "Hybrid Warm (SA)",
    "hybrid_iter": "Hybrid Iter (SA)",
    "hybrid_tabu": "Hybrid Cold (Tabu)",
}


def _load_best_solution(entry: dict, container) -> PackingSolution:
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
        for p in entry["placements"]
    ]
    return PackingSolution(container=container, placements=placements, method_name=entry["method"])


def plot_utilisation(summary_df: pd.DataFrame, out_path: Path) -> None:
    methods = [m for m in ("baseline_meta", "hybrid_cold", "hybrid_warm", "hybrid_iter", "hybrid_tabu") if m in summary_df["method"].values]
    x = np.arange(len(INSTANCES))
    width = 0.78 / len(methods)

    fig, ax = plt.subplots(figsize=(11, 5.8), dpi=200, facecolor="white")
    for idx, method in enumerate(methods):
        means, stds, bests = [], [], []
        for inst in INSTANCES:
            row = summary_df[(summary_df["instance"] == inst) & (summary_df["method"] == method)]
            if len(row) == 0:
                means.append(0.0)
                stds.append(0.0)
                bests.append(0.0)
            else:
                means.append(float(row["util_mean"].iloc[0]))
                stds.append(float(row["util_std"].iloc[0]))
                bests.append(float(row["util_best"].iloc[0]))

        offset = (idx - (len(methods) - 1) / 2.0) * width
        bars = ax.bar(
            x + offset,
            means,
            width=width * 0.92,
            yerr=stds,
            capsize=3,
            color=CB_PALETTE[idx],
            hatch=HATCH_PATTERNS[idx % len(HATCH_PATTERNS)],
            edgecolor="#222222",
            linewidth=0.7,
            label=METHOD_LABELS.get(method, method),
            alpha=0.9,
        )
        # Best-of-seeds diamond marker
        ax.scatter(
            x + offset,
            bests,
            marker="D",
            s=28,
            color="#111111",
            zorder=5,
            label="Best seed" if idx == 0 else None,
        )
        for bar, val in zip(bars, means):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                val + 1.2,
                f"{val:.1f}",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    # CP-SAT exact bound horizontal markers per instance
    for i, inst in enumerate(INSTANCES):
        ex_row = summary_df[(summary_df["instance"] == inst) & (summary_df["method"] == "exact")]
        if len(ex_row) > 0:
            bnd = float(ex_row["exact_bound_pct"].iloc[0])
            ax.hlines(
                bnd,
                i - 0.42,
                i + 0.42,
                colors="#D55E00",
                linestyles="--",
                linewidth=2.0,
                label="CP-SAT bound (no support)" if i == 0 else None,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(INSTANCES)
    ax.set_ylabel("Volume Utilisation (%)")
    ax.set_xlabel("Test Instance")
    ax.set_ylim(0, 112)
    ax.set_title("Container Volume Utilisation by Method (min_support = 0.75)")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, frameon=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_gap_to_bound(summary_df: pd.DataFrame, out_path: Path) -> None:
    methods = [m for m in ("baseline_meta", "hybrid_cold", "hybrid_warm", "hybrid_iter", "hybrid_tabu") if m in summary_df["method"].values]
    x = np.arange(len(INSTANCES))
    width = 0.78 / len(methods)

    fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=200, facecolor="white")
    for idx, method in enumerate(methods):
        gaps = []
        for inst in INSTANCES:
            row = summary_df[(summary_df["instance"] == inst) & (summary_df["method"] == method)]
            gaps.append(float(row["gap_to_exact_bound_pct"].iloc[0]) if len(row) else 0.0)
        offset = (idx - (len(methods) - 1) / 2.0) * width
        bars = ax.bar(
            x + offset,
            gaps,
            width=width * 0.92,
            color=CB_PALETTE[idx],
            hatch=HATCH_PATTERNS[idx % len(HATCH_PATTERNS)],
            edgecolor="#222222",
            linewidth=0.7,
            label=METHOD_LABELS.get(method, method),
        )
        for bar, val in zip(bars, gaps):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                val + 0.7,
                f"{val:.1f}",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(INSTANCES)
    ax.set_ylabel("Gap to CP-SAT Relaxation Bound (%)")
    ax.set_xlabel("Test Instance")
    ax.set_title("Gap to Unsupported CP-SAT Bound (Lower is Better)")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, frameon=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_raw_vs_repaired(hybrid_df: pd.DataFrame, out_path: Path) -> None:
    sub = hybrid_df[hybrid_df["method"].isin(["hybrid_cold", "hybrid_warm", "hybrid_iter"])]
    grouped = (
        sub.groupby(["instance", "method"])[["raw_feasible_rate", "raw_utilisation_pct", "utilisation_pct"]]
        .mean()
        .reset_index()
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), dpi=200, facecolor="white")
    methods = ["hybrid_cold", "hybrid_warm", "hybrid_iter"]
    x = np.arange(len(INSTANCES))
    width = 0.25

    for idx, m in enumerate(methods):
        rates = []
        raw_u = []
        rep_u = []
        for inst in INSTANCES:
            r = grouped[(grouped["instance"] == inst) & (grouped["method"] == m)]
            rates.append(float(r["raw_feasible_rate"].iloc[0]) * 100.0 if len(r) else 0.0)
            raw_u.append(float(r["raw_utilisation_pct"].iloc[0]) if len(r) else 0.0)
            rep_u.append(float(r["utilisation_pct"].iloc[0]) if len(r) else 0.0)
        offset = (idx - 1) * width
        ax1.bar(
            x + offset,
            rates,
            width=width * 0.9,
            color=CB_PALETTE[idx + 1],
            hatch=HATCH_PATTERNS[idx + 1],
            edgecolor="#222222",
            label=METHOD_LABELS[m],
        )
        ax2.bar(
            x + offset - width * 0.22,
            raw_u,
            width=width * 0.42,
            color=CB_PALETTE[idx + 1],
            alpha=0.45,
            edgecolor="#222222",
            hatch="..",
            label=f"{METHOD_LABELS[m]} (Raw)" if idx == 0 else None,
        )
        ax2.bar(
            x + offset + width * 0.22,
            rep_u,
            width=width * 0.42,
            color=CB_PALETTE[idx + 1],
            alpha=0.95,
            edgecolor="#222222",
            label=f"{METHOD_LABELS[m]} (Repaired)" if idx == 0 else None,
        )

    ax1.set_xticks(x)
    ax1.set_xticklabels(INSTANCES, rotation=15)
    ax1.set_ylabel("Raw Feasible Reads (%)")
    ax1.set_ylim(0, 108)
    ax1.set_title("Raw QUBO Feasibility Rate (Before Repair)")
    ax1.grid(axis="y", linestyle=":", alpha=0.4)
    ax1.legend(loc="best", frameon=True)

    ax2.set_xticks(x)
    ax2.set_xticklabels(INSTANCES, rotation=15)
    ax2.set_ylabel("Volume Utilisation (%)")
    ax2.set_title("Raw Lowest-Energy vs. Repaired Utilisation")
    ax2.grid(axis="y", linestyle=":", alpha=0.4)
    ax2.legend(loc="best", frameon=True)

    fig.suptitle("Effect of Repair Pipeline on Raw QUBO Samples", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_runtime(hybrid_df: pd.DataFrame, out_path: Path) -> None:
    sub = hybrid_df[hybrid_df["method"] != "baseline_meta"]
    grouped = (
        sub.groupby("method")[["t_candidates", "t_qubo", "t_solver", "t_repair"]]
        .mean()
        .reset_index()
    )
    methods = list(grouped["method"])
    x = np.arange(len(methods))
    components = [
        ("t_candidates", "Candidates", CB_PALETTE[0], ""),
        ("t_qubo", "QUBO build", CB_PALETTE[1], "//"),
        ("t_solver", "Solver", CB_PALETTE[2], "\\\\"),
        ("t_repair", "Repair", CB_PALETTE[3], ".."),
    ]

    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=200, facecolor="white")
    bottom = np.zeros(len(methods))
    for col, lbl, colr, hatch in components:
        vals = grouped[col].to_numpy(dtype=float)
        ax.bar(x, vals, bottom=bottom, width=0.55, color=colr, hatch=hatch, edgecolor="#222222", label=lbl)
        bottom += vals

    for idx, tot in enumerate(bottom):
        ax.text(idx, tot + 0.02 * max(bottom), f"{tot:.3f} s", ha="center", va="bottom", fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels([METHOD_LABELS.get(m, m) for m in methods])
    ax.set_ylabel("Mean Runtime per Run (s)")
    ax.set_title("Hybrid Pipeline Runtime Breakdown (Mean Across All Instances)")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    ax.legend(loc="upper left", frameon=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_lambda_sweep(sweep_df: pd.DataFrame, out_path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.0), dpi=200, facecolor="white")

    for idx, inst in enumerate(("medium", "large")):
        sub = sweep_df[sweep_df["instance"] == inst]
        g_df = (
            sub[sub["penalty_mode"] == "global"]
            .groupby("lam_factor")[["raw_feasible_rate", "final_util_pct"]]
            .agg(["mean", "std"])
            .reset_index()
        )
        pe_df = sub[sub["penalty_mode"] == "per_edge"]
        pe_rate = float(pe_df["raw_feasible_rate"].mean()) * 100.0
        pe_util = float(pe_df["final_util_pct"].mean())

        factors = g_df["lam_factor"].to_numpy()
        ax1.errorbar(
            factors,
            g_df[("raw_feasible_rate", "mean")] * 100.0,
            yerr=g_df[("raw_feasible_rate", "std")] * 100.0,
            marker="o" if idx == 0 else "s",
            color=CB_PALETTE[idx],
            linewidth=2,
            capsize=3,
            label=f"{inst} (global lam)",
        )
        ax1.axhline(
            pe_rate,
            color=CB_PALETTE[idx],
            linestyle="--",
            linewidth=1.5,
            label=f"{inst} (per_edge = {pe_rate:.1f}%)",
        )

        ax2.errorbar(
            factors,
            g_df[("final_util_pct", "mean")],
            yerr=g_df[("final_util_pct", "std")],
            marker="o" if idx == 0 else "s",
            color=CB_PALETTE[idx],
            linewidth=2,
            capsize=3,
            label=f"{inst} (global lam)",
        )
        ax2.axhline(
            pe_util,
            color=CB_PALETTE[idx],
            linestyle="--",
            linewidth=1.5,
            label=f"{inst} (per_edge = {pe_util:.2f}%)",
        )

    ax1.set_xlabel("Global Penalty Factor (lam / max(w))")
    ax1.set_ylabel("Raw Feasible Rate (%)")
    ax1.set_title("Raw Feasibility vs. Penalty Factor")
    ax1.grid(True, linestyle=":", alpha=0.4)
    ax1.legend(loc="best", frameon=True, fontsize=8)

    ax2.set_xlabel("Global Penalty Factor (lam / max(w))")
    ax2.set_ylabel("Final Repaired Utilisation (%)")
    ax2.set_title("Final Utilisation vs. Penalty Factor")
    ax2.grid(True, linestyle=":", alpha=0.4)
    ax2.legend(loc="best", frameon=True, fontsize=8)

    fig.suptitle("MWIS Penalty Sweep (5 Seeds, medium & large)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_embedding(emb_df: pd.DataFrame, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=200, facecolor="white")

    sub = emb_df[(emb_df["kind"] == "induced_subgraph") & (emb_df["success"] == True)]
    for idx, inst in enumerate(("medium", "large")):
        inst_sub = sub[sub["instance"] == inst]
        if len(inst_sub) == 0:
            continue
        grp = inst_sub.groupby("subgraph_size")["max_chain_len"].agg(["mean", "max"]).reset_index()
        ax.plot(
            grp["subgraph_size"],
            grp["mean"],
            marker="o" if idx == 0 else "s",
            color=CB_PALETTE[idx],
            linewidth=2,
            label=f"{inst} induced subgraphs (mean max-chain)",
        )
        ax.fill_between(
            grp["subgraph_size"],
            grp["mean"],
            grp["max"],
            color=CB_PALETTE[idx],
            alpha=0.18,
        )

    full = emb_df[emb_df["kind"] == "full_qubo"]
    failed_full_labels: list[str] = []
    for idx, (_, row) in enumerate(full.iterrows()):
        if bool(row["success"]):
            ax.scatter(
                [int(row["n_vars"])],
                [int(row["max_chain_len"])],
                marker="*",
                s=180,
                color=CB_PALETTE[(idx + 2) % len(CB_PALETTE)],
                edgecolor="#111111",
                zorder=6,
                label=f"Full {row['instance']} ({int(row['n_vars'])} vars, chain={int(row['max_chain_len'])})",
            )
        else:
            failed_full_labels.append(f"{row['instance']} ({int(row['n_vars'])} vars)")

    failed_sub = emb_df[(emb_df["kind"] == "induced_subgraph") & (emb_df["success"] == False)]
    if len(failed_sub) > 0:
        min_fail = int(failed_sub["subgraph_size"].min())
        ax.axvline(
            min_fail,
            color="#D55E00",
            linestyle="--",
            linewidth=1.5,
            label=f"Subgraphs >= {min_fail} vars failed (timeout)",
        )

    if failed_full_labels:
        ax.text(
            0.02,
            0.62,
            "Full QUBOs failed within 120s:\n" + "\n".join(f"• {lbl}" for lbl in failed_full_labels),
            transform=ax.transAxes,
            fontsize=8,
            bbox={"boxstyle": "round,pad=0.4", "facecolor": "#FFF4E6", "edgecolor": "#D55E00"},
        )

    ax.set_xlabel("Logical QUBO Variables (Subgraph Size)")
    ax.set_ylabel("Max Chain Length on Pegasus(16)")
    ax.set_title("D-Wave Pegasus(16) Minor-Embedding Chain Scaling")
    ax.grid(True, linestyle=":", alpha=0.4)
    ax.legend(loc="upper left", frameon=True, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_compare_layouts(
    inst_name: str,
    container,
    packages,
    base_sol: PackingSolution,
    best_hybrid_sol: PackingSolution,
    out_path: Path,
) -> None:
    import matplotlib.patches as mpatches

    cmap = type_color_map(packages)
    fig = plt.figure(figsize=(13.5, 9.2), dpi=200, facecolor="white")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.2, 1.0], hspace=0.30, wspace=0.22)

    for row_idx, (sol, label_prefix) in enumerate(
        [(base_sol, "Baseline Meta"), (best_hybrid_sol, best_hybrid_sol.method_name)]
    ):
        util = (sum(p.volume for p in sol.placements) / container.volume) * 100.0
        ax3d = fig.add_subplot(gs[row_idx, 0], projection="3d")
        draw_isometric_ax(
            ax3d,
            sol,
            cmap,
            elev=24.0,
            azim=-55.0,
            subtitle=f"{label_prefix} (3D) | Util: {util:.2f}% | Packed: {len(sol.placements)}/{len(packages)}",
        )
        ax_top = fig.add_subplot(gs[row_idx, 1])
        for pl in sorted(sol.placements, key=lambda p: (p.z, p.z2)):
            color = cmap.get(pl.package_id.split("-", 1)[0], "#0072B2")
            rect = mpatches.Rectangle(
                (pl.x, pl.y), pl.dx, pl.dy, facecolor=color, edgecolor="#1A1A1A", linewidth=0.8, alpha=0.82
            )
            ax_top.add_patch(rect)
            ax_top.text(
                pl.x + pl.dx / 2.0,
                pl.y + pl.dy / 2.0,
                pl.package_id,
                ha="center",
                va="center",
                fontsize=6.5,
                color="#111111" if sum(int(color[1+2*i:3+2*i], 16) * w for i, w in enumerate((0.299, 0.587, 0.114))) / 255.0 >= 0.55 else "#ffffff",
                weight="bold",
            )
        ax_top.set_xlim(0, container.length)
        ax_top.set_ylim(0, container.width)
        ax_top.set_aspect("equal", adjustable="box")
        ax_top.set_xlabel("X Length (cm)")
        ax_top.set_ylabel("Y Width (cm)")
        ax_top.set_title(f"{label_prefix} (Top-Down X-Y)", fontsize=10)
        ax_top.grid(True, linestyle=":", alpha=0.35)

    fig.suptitle(f"Layout Comparison — {inst_name} (min_support = 0.75)", fontsize=12, fontweight="bold")
    fig.subplots_adjust(top=0.91, bottom=0.07, left=0.05, right=0.97)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    results_dir = REPO_ROOT / "experiments" / "results"
    figures_dir = REPO_ROOT / "experiments" / "figures"
    processed_dir = REPO_ROOT / "data" / "processed"
    figures_dir.mkdir(parents=True, exist_ok=True)

    summary_df = pd.read_csv(results_dir / "summary.csv")
    hybrid_df = pd.read_csv(results_dir / "hybrid_results.csv")
    sweep_df = pd.read_csv(results_dir / "lambda_sweep.csv")
    emb_df = pd.read_csv(results_dir / "embedding.csv")
    layouts_data = json.loads((results_dir / "best_solutions.json").read_text(encoding="utf-8"))

    plot_utilisation(summary_df, figures_dir / "fig_utilisation.png")
    plot_gap_to_bound(summary_df, figures_dir / "fig_gap_to_bound.png")
    plot_raw_vs_repaired(hybrid_df, figures_dir / "fig_raw_vs_repaired.png")
    plot_runtime(hybrid_df, figures_dir / "fig_runtime.png")
    plot_lambda_sweep(sweep_df, figures_dir / "fig_lambda_sweep.png")
    plot_embedding(emb_df, figures_dir / "fig_embedding.png")

    for inst_name in INSTANCES:
        container, packages, _ = load_instance_json(processed_dir / f"{inst_name}.json")
        inst_layouts = layouts_data[inst_name]
        base_sol = _load_best_solution(inst_layouts["baseline_meta"], container)
        plot_packing_png(
            base_sol,
            packages,
            title=f"{inst_name} — baseline_meta (min_support=0.75)",
            path=figures_dir / f"packing_{inst_name}_baseline.png",
        )

        # Pick best hybrid variant for this instance
        hybrid_keys = [k for k in inst_layouts.keys() if k != "baseline_meta"]
        best_h_key = max(
            hybrid_keys,
            key=lambda k: (inst_layouts[k]["utilisation_pct"], inst_layouts[k]["n_packed"]),
        )
        best_h_sol = _load_best_solution(inst_layouts[best_h_key], container)
        overall_best = (
            best_h_sol
            if inst_layouts[best_h_key]["utilisation_pct"] >= inst_layouts["baseline_meta"]["utilisation_pct"]
            else base_sol
        )
        plot_packing_png(
            overall_best,
            packages,
            title=f"{inst_name} — Best ({overall_best.method_name}, min_support=0.75)",
            path=figures_dir / f"packing_{inst_name}_best.png",
        )
        plot_compare_layouts(
            inst_name,
            container,
            packages,
            base_sol,
            best_h_sol,
            figures_dir / f"compare_layouts_{inst_name}.png",
        )

        # Rotating GIF (24 frames, 8 fps) for small and large only
        if inst_name in ("small", "large"):
            make_rotating_gif(
                overall_best,
                packages,
                title=f"{inst_name} ({overall_best.method_name})",
                path=figures_dir / f"rotate_{inst_name}.gif",
                n_frames=24,
                fps=8,
            )

    print(f"All Day 4 figures generated in: {figures_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
