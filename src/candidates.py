"""Reduced candidate placement generation and NumPy conflict-graph construction."""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np

from src.baseline import (
    ExtremePoint,
    _fits_inside,
    compute_extreme_points_from_layout,
    pack_meta_baseline,
    placement_support_ratio,
    sort_packages,
    update_extreme_points,
)
from src.feasibility import boxes_overlap
from src.model import Container, Package, PackingSolution, Placement

BASELINE_RULES = ("volume", "linf", "l1", "l2")


@dataclass(frozen=True)
class Candidate:
    """Single candidate box placement with metadata for QUBO indexing and selection."""

    index: int
    package_id: str
    x: int
    y: int
    z: int
    dx: int
    dy: int
    dz: int
    volume: int
    weight: float
    is_baseline_meta: bool = False

    def to_placement(self) -> Placement:
        """Convert this candidate into a Placement instance."""
        return Placement(
            package_id=self.package_id,
            x=self.x,
            y=self.y,
            z=self.z,
            dx=self.dx,
            dy=self.dy,
            dz=self.dz,
        )


@dataclass
class CandidateSet:
    """Candidate placements plus precomputed conflict edges and baseline warm-start indices."""

    container: Container
    packages: list[Package]
    candidates: list[Candidate]
    conflict_edges: list[tuple[int, int]]
    baseline_solution: PackingSolution
    baseline_candidate_indices: list[int]
    generation_time_s: float


def _trace_ep_run_collect(
    container: Container,
    ordered_packages: list[Package],
    initial_placed: list[Placement],
    min_support: float,
    evaluated_feasible: set[tuple[str, int, int, int, int, int, int]],
    placed_ever: set[tuple[str, int, int, int, int, int, int]],
) -> None:
    """Run one EP pass starting from ``initial_placed`` and record feasible/placed candidates."""
    pkg_map = {p.id: p for p in ordered_packages}
    placed = list(initial_placed)
    total_weight = sum(pkg_map[pl.package_id].weight for pl in placed if pl.package_id in pkg_map)
    eps: list[ExtremePoint] = compute_extreme_points_from_layout(placed, container)

    placed_ids = {pl.package_id for pl in placed}
    for pkg in ordered_packages:
        if pkg.id in placed_ids:
            continue
        if total_weight + pkg.weight > container.max_weight + 1e-9:
            continue

        orients = pkg.orientations()
        sorted_eps = sorted(eps, key=lambda pt: (pt[2], pt[1], pt[0]))
        best_rank: tuple[int, int, int, int] | None = None
        best_placement: Placement | None = None

        for ep_x, ep_y, ep_z in sorted_eps:
            for orient_idx, (dx, dy, dz) in enumerate(orients):
                if not _fits_inside(ep_x, ep_y, ep_z, dx, dy, dz, container):
                    continue
                cand = Placement(pkg.id, ep_x, ep_y, ep_z, dx, dy, dz)
                if any(boxes_overlap(cand, existing) for existing in placed):
                    continue
                if min_support > 0.0 and placement_support_ratio(cand, placed) + 1e-12 < min_support:
                    continue

                key = (pkg.id, ep_x, ep_y, ep_z, dx, dy, dz)
                evaluated_feasible.add(key)

                rank = (ep_z, ep_y, ep_x, orient_idx)
                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_placement = cand

        if best_placement is not None:
            placed.append(best_placement)
            placed_ids.add(pkg.id)
            total_weight += pkg.weight
            placed_ever.add(
                (
                    best_placement.package_id,
                    best_placement.x,
                    best_placement.y,
                    best_placement.z,
                    best_placement.dx,
                    best_placement.dy,
                    best_placement.dz,
                )
            )
            eps = update_extreme_points(eps, best_placement, placed, container)


def compute_conflict_edges(candidates: list[Candidate]) -> list[tuple[int, int]]:
    """Precompute conflict edges (same package_id OR 3D geometric overlap) using NumPy."""
    n = len(candidates)
    if n < 2:
        return []

    pkg_ids = np.array([c.package_id for c in candidates])
    same_box = pkg_ids[:, None] == pkg_ids[None, :]

    x1 = np.array([c.x for c in candidates], dtype=np.int64)
    y1 = np.array([c.y for c in candidates], dtype=np.int64)
    z1 = np.array([c.z for c in candidates], dtype=np.int64)
    x2 = np.array([c.x + c.dx for c in candidates], dtype=np.int64)
    y2 = np.array([c.y + c.dy for c in candidates], dtype=np.int64)
    z2 = np.array([c.z + c.dz for c in candidates], dtype=np.int64)

    overlap_x = (x1[:, None] < x2[None, :]) & (x1[None, :] < x2[:, None])
    overlap_y = (y1[:, None] < y2[None, :]) & (y1[None, :] < y2[:, None])
    overlap_z = (z1[:, None] < z2[None, :]) & (z1[None, :] < z2[:, None])

    conflict = np.triu(same_box | (overlap_x & overlap_y & overlap_z), k=1)
    i_idx, j_idx = np.where(conflict)
    return list(zip(i_idx.tolist(), j_idx.tolist()))


def generate_candidates(
    container: Container,
    packages: list[Package],
    k_per_box: int = 40,
    n_random: int = 30,
    min_support: float = 0.75,
    seed: int = 0,
    fixed_placed: list[Placement] | None = None,
    baseline_solution: PackingSolution | None = None,
) -> CandidateSet:
    """Generate capped, diverse, feasible candidate placements and their conflict graph.

    Args:
        container: Container geometry and payload limit.
        packages: Packages to generate candidates for (if ``fixed_placed`` is given,
            typically only the remaining unpacked packages are passed).
        k_per_box: Maximum number of candidates retained per box (default 40).
        n_random: Number of seeded random-order EP variants (default 30).
        min_support: Base-support threshold used during candidate evaluation (default 0.75).
        seed: RNG seed for the random-order EP permutations.
        fixed_placed: Optional fixed placements (used by iterative refresh rounds).
        baseline_solution: Optional precomputed baseline meta-solution for warm-start
            guarantees (computed automatically when ``fixed_placed`` is None).
    """
    t0 = time.perf_counter()
    initial_placed = list(fixed_placed) if fixed_placed is not None else []

    if baseline_solution is None and not initial_placed:
        baseline_solution, _ = pack_meta_baseline(
            container, packages, rules=BASELINE_RULES, min_support=min_support
        )
    elif baseline_solution is None:
        baseline_solution = PackingSolution(
            container=container, placements=list(initial_placed), method_name="fixed_prefix"
        )

    evaluated_feasible: set[tuple[str, int, int, int, int, int, int]] = set()
    placed_ever: set[tuple[str, int, int, int, int, int, int]] = set()

    # 1. Run the 4 deterministic baseline sort rules
    for rule in BASELINE_RULES:
        ordered = sort_packages(packages, rule)
        _trace_ep_run_collect(
            container, ordered, initial_placed, min_support, evaluated_feasible, placed_ever
        )

    # 2. Run n_random seeded random-order EP variants
    rng = np.random.default_rng(seed)
    n_pkgs = len(packages)
    for _ in range(n_random):
        perm = rng.permutation(n_pkgs)
        ordered = [packages[int(idx)] for idx in perm]
        _trace_ep_run_collect(
            container, ordered, initial_placed, min_support, evaluated_feasible, placed_ever
        )

    # Always include baseline meta-solution placements (when generating full-instance set)
    baseline_keys: set[tuple[str, int, int, int, int, int, int]] = set()
    pkg_id_set = {p.id for p in packages}
    for pl in baseline_solution.placements:
        if pl.package_id in pkg_id_set:
            key = (pl.package_id, pl.x, pl.y, pl.z, pl.dx, pl.dy, pl.dz)
            baseline_keys.add(key)
            evaluated_feasible.add(key)
            placed_ever.add(key)

    all_keys = evaluated_feasible | placed_ever

    # Group by package_id and select up to k_per_box with warm-start first,
    # orientation diversity (round-robin over distinct orientations), and lowest (z, y, x).
    by_box: dict[str, list[tuple[str, int, int, int, int, int, int]]] = {p.id: [] for p in packages}
    for key in all_keys:
        by_box[key[0]].append(key)

    pkg_map = {p.id: p for p in packages}
    selected_candidates: list[Candidate] = []
    baseline_indices: list[int] = []

    for pkg in packages:
        raw_keys = by_box[pkg.id]
        if not raw_keys:
            continue

        chosen_for_box: list[tuple[str, int, int, int, int, int, int]] = []
        chosen_set: set[tuple[str, int, int, int, int, int, int]] = set()

        # Priority 1: baseline meta-solution placement(s)
        for key in sorted(raw_keys):
            if key in baseline_keys:
                chosen_for_box.append(key)
                chosen_set.add(key)

        # Priority 2: round-robin across orientations, sorted by (not placed_ever, z, y, x)
        by_orient: dict[tuple[int, int, int], list[tuple[str, int, int, int, int, int, int]]] = {}
        for key in raw_keys:
            if key in chosen_set:
                continue
            orient = (key[4], key[5], key[6])
            by_orient.setdefault(orient, []).append(key)

        for orient in by_orient:
            by_orient[orient].sort(
                key=lambda k: (0 if k in placed_ever else 1, k[3], k[2], k[1])
            )

        orient_keys = sorted(by_orient.keys())
        pos_in_orient = {o: 0 for o in orient_keys}
        while len(chosen_for_box) < k_per_box:
            progressed = False
            for o in orient_keys:
                idx_o = pos_in_orient[o]
                if idx_o < len(by_orient[o]):
                    chosen_for_box.append(by_orient[o][idx_o])
                    pos_in_orient[o] = idx_o + 1
                    progressed = True
                    if len(chosen_for_box) >= k_per_box:
                        break
            if not progressed:
                break

        for key in chosen_for_box:
            idx = len(selected_candidates)
            is_bm = key in baseline_keys
            if is_bm:
                baseline_indices.append(idx)
            selected_candidates.append(
                Candidate(
                    index=idx,
                    package_id=key[0],
                    x=key[1],
                    y=key[2],
                    z=key[3],
                    dx=key[4],
                    dy=key[5],
                    dz=key[6],
                    volume=key[4] * key[5] * key[6],
                    weight=pkg_map[key[0]].weight,
                    is_baseline_meta=is_bm,
                )
            )

    conflict_edges = compute_conflict_edges(selected_candidates)
    gen_time = time.perf_counter() - t0
    return CandidateSet(
        container=container,
        packages=packages,
        candidates=selected_candidates,
        conflict_edges=conflict_edges,
        baseline_solution=baseline_solution,
        baseline_candidate_indices=baseline_indices,
        generation_time_s=gen_time,
    )
