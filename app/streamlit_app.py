"""7-page Streamlit explorer for 3D Container-Loading Optimisation."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.baseline import pack_meta_baseline, placement_support_ratio
from src.dataset import load_instance_json
from src.feasibility import check_solution
from src.hybrid import run_hybrid
from src.model import PackingSolution, Placement
from src.viz import build_packing_figure

RESULTS_DIR = REPO_ROOT / "experiments" / "results"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
SOLUTIONS_DIR = RESULTS_DIR / "solutions"
DOCS_DIR = REPO_ROOT / "docs"
INSTANCES = ("small", "medium", "large", "large_weight_stress")
PAGES = (
    "Overview",
    "Results",
    "3D Layout Viewer",
    "Live Run",
    "Penalty Sweep",
    "Hardware Readiness",
    "About",
)


st.set_page_config(
    page_title="3D Container-Loading PoC",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_csv_safe(name: str, generator_cmd: str) -> pd.DataFrame | None:
    path = RESULTS_DIR / name
    if not path.exists():
        st.warning(
            f"Missing `{path.relative_to(REPO_ROOT)}`. Generate it with:\n\n`{generator_cmd}`"
        )
        return None
    return pd.read_csv(path)


@st.cache_data
def _cached_live_run(
    inst_name: str,
    k_per_box: int,
    num_reads: int,
    seed: int,
    alpha: float,
    penalty_mode: str,
    warm_start: bool,
    solver_backend: str,
) -> dict:
    container, packages, _ = load_instance_json(PROCESSED_DIR / f"{inst_name}.json")
    base_sol, _ = pack_meta_baseline(container, packages, min_support=0.75)
    base_rep = check_solution(base_sol, packages)

    variant = "hybrid_warm" if warm_start else "hybrid_cold"
    res = run_hybrid(
        container,
        packages,
        variant=variant,
        backend=solver_backend,
        seed=seed,
        num_reads=num_reads,
        k_per_box=k_per_box,
        n_random_candidates=15,
        min_support=0.75,
        penalty_mode=penalty_mode,
        alpha=alpha,
        num_sweeps=400,
    )
    final_rep = check_solution(res.solution, packages)
    return {
        "instance": inst_name,
        "container": container,
        "packages": packages,
        "baseline_util_pct": base_rep.utilisation_pct,
        "baseline_n_packed": base_rep.n_packed,
        "hybrid_solution": res.solution,
        "utilisation_pct": res.utilisation_pct,
        "n_packed": res.n_packed,
        "raw_feasible_rate": res.raw_feasible_rate,
        "raw_overlap_pairs": res.raw_overlap_pairs,
        "raw_duplicate_boxes": res.raw_duplicate_boxes,
        "raw_unsupported_boxes": res.raw_unsupported_boxes,
        "raw_weight_excess_kg": res.raw_weight_excess_kg,
        "final_violations": res.final_violations,
        "t_candidates": res.t_candidates,
        "t_qubo": res.t_qubo,
        "t_solver": res.t_solver,
        "t_repair": res.t_repair,
        "t_total": res.t_total,
        "report": final_rep,
    }


def _render_header_metrics(summary_df: pd.DataFrame | None, selected_inst: str) -> None:
    st.info("Research prototype - simulated annealing, no quantum hardware, no advantage claimed.")
    c1, c2, c3 = st.columns(3)
    if summary_df is None:
        c1.metric("Best Baseline (%)", "N/A")
        c2.metric("Best Hybrid (%)", "N/A")
        c3.metric("CP-SAT Bound (%)", "N/A")
        return

    sub = summary_df[summary_df["instance"] == selected_inst]
    base_row = sub[sub["method"] == "baseline_meta"]
    hyb_rows = sub[~sub["method"].isin(["baseline_meta", "exact"])]
    ex_row = sub[sub["method"] == "exact"]

    base_val = f"{float(base_row['util_best'].iloc[0]):.2f}%" if len(base_row) else "N/A"
    hyb_val = f"{float(hyb_rows['util_best'].max()):.2f}%" if len(hyb_rows) else "N/A"
    bnd_val = f"{float(ex_row['exact_bound_pct'].iloc[0]):.2f}%" if len(ex_row) else "N/A"

    c1.metric(f"Best Baseline ({selected_inst})", base_val)
    c2.metric(f"Best Hybrid ({selected_inst})", hyb_val)
    c3.metric(f"CP-SAT Bound ({selected_inst})", bnd_val)


def _page_overview() -> None:
    st.header("Overview")
    st.markdown(
        """
        This prototype compares a deterministic **Extreme-Point (EP)** constructive heuristic against a
        **candidate-graph Maximum-Weight Independent Set (MWIS) QUBO** solved with simulated annealing /
        tabu search and a **6-stage deterministic repair** pipeline.

        - **Container:** `590 x 235 x 239 cm` (`33.14 m³`), default payload `21,700 kg` (`12,000 kg` on `large_weight_stress`).
        - **Primary constraints:** Integer-cm geometry, orientation flags, strict non-overlap, payload limit, and `min_support >= 0.75`.
        """
    )

    rows = []
    for inst in INSTANCES:
        path = PROCESSED_DIR / f"{inst}.json"
        if path.exists():
            c, pkgs, prov = load_instance_json(path)
            tot_v = sum(p.volume for p in pkgs) / 1e6
            tot_w = sum(p.weight for p in pkgs)
            rows.append(
                {
                    "instance": inst,
                    "source": Path(str(prov.get("source_file", ""))).name,
                    "n_boxes": len(pkgs),
                    "scale_factor": prov.get("scale_factor", ""),
                    "total_vol_m3": round(tot_v, 3),
                    "fill_pct": round(tot_v / c.volume_m3 * 100.0, 2),
                    "total_weight_kg": round(tot_w, 2),
                    "max_payload_kg": c.max_weight,
                }
            )
    if rows:
        st.subheader("Processed Benchmark Instances")
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.warning("Processed instances missing. Run `python scripts/build_datasets.py`.")

    st.subheader("Hybrid Pipeline Architecture")
    st.code(
        "OR-Library JSON -> [4 EP rules + 30 random EP traces (support >= 0.75)]\n"
        "                -> Deduplicated K<=40 candidates/box + NumPy conflict graph\n"
        "                -> MWIS QUBO: E(x) = -sum w_i x_i + sum lam_ij x_i x_j\n"
        "                -> SA / Tabu (100 reads) -> Repair top-10 distinct reads\n"
        "                -> check_solution() + support >= 0.75 verified",
        language="text",
    )


def _page_results(summary_df: pd.DataFrame | None, selected_inst: str) -> None:
    st.header("Results")
    if summary_df is None:
        return
    hybrid_df = _load_csv_safe("hybrid_results.csv", "python -m scripts.run_experiments")
    if hybrid_df is None:
        return

    st.subheader(f"Table 1 & Table 2 — {selected_inst}")
    sub = summary_df[summary_df["instance"] == selected_inst]
    st.dataframe(sub, use_container_width=True, hide_index=True)

    st.subheader("Utilisation Comparison Across All Instances (with std over 5 seeds)")
    plot_df = summary_df[summary_df["method"] != "exact"]
    fig = go.Figure()
    for method in plot_df["method"].unique():
        m_df = plot_df[plot_df["method"] == method]
        fig.add_trace(
            go.Bar(
                name=method,
                x=m_df["instance"],
                y=m_df["util_mean"],
                error_y={"type": "data", "array": m_df["util_std"], "visible": True},
            )
        )
    fig.update_layout(barmode="group", yaxis_title="Volume Utilisation (%)", xaxis_title="Instance")
    st.plotly_chart(fig, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Runtime Breakdown (Selected Instance)")
        rt_df = hybrid_df[(hybrid_df["instance"] == selected_inst) & (hybrid_df["method"] != "baseline_meta")]
        if len(rt_df):
            rt_mean = rt_df.groupby("method")[["t_candidates", "t_qubo", "t_solver", "t_repair"]].mean().reset_index()
            fig_rt = go.Figure()
            for col in ("t_candidates", "t_qubo", "t_solver", "t_repair"):
                fig_rt.add_trace(go.Bar(name=col, x=rt_mean["method"], y=rt_mean[col]))
            fig_rt.update_layout(barmode="stack", yaxis_title="Seconds")
            st.plotly_chart(fig_rt, use_container_width=True)

    with c2:
        st.subheader("Raw vs. Repaired Utilisation")
        rv_df = hybrid_df[(hybrid_df["instance"] == selected_inst) & (hybrid_df["method"] != "baseline_meta")]
        if len(rv_df):
            rv_mean = rv_df.groupby("method")[["raw_utilisation_pct", "utilisation_pct"]].mean().reset_index()
            fig_rv = go.Figure(
                data=[
                    go.Bar(name="Raw (pre-repair)", x=rv_mean["method"], y=rv_mean["raw_utilisation_pct"]),
                    go.Bar(name="Repaired (final)", x=rv_mean["method"], y=rv_mean["utilisation_pct"]),
                ]
            )
            fig_rv.update_layout(barmode="group", yaxis_title="Utilisation (%)")
            st.plotly_chart(fig_rv, use_container_width=True)

    st.download_button(
        "Download summary.csv",
        data=summary_df.to_csv(index=False),
        file_name="summary.csv",
        mime="text/csv",
    )


def _load_saved_solution(inst: str, method: str):
    sol_path = SOLUTIONS_DIR / f"{inst}_{method}.json"
    inst_path = PROCESSED_DIR / f"{inst}.json"
    if not sol_path.exists() or not inst_path.exists():
        return None, None, None
    container, packages, _ = load_instance_json(inst_path)
    data = json.loads(sol_path.read_text(encoding="utf-8"))
    pls = [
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
    return PackingSolution(container=container, placements=pls, method_name=method), packages, data


def _page_3d_viewer(selected_inst: str) -> None:
    st.header("3D Layout Viewer")
    if not SOLUTIONS_DIR.exists() or not list(SOLUTIONS_DIR.glob(f"{selected_inst}_*.json")):
        st.warning(
            "Saved layout JSONs not found in `experiments/results/solutions/`. "
            "Run `python -m scripts.run_experiments`."
        )
        return

    avail_methods = sorted(
        p.stem.replace(f"{selected_inst}_", "", 1)
        for p in SOLUTIONS_DIR.glob(f"{selected_inst}_*.json")
    )
    col_a, col_b = st.columns([2, 1])
    method_a = col_a.selectbox("Primary Method", avail_methods, index=0)
    compare = col_b.checkbox("Side-by-side compare", value=False)

    sol_a, pkgs_a, _ = _load_saved_solution(selected_inst, method_a)
    if sol_a is None or pkgs_a is None:
        st.warning("Could not load selected layout.")
        return

    if compare and len(avail_methods) > 1:
        default_b = 1 if avail_methods[0] == method_a else 0
        method_b = st.selectbox("Compare Against", avail_methods, index=default_b)
        sol_b, pkgs_b, _ = _load_saved_solution(selected_inst, method_b)
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                build_packing_figure(sol_a, pkgs_a, f"{selected_inst} — {method_a}"),
                use_container_width=True,
            )
        with c2:
            if sol_b is not None and pkgs_b is not None:
                st.plotly_chart(
                    build_packing_figure(sol_b, pkgs_b, f"{selected_inst} — {method_b}"),
                    use_container_width=True,
                )
    else:
        st.plotly_chart(
            build_packing_figure(sol_a, pkgs_a, f"{selected_inst} — {method_a}"),
            use_container_width=True,
        )


def _page_live_run(selected_inst: str) -> None:
    st.header("Live Run")
    if not (PROCESSED_DIR / f"{selected_inst}.json").exists():
        st.warning("Processed dataset missing. Run `python scripts/build_datasets.py`.")
        return

    c1, c2, c3, c4 = st.columns(4)
    k_per_box = c1.slider("K per box", min_value=5, max_value=40, value=20, step=5)
    num_reads = c2.slider("num_reads (<= 500)", min_value=10, max_value=500, value=50, step=10)
    seed = c3.number_input("Seed", min_value=0, max_value=999, value=0, step=1)
    alpha = c4.number_input("Alpha (z bias)", min_value=0.0, max_value=0.2, value=0.02, step=0.01)

    c5, c6, c7 = st.columns(3)
    penalty_mode = c5.selectbox("Penalty mode", ["per_edge", "global"], index=0)
    warm_start = c6.checkbox("Warm start from baseline", value=False)
    solver_backend = c7.selectbox("Solver backend", ["sa", "tabu"], index=0)

    if st.button("Run", type="primary"):
        with st.spinner("Running baseline + hybrid QUBO pipeline..."):
            out = _cached_live_run(
                selected_inst,
                int(k_per_box),
                int(num_reads),
                int(seed),
                float(alpha),
                penalty_mode,
                bool(warm_start),
                solver_backend,
            )
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Baseline Util", f"{out['baseline_util_pct']:.2f}%")
        m2.metric("Hybrid Util", f"{out['utilisation_pct']:.2f}%")
        m3.metric("Packed", f"{out['n_packed']}/{len(out['packages'])}")
        m4.metric("Raw Feas. Rate", f"{out['raw_feasible_rate'] * 100:.1f}%")

        st.write(
            f"**Raw violations before repair:** overlaps={out['raw_overlap_pairs']}, "
            f"duplicates={out['raw_duplicate_boxes']}, unsupported={out['raw_unsupported_boxes']}, "
            f"weight_excess={out['raw_weight_excess_kg']:.2f} kg | "
            f"**Final violations:** {out['final_violations']}"
        )
        st.write(
            f"**Timing split (s):** candidates={out['t_candidates']:.3f}, "
            f"qubo={out['t_qubo']:.3f}, solver={out['t_solver']:.3f}, "
            f"repair={out['t_repair']:.3f}, total={out['t_total']:.3f}"
        )
        rep = out["report"]
        st.success(
            f"Validator `check_solution`: is_feasible={rep.is_feasible}, "
            f"weight_ok={rep.weight_ok}, total_weight={rep.total_weight:.2f} kg"
        )
        st.plotly_chart(
            build_packing_figure(out["hybrid_solution"], out["packages"], f"Live Run ({selected_inst})"),
            use_container_width=True,
        )


def _page_penalty_sweep() -> None:
    st.header("Penalty Sweep")
    df = _load_csv_safe("lambda_sweep.csv", "python -m scripts.run_lambda_sweep")
    if df is None:
        return
    grp = (
        df.groupby(["instance", "penalty_mode", "lam_factor"], dropna=False)[
            ["raw_feasible_rate", "mean_raw_energy", "final_util_pct"]
        ]
        .mean()
        .reset_index()
    )
    fig = go.Figure()
    for inst in grp["instance"].unique():
        sub = grp[(grp["instance"] == inst) & (grp["penalty_mode"] == "global")]
        fig.add_trace(
            go.Scatter(
                x=sub["lam_factor"],
                y=sub["final_util_pct"],
                mode="lines+markers",
                name=f"{inst} (global)",
            )
        )
    fig.update_layout(xaxis_title="lam / max(w)", yaxis_title="Final Repaired Utilisation (%)")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(grp, use_container_width=True, hide_index=True)


def _page_hardware_readiness() -> None:
    st.header("Hardware Readiness (`Pegasus(16)`)")
    df = _load_csv_safe("embedding.csv", "python -m scripts.run_embedding")
    if df is None:
        return
    st.subheader("Full QUBOs")
    st.dataframe(df[df["kind"] == "full_qubo"], use_container_width=True, hide_index=True)

    sub = df[(df["kind"] == "induced_subgraph") & (df["success"] == True)]
    if len(sub):
        grp = sub.groupby(["instance", "subgraph_size"])["max_chain_len"].mean().reset_index()
        fig = go.Figure()
        for inst in grp["instance"].unique():
            isub = grp[grp["instance"] == inst]
            fig.add_trace(
                go.Scatter(x=isub["subgraph_size"], y=isub["max_chain_len"], mode="lines+markers", name=inst)
            )
        fig.update_layout(xaxis_title="Subgraph Variables", yaxis_title="Mean Max Chain Length")
        st.plotly_chart(fig, use_container_width=True)


def _page_about() -> None:
    st.header("About, Limitations & References")
    st.markdown(
        """
        ### Known Limitations
        - Single-container scope (`590 × 235 × 239 cm`, illustrative brief dimensions).
        - `min_support >= 0.75` is a geometric support proxy; load-bearing crush physics are out of scope.
        - CP-SAT ground truth (`src/exact.py`) omits support to remain a valid upper bound.
        - Candidate space is capped at `K = 40` EP placements per box.
        - Executed on classical SA/Tabu simulators and Qiskit `Statevector` (no physical QPU, no quantum advantage claimed).
        """
    )
    refs_path = DOCS_DIR / "references.md"
    if refs_path.exists():
        st.markdown(refs_path.read_text(encoding="utf-8"))


def main() -> None:
    st.sidebar.title("Navigation")
    page = st.sidebar.radio("Page", PAGES)
    selected_inst = st.sidebar.selectbox("Benchmark Instance", INSTANCES, index=0)

    summary_df = _load_csv_safe("summary.csv", "python -m scripts.run_experiments")
    _render_header_metrics(summary_df, selected_inst)

    if page == "Overview":
        _page_overview()
    elif page == "Results":
        _page_results(summary_df, selected_inst)
    elif page == "3D Layout Viewer":
        _page_3d_viewer(selected_inst)
    elif page == "Live Run":
        _page_live_run(selected_inst)
    elif page == "Penalty Sweep":
        _page_penalty_sweep()
    elif page == "Hardware Readiness":
        _page_hardware_readiness()
    elif page == "About":
        _page_about()


if __name__ == "__main__":
    main()
