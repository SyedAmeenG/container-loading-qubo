"""Maximum-Weight Independent Set (MWIS) QUBO formulation on the candidate conflict graph."""

from __future__ import annotations

from dataclasses import dataclass
import time

import dimod

from src.candidates import Candidate, CandidateSet


@dataclass
class QUBOModel:
    """Built BQM and structural metadata for the MWIS container-loading formulation."""

    bqm: dimod.BinaryQuadraticModel
    weights: list[float]
    penalty_mode: str
    lam_factor: float | None
    n_vars: int
    n_edges: int
    density: float
    build_time_s: float


def compute_candidate_weights(
    candidates: list[Candidate],
    container_volume: int,
    container_height: int,
    alpha: float = 0.02,
) -> list[float]:
    """Compute objective weights w_i = v_i / V_container + alpha * (1 - z_i / H)."""
    if container_volume <= 0 or container_height <= 0:
        raise ValueError("Container volume and height must be positive.")
    return [
        (c.volume / container_volume) + alpha * (1.0 - (c.z / container_height))
        for c in candidates
    ]


def build_mwis_qubo(
    candidate_set: CandidateSet,
    alpha: float = 0.02,
    penalty_mode: str = "per_edge",
    lam_factor: float = 1.0,
    eps: float = 1e-3,
) -> QUBOModel:
    """Build the MWIS BinaryQuadraticModel on the candidate conflict graph.

    Energy:
        E(x) = - sum_i w_i x_i + sum_{(i, j) in E} lam_ij x_i x_j
    Modes:
        - ``"per_edge"`` (default): lam_ij = min(w_i, w_j) + eps.
        - ``"global"``: lam_ij = lam_factor * max(w) for all edges.
    """
    t0 = time.perf_counter()
    cands = candidate_set.candidates
    edges = candidate_set.conflict_edges
    n_vars = len(cands)
    n_edges = len(edges)

    weights = compute_candidate_weights(
        cands,
        container_volume=candidate_set.container.volume,
        container_height=candidate_set.container.height,
        alpha=alpha,
    )

    linear = {i: -weights[i] for i in range(n_vars)}
    quadratic: dict[tuple[int, int], float] = {}

    if penalty_mode == "per_edge":
        for i, j in edges:
            quadratic[(i, j)] = min(weights[i], weights[j]) + eps
        used_factor: float | None = None
    elif penalty_mode == "global":
        max_w = max(weights) if weights else 0.0
        global_lam = float(lam_factor) * max_w
        for i, j in edges:
            quadratic[(i, j)] = global_lam
        used_factor = float(lam_factor)
    else:
        raise ValueError(f"Unknown penalty_mode {penalty_mode!r}; expected 'per_edge' or 'global'.")

    bqm = dimod.BinaryQuadraticModel(linear, quadratic, 0.0, vartype=dimod.BINARY)
    density = (2.0 * n_edges) / (n_vars * (n_vars - 1)) if n_vars >= 2 else 0.0
    build_time = time.perf_counter() - t0

    return QUBOModel(
        bqm=bqm,
        weights=weights,
        penalty_mode=penalty_mode,
        lam_factor=used_factor,
        n_vars=n_vars,
        n_edges=n_edges,
        density=density,
        build_time_s=build_time,
    )
