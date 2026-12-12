"""QAOA circuit interface demonstration on a 10-12 variable sub-QUBO (Statevector)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

import dimod
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from scipy.optimize import minimize

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.baseline import pack_meta_baseline
from src.candidates import generate_candidates
from src.dataset import load_instance_json
from src.plots import CB_PALETTE
from src.qubo import build_mwis_qubo


@dataclass(frozen=True)
class IsingModel:
    """Ising coefficients (h, J, offset) derived algebraically via x = (1 - z) / 2."""

    h: dict[int, float]
    J: dict[tuple[int, int], float]
    offset: float


def qubo_to_ising_by_hand(bqm: dimod.BinaryQuadraticModel) -> IsingModel:
    """Convert binary QUBO to Ising {+1, -1} by hand using x_i = (1 - z_i) / 2."""
    h: dict[int, float] = {int(v): 0.0 for v in bqm.variables}
    J: dict[tuple[int, int], float] = {}
    offset = float(bqm.offset)

    for v, q_ii in bqm.linear.items():
        vi = int(v)
        offset += 0.5 * float(q_ii)
        h[vi] -= 0.5 * float(q_ii)

    for (u, v), q_ij in bqm.quadratic.items():
        ui, vi = min(int(u), int(v)), max(int(u), int(v))
        val = float(q_ij)
        offset += 0.25 * val
        h[ui] -= 0.25 * val
        h[vi] -= 0.25 * val
        J[(ui, vi)] = J.get((ui, vi), 0.0) + 0.25 * val

    return IsingModel(h=h, J=J, offset=offset)


def build_qaoa_circuit(
    n_qubits: int,
    ising: IsingModel,
    gammas: np.ndarray,
    betas: np.ndarray,
) -> QuantumCircuit:
    """Build a p-layer QAOA QuantumCircuit with rz, rzz, and rx gates."""
    qc = QuantumCircuit(n_qubits)
    qc.h(range(n_qubits))
    for gamma, beta in zip(gammas, betas):
        for i, h_i in ising.h.items():
            if abs(h_i) > 1e-12:
                qc.rz(2.0 * float(gamma) * h_i, i)
        for (i, j), j_ij in ising.J.items():
            if abs(j_ij) > 1e-12:
                qc.rzz(2.0 * float(gamma) * j_ij, i, j)
        for i in range(n_qubits):
            qc.rx(2.0 * float(beta), i)
    return qc


def enumerate_ising_energies(n_qubits: int, ising: IsingModel) -> np.ndarray:
    """Compute exact energy for all 2^n computational basis states (Qiskit LSB order)."""
    n_states = 1 << n_qubits
    idx = np.arange(n_states, dtype=np.int64)
    # Qiskit bitstring convention: qubit i corresponds to bit i of state index.
    z = np.empty((n_qubits, n_states), dtype=np.float64)
    for i in range(n_qubits):
        x_i = (idx >> i) & 1
        z[i] = 1.0 - 2.0 * x_i

    energies = np.full(n_states, ising.offset, dtype=np.float64)
    for i, h_i in ising.h.items():
        energies += h_i * z[i]
    for (i, j), j_ij in ising.J.items():
        energies += j_ij * z[i] * z[j]
    return energies


def build_demo_subqubo(n_target_vars: int = 11) -> tuple[dimod.BinaryQuadraticModel, str]:
    """Extract a 10-12 variable sub-QUBO from unpacked boxes of small.json."""
    processed_dir = REPO_ROOT / "data" / "processed"
    container, packages, _ = load_instance_json(processed_dir / "small.json")
    base_sol, _ = pack_meta_baseline(container, packages, min_support=0.75)
    packed_ids = {pl.package_id for pl in base_sol.placements}
    unpacked = [p for p in packages if p.id not in packed_ids][:3]

    cset = generate_candidates(
        container,
        unpacked,
        k_per_box=4,
        n_random=10,
        min_support=0.75,
        seed=0,
        fixed_placed=base_sol.placements,
        baseline_solution=base_sol,
    )
    if len(cset.candidates) < 10:
        # Fallback to first 3 packages from scratch if residual gap has < 10 candidates
        cset = generate_candidates(
            container, packages[:3], k_per_box=4, n_random=15, min_support=0.75, seed=0
        )

    # Slice deterministically to 10..12 variables
    keep_n = min(max(10, min(n_target_vars, len(cset.candidates))), 12)
    cset.candidates = cset.candidates[:keep_n]
    from src.candidates import compute_conflict_edges

    cset.conflict_edges = compute_conflict_edges(cset.candidates)
    # Re-index candidates 0..keep_n-1
    from src.candidates import Candidate

    cset.candidates = [
        Candidate(
            index=i,
            package_id=c.package_id,
            x=c.x,
            y=c.y,
            z=c.z,
            dx=c.dx,
            dy=c.dy,
            dz=c.dz,
            volume=c.volume,
            weight=c.weight,
            is_baseline_meta=c.is_baseline_meta,
        )
        for i, c in enumerate(cset.candidates)
    ]
    cset.conflict_edges = compute_conflict_edges(cset.candidates)
    qubo_model = build_mwis_qubo(cset, penalty_mode="per_edge")
    desc = f"small.json 3-box gap sub-QUBO ({qubo_model.n_vars} vars, {qubo_model.n_edges} edges)"
    return qubo_model.bqm, desc


def run_qaoa_demo(
    bqm: dimod.BinaryQuadraticModel | None = None,
    restarts: int = 10,
    out_fig: Path | None = None,
) -> dict[str, object]:
    """Run QAOA p=1 and p=2 with COBYLA and verify hand-built Ising vs dimod."""
    if bqm is None:
        bqm, desc = build_demo_subqubo()
    else:
        desc = f"sub-QUBO ({bqm.num_variables} vars)"

    n_qubits = bqm.num_variables
    ising_hand = qubo_to_ising_by_hand(bqm)

    # Cross-check hand-built Ising (x = (1 - z)/2) against dimod's bqm.to_ising() (x = (1 + s)/2, so s = -z => h_dimod = -h_hand)
    h_dimod, J_dimod, off_dimod = bqm.to_ising()
    max_h_diff = max(abs(ising_hand.h[i] + h_dimod.get(i, 0.0)) for i in range(n_qubits))
    max_j_diff = max(
        (abs(val - J_dimod.get(edge, J_dimod.get((edge[1], edge[0]), 0.0))) for edge, val in ising_hand.J.items()),
        default=0.0,
    )
    off_diff = abs(ising_hand.offset - off_dimod)
    if max(max_h_diff, max_j_diff, off_diff) > 1e-10:
        raise AssertionError(
            f"Hand Ising mismatch vs dimod: h={max_h_diff}, J={max_j_diff}, off={off_diff}"
        )

    energies = enumerate_ising_energies(n_qubits, ising_hand)
    # Also verify exact energy equivalence against bqm.energy(x) on sampled states
    for test_idx in (0, 1, (1 << n_qubits) - 1):
        sample_x = {i: (test_idx >> i) & 1 for i in range(n_qubits)}
        if abs(energies[test_idx] - bqm.energy(sample_x)) > 1e-10:
            raise AssertionError("Hand Ising energy does not match bqm.energy(x)!")
    e_min = float(np.min(energies))
    e_max = float(np.max(energies))
    opt_mask = np.isclose(energies, e_min, atol=1e-9)

    results_by_p: dict[int, dict[str, object]] = {}
    rng = np.random.default_rng(42)

    for p in (1, 2):
        best_exp = float("inf")
        best_probs = None
        all_opt_probs: list[float] = []
        all_ratios: list[float] = []

        for _ in range(restarts):
            theta0 = rng.uniform(0.0, np.pi, size=2 * p)

            def objective(theta: np.ndarray) -> float:
                gammas = theta[:p]
                betas = theta[p:]
                qc = build_qaoa_circuit(n_qubits, ising_hand, gammas, betas)
                probs = Statevector.from_instruction(qc).probabilities()
                return float(np.dot(probs, energies))

            opt = minimize(objective, theta0, method="COBYLA", options={"maxiter": 120})
            qc_opt = build_qaoa_circuit(n_qubits, ising_hand, opt.x[:p], opt.x[p:])
            probs_opt = Statevector.from_instruction(qc_opt).probabilities()
            exp_e = float(np.dot(probs_opt, energies))
            p_opt = float(np.sum(probs_opt[opt_mask]))
            ratio = exp_e / e_min if e_min < 0 else (e_max - exp_e) / max(1e-12, e_max - e_min)

            all_opt_probs.append(p_opt)
            all_ratios.append(ratio)
            if exp_e < best_exp:
                best_exp = exp_e
                best_probs = probs_opt

        assert best_probs is not None
        best_p_opt = float(np.sum(best_probs[opt_mask]))
        best_ratio = best_exp / e_min if e_min < 0 else (e_max - best_exp) / max(1e-12, e_max - e_min)
        results_by_p[p] = {
            "p": p,
            "best_energy": best_exp,
            "exact_min_energy": e_min,
            "best_opt_prob": best_p_opt,
            "mean_opt_prob": float(np.mean(all_opt_probs)),
            "best_approx_ratio": best_ratio,
            "mean_approx_ratio": float(np.mean(all_ratios)),
            "best_probs": best_probs,
        }

    if out_fig is not None:
        out_fig.parent.mkdir(parents=True, exist_ok=True)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=200, facecolor="white")

        ps = [1, 2]
        opt_probs = [results_by_p[p]["best_opt_prob"] * 100.0 for p in ps]
        ratios = [results_by_p[p]["best_approx_ratio"] * 100.0 for p in ps]
        x = np.arange(len(ps))
        ax1.bar(x - 0.18, opt_probs, width=0.34, color=CB_PALETTE[0], edgecolor="#222222", label="Optimum Prob (%)")
        ax1.bar(x + 0.18, ratios, width=0.34, color=CB_PALETTE[1], hatch="//", edgecolor="#222222", label="Approx. Ratio (E/E* %)")
        for i, (po, ra) in enumerate(zip(opt_probs, ratios)):
            ax1.text(i - 0.18, po + 1.5, f"{po:.1f}%", ha="center", fontsize=9)
            ax1.text(i + 0.18, ra + 1.5, f"{ra:.1f}%", ha="center", fontsize=9)
        ax1.set_xticks(x)
        ax1.set_xticklabels([f"p={p}" for p in ps])
        ax1.set_ylim(0, 110)
        ax1.set_ylabel("Percentage (%)")
        ax1.set_title("QAOA Performance vs. Circuit Depth p")
        ax1.grid(axis="y", linestyle=":", alpha=0.4)
        ax1.legend(loc="upper left", frameon=True)

        # Panel 2: top 12 basis states from p=2
        probs2 = results_by_p[2]["best_probs"]
        top_idx = np.argsort(probs2)[::-1][:12]
        labels = [format(int(i), f"0{n_qubits}b") for i in top_idx]
        vals = [float(probs2[i]) * 100.0 for i in top_idx]
        colors = [CB_PALETTE[2] if opt_mask[i] else CB_PALETTE[4] for i in top_idx]
        y_pos = np.arange(len(top_idx))
        ax2.barh(y_pos, vals, color=colors, edgecolor="#222222")
        ax2.set_yticks(y_pos)
        ax2.set_yticklabels(labels, fontsize=8, family="monospace")
        ax2.invert_yaxis()
        ax2.set_xlabel("Statevector Probability (%)")
        ax2.set_title("Top Basis States (p=2; Green = Exact Optimum)")
        ax2.grid(axis="x", linestyle=":", alpha=0.4)

        fig.suptitle(
            f"QAOA Interface Demonstration Only (Not a Performance Result)\n{desc}, {restarts} COBYLA restarts",
            fontsize=11,
            fontweight="bold",
        )
        fig.tight_layout()
        fig.savefig(out_fig, dpi=200, bbox_inches="tight")
        plt.close(fig)

    return {
        "description": desc,
        "n_qubits": n_qubits,
        "ising_verified_vs_dimod": True,
        "exact_min_energy": e_min,
        "p1": {k: v for k, v in results_by_p[1].items() if k != "best_probs"},
        "p2": {k: v for k, v in results_by_p[2].items() if k != "best_probs"},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run QAOA interface demo on a small sub-QUBO.")
    parser.add_argument("--quick", action="store_true", help="Use 3 COBYLA restarts instead of 10.")
    args = parser.parse_args()
    restarts = 3 if args.quick else 10
    out_fig = REPO_ROOT / "experiments" / "figures" / "fig_qaoa.png"
    res = run_qaoa_demo(restarts=restarts, out_fig=out_fig)
    print(f"Demo: {res['description']}")
    print(f"Hand Ising verified against dimod: {res['ising_verified_vs_dimod']}")
    print(f"p=1: {res['p1']}")
    print(f"p=2: {res['p2']}")
    print(f"Saved: {out_fig}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
