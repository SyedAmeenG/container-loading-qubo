"""Feasibility and physical constraint checking for container loadings."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from src.model import Package, PackingSolution, Placement


@dataclass(frozen=True)
class FeasibilityReport:
    """Detailed validation result for a PackingSolution against a Package inventory."""

    is_feasible: bool
    boundary_violations: list[str]
    overlap_violations: list[tuple[str, str]]
    duplicate_package_ids: list[str]
    invalid_orientation_ids: list[str]
    weight_ok: bool
    total_weight: float
    packed_volume: int
    n_packed: int
    utilisation_pct: float
    unknown_package_ids: list[str] = field(default_factory=list)


def boxes_overlap(a: Placement, b: Placement) -> bool:
    """Return True iff placements a and b have strict positive-volume overlap on all 3 axes.

    Touching faces (e.g. a.x2 == b.x) do NOT count as overlapping.
    """
    return (
        a.x < b.x2
        and b.x < a.x2
        and a.y < b.y2
        and b.y < a.y2
        and a.z < b.z2
        and b.z < a.z2
    )


def find_overlaps_python(placements: list[Placement]) -> list[tuple[str, str]]:
    """Pure-Python O(n^2) pairwise overlap reference implementation."""
    overlaps: list[tuple[str, str]] = []
    n = len(placements)
    for i in range(n):
        a = placements[i]
        for j in range(i + 1, n):
            b = placements[j]
            if boxes_overlap(a, b):
                overlaps.append((a.package_id, b.package_id))
    return overlaps


def find_overlaps_numpy(placements: list[Placement]) -> list[tuple[str, str]]:
    """Vectorised NumPy pairwise overlap check returning overlapping package ID pairs."""
    n = len(placements)
    if n < 2:
        return []

    x1 = np.array([p.x for p in placements], dtype=np.int64)
    y1 = np.array([p.y for p in placements], dtype=np.int64)
    z1 = np.array([p.z for p in placements], dtype=np.int64)
    x2 = np.array([p.x2 for p in placements], dtype=np.int64)
    y2 = np.array([p.y2 for p in placements], dtype=np.int64)
    z2 = np.array([p.z2 for p in placements], dtype=np.int64)

    overlap_x = (x1[:, None] < x2[None, :]) & (x1[None, :] < x2[:, None])
    overlap_y = (y1[:, None] < y2[None, :]) & (y1[None, :] < y2[:, None])
    overlap_z = (z1[:, None] < z2[None, :]) & (z1[None, :] < z2[:, None])
    overlap_mat = np.triu(overlap_x & overlap_y & overlap_z, k=1)

    i_idx, j_idx = np.where(overlap_mat)
    return [
        (placements[i].package_id, placements[j].package_id)
        for i, j in zip(i_idx.tolist(), j_idx.tolist())
    ]


def check_solution(solution: PackingSolution, packages: list[Package]) -> FeasibilityReport:
    """Validate geometry, uniqueness, orientations, overlaps, and payload of a solution."""
    container = solution.container
    placements = solution.placements
    pkg_map = {pkg.id: pkg for pkg in packages}

    boundary_violations: list[str] = []
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []
    duplicate_seen: set[str] = set()
    invalid_orientation_ids: list[str] = []
    unknown_ids: list[str] = []

    total_weight = 0.0
    packed_volume = 0

    for pl in placements:
        if pl.package_id in seen_ids:
            if pl.package_id not in duplicate_seen:
                duplicate_ids.append(pl.package_id)
                duplicate_seen.add(pl.package_id)
        else:
            seen_ids.add(pl.package_id)

        if (
            pl.x < 0
            or pl.y < 0
            or pl.z < 0
            or pl.dx <= 0
            or pl.dy <= 0
            or pl.dz <= 0
            or pl.x2 > container.length
            or pl.y2 > container.width
            or pl.z2 > container.height
        ):
            boundary_violations.append(pl.package_id)

        pkg = pkg_map.get(pl.package_id)
        if pkg is None:
            unknown_ids.append(pl.package_id)
        else:
            total_weight += pkg.weight
            if (pl.dx, pl.dy, pl.dz) not in pkg.orientations():
                invalid_orientation_ids.append(pl.package_id)

        packed_volume += pl.volume

    overlap_violations = find_overlaps_numpy(placements)
    weight_ok = total_weight <= container.max_weight + 1e-9
    utilisation_pct = (
        (packed_volume / container.volume) * 100.0 if container.volume > 0 else 0.0
    )

    is_feasible = (
        not boundary_violations
        and not overlap_violations
        and not duplicate_ids
        and not invalid_orientation_ids
        and not unknown_ids
        and weight_ok
    )

    return FeasibilityReport(
        is_feasible=is_feasible,
        boundary_violations=boundary_violations,
        overlap_violations=overlap_violations,
        duplicate_package_ids=duplicate_ids,
        invalid_orientation_ids=invalid_orientation_ids,
        weight_ok=weight_ok,
        total_weight=total_weight,
        packed_volume=packed_volume,
        n_packed=len(placements),
        utilisation_pct=utilisation_pct,
        unknown_package_ids=unknown_ids,
    )
