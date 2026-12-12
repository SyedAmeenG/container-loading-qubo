"""Hardware readiness: QUBO sizes and minor embedding onto D-Wave Pegasus(16)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import time

import dwave_networkx as dnx
import minorminer
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.candidates import generate_candidates
from src.dataset import load_instance_json
from src.qubo import build_mwis_qubo

INSTANCES = ("small", "medium", "large", "large_weight_stress")
SUBGRAPH_SIZES = [20, 40, 60, 80, 100, 150, 200]


def _embed_graph(
    edges: list[tuple[int, int]],
    n_nodes: int,
    target_graph,
    timeout_s: float,
    seed: int,
) -> dict[str, object]:
    """Attempt minorminer embedding and report success, qubits, and chain lengths."""
    if n_nodes == 0:
        return {
            "success": True,
            "qubits_used": 0,
            "max_chain_len": 0,
            "mean_chain_len": 0.0,
            "embed_time_s": 0.0,
            "note": "empty graph",
        }
    # Ensure isolated nodes are represented via self-loops or node list
    source_edges = list(edges) + [(i, i) for i in range(n_nodes)]
    t0 = time.perf_counter()
    try:
        emb = minorminer.find_embedding(
            source_edges,
            target_graph.edges(),
            timeout=int(max(1, round(timeout_s))),
            random_seed=int(seed),
            verbose=0,
        )
        dt = time.perf_counter() - t0
        if not emb or len(emb) < n_nodes:
            return {
                "success": False,
                "qubits_used": 0,
                "max_chain_len": 0,
                "mean_chain_len": 0.0,
                "embed_time_s": dt,
                "note": f"embedding incomplete ({len(emb)}/{n_nodes} nodes mapped within {timeout_s}s)",
            }
        chain_lens = [len(chain) for chain in emb.values()]
        return {
            "success": True,
            "qubits_used": sum(chain_lens),
            "max_chain_len": max(chain_lens),
            "mean_chain_len": sum(chain_lens) / len(chain_lens),
            "embed_time_s": dt,
            "note": "ok",
        }
    except Exception as exc:
        dt = time.perf_counter() - t0
        return {
            "success": False,
            "qubits_used": 0,
            "max_chain_len": 0,
            "mean_chain_len": 0.0,
            "embed_time_s": dt,
            "note": f"exception: {exc}",
        }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Assess Pegasus(16) minor embedding readiness.")
    parser.add_argument("--quick", action="store_true", help="Shorter timeout and 1 subgraph draw.")
    parser.add_argument("--timeout", type=float, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    timeout_s = args.timeout if args.timeout is not None else (10.0 if args.quick else 120.0)
    n_draws = 1 if args.quick else 3

    processed_dir = REPO_ROOT / "data" / "processed"
    out_csv = REPO_ROOT / "experiments" / "results" / "embedding.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    target_graph = dnx.pegasus_graph(16)
    rows: list[dict[str, object]] = []

    for inst_name in INSTANCES:
        container, packages, _ = load_instance_json(processed_dir / f"{inst_name}.json")
        cset = generate_candidates(container, packages, k_per_box=40, n_random=30, seed=0)
        qubo_model = build_mwis_qubo(cset)

        res_full = _embed_graph(
            cset.conflict_edges, qubo_model.n_vars, target_graph, timeout_s=timeout_s, seed=0
        )
        rows.append(
            {
                "instance": inst_name,
                "kind": "full_qubo",
                "subgraph_size": qubo_model.n_vars,
                "draw": 0,
                "n_vars": qubo_model.n_vars,
                "n_edges": qubo_model.n_edges,
                "density": qubo_model.density,
                **res_full,
            }
        )

        # Induced subgraphs on large (or each instance when sizes <= n_vars)
        if inst_name in ("medium", "large"):
            edge_set = set(cset.conflict_edges)
            for size in SUBGRAPH_SIZES:
                if size > qubo_model.n_vars:
                    continue
                for draw in range(n_draws):
                    rng = np.random.default_rng(1000 * draw + size)
                    chosen = sorted(rng.choice(qubo_model.n_vars, size=size, replace=False).tolist())
                    remap = {old: new for new, old in enumerate(chosen)}
                    sub_edges = [
                        (remap[u], remap[v])
                        for u in chosen
                        for v in chosen
                        if u < v and (u, v) in edge_set
                    ]
                    sub_density = (
                        (2.0 * len(sub_edges)) / (size * (size - 1)) if size >= 2 else 0.0
                    )
                    res_sub = _embed_graph(
                        sub_edges, size, target_graph, timeout_s=min(timeout_s, 30.0), seed=draw
                    )
                    rows.append(
                        {
                            "instance": inst_name,
                            "kind": "induced_subgraph",
                            "subgraph_size": size,
                            "draw": draw,
                            "n_vars": size,
                            "n_edges": len(sub_edges),
                            "density": sub_density,
                            **res_sub,
                        }
                    )

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    print("\n=== Pegasus(16) Embedding Summary ===")
    print(df[df["kind"] == "full_qubo"].to_string(index=False))
    print(f"\nSaved: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
