"""Deterministic extreme-point (EP) first-fit constructive baseline for 3D packing.

Extreme-Point Algorithm Overview (after Crainic, Perboli & Tadei, 2008):
    Instead of discretising the container into a fine 3D voxel grid, an extreme-point
    heuristic maintains a compact set of candidate anchor coordinates (EPs) where new
    boxes may be placed with their back-bottom-left corner.

    Starting from the origin ``(0, 0, 0)``, packages are processed one by one in a
    deterministic priority order (e.g., descending volume, longest edge L-inf, L1 sum
    of edges, or L2 squared-edge norm). For each package, every candidate
    ``(EP, allowed_orientation)`` pair is checked for container bounds, non-overlap,
    payload capacity, and optional base support. The feasible placement with the lowest
    ``(z, y, x, orientation_index)`` lexicographic rank is committed.

    Whenever a box of size ``(dx, dy, dz)`` is placed at ``(x, y, z)``, three new
    candidate anchor points are spawned at its outer corners:
    ``(x + dx, y, z)``, ``(x, y + dy, z)``, and ``(x, y, z + dz)``. Each new point
    is also projected toward the origin along ``-z`` (onto the floor or the highest
    supporting box top face beneath ``(x, y)``), then along ``-y`` (onto the rear wall
    or nearest box face), and finally along ``-x`` (onto the left wall or nearest box
    face). Retaining both original and projected points lets subsequent boxes tuck
    tightly into residual cavities while keeping the search space small.
"""

from __future__ import annotations

import time
from typing import Callable

from src.feasibility import boxes_overlap
from src.model import Container, Package, PackingSolution, Placement

SORT_RULES: dict[str, Callable[[Package], int]] = {
    "volume": lambda p: p.length * p.width * p.height,
    "linf": lambda p: max(p.length, p.width, p.height),
    "l1": lambda p: p.length + p.width + p.height,
    "l2": lambda p: p.length**2 + p.width**2 + p.height**2,
}

ExtremePoint = tuple[int, int, int]


def sort_packages(packages: list[Package], sort_rule: str) -> list[Package]:
    """Sort packages descending by ``sort_rule``, breaking ties by ascending ``id``."""
    if sort_rule not in SORT_RULES:
        valid = ", ".join(SORT_RULES.keys())
        raise ValueError(f"Unknown sort_rule {sort_rule!r}. Expected one of: {valid}")
    score_fn = SORT_RULES[sort_rule]
    return sorted(packages, key=lambda pkg: (-score_fn(pkg), pkg.id))


def placement_support_ratio(candidate: Placement, placed: list[Placement]) -> float:
    """Return the fraction of ``candidate``'s base resting on floor or placed top faces."""
    if candidate.z == 0:
        return 1.0
    base_area = candidate.dx * candidate.dy
    if base_area <= 0:
        return 0.0

    supported_area = 0
    for box in placed:
        if box.z2 != candidate.z:
            continue
        ox = min(candidate.x2, box.x2) - max(candidate.x, box.x)
        if ox <= 0:
            continue
        oy = min(candidate.y2, box.y2) - max(candidate.y, box.y)
        if oy <= 0:
            continue
        supported_area += ox * oy

    return supported_area / base_area


def project_extreme_point(
    point: ExtremePoint,
    placed: list[Placement],
) -> ExtremePoint:
    """Project a candidate point along -z, then -y, then -x to nearest supporting faces/walls."""
    px, py, pz = point

    # 1. Project along -z onto floor (z=0) or highest placed top face covering (px, py).
    z_proj = 0
    for box in placed:
        if box.z2 <= pz and box.x <= px < box.x2 and box.y <= py < box.y2:
            if box.z2 > z_proj:
                z_proj = box.z2

    # 2. Project along -y onto rear wall (y=0) or nearest placed face covering (px, z_proj).
    y_proj = 0
    for box in placed:
        if box.y2 <= py and box.x <= px < box.x2 and box.z <= z_proj < box.z2:
            if box.y2 > y_proj:
                y_proj = box.y2

    # 3. Project along -x onto left wall (x=0) or nearest placed face covering (y_proj, z_proj).
    x_proj = 0
    for box in placed:
        if box.x2 <= px and box.y <= y_proj < box.y2 and box.z <= z_proj < box.z2:
            if box.x2 > x_proj:
                x_proj = box.x2

    return (x_proj, y_proj, z_proj)


def update_extreme_points(
    existing_eps: list[ExtremePoint],
    new_placement: Placement,
    placed: list[Placement],
    container: Container,
) -> list[ExtremePoint]:
    """Generate, project, and filter extreme points after committing ``new_placement``."""
    raw_candidates: list[ExtremePoint] = [
        (new_placement.x2, new_placement.y, new_placement.z),
        (new_placement.x, new_placement.y2, new_placement.z),
        (new_placement.x, new_placement.y, new_placement.z2),
    ]

    combined = list(existing_eps)
    for pt in raw_candidates:
        combined.append(pt)
        combined.append(project_extreme_point(pt, placed))

    # Deduplicate while preserving deterministic order; drop out-of-bounds or strictly interior EPs.
    filtered: list[ExtremePoint] = []
    seen: set[ExtremePoint] = set()
    for pt in combined:
        if pt in seen:
            continue
        seen.add(pt)
        px, py, pz = pt
        if not (0 <= px < container.length and 0 <= py < container.width and 0 <= pz < container.height):
            continue
        if any(
            box.x < px < box.x2 and box.y < py < box.y2 and box.z < pz < box.z2
            for box in placed
        ):
            continue
        filtered.append(pt)

    return filtered


def _fits_inside(x: int, y: int, z: int, dx: int, dy: int, dz: int, container: Container) -> bool:
    """Check whether a box at (x, y, z) with dims (dx, dy, dz) fits inside container."""
    return (
        x >= 0
        and y >= 0
        and z >= 0
        and x + dx <= container.length
        and y + dy <= container.width
        and z + dz <= container.height
    )


def pack_extreme_point(
    container: Container,
    packages: list[Package],
    sort_rule: str = "volume",
    min_support: float = 0.0,
) -> PackingSolution:
    """Run the deterministic Extreme-Point First-Fit heuristic with a given sort rule.

    Args:
        container: Target container dimensions and payload limit.
        packages: Candidate packages to pack.
        sort_rule: One of ``"volume"``, ``"linf"``, ``"l1"``, ``"l2"``.
        min_support: Minimum required fraction of a box's base area supported from
            below (0.0 disables support checking, as load-bearing is out of scope).

    Returns:
        ``PackingSolution`` with metadata containing ``sort_rule``, ``unpacked_ids``,
        ``runtime_s``, ``min_support``, and ``extreme_points``.
    """
    t0 = time.perf_counter()
    ordered_packages = sort_packages(packages, sort_rule)

    eps: list[ExtremePoint] = [(0, 0, 0)]
    placed: list[Placement] = []
    unpacked_ids: list[str] = []
    total_weight = 0.0

    for pkg in ordered_packages:
        if total_weight + pkg.weight > container.max_weight + 1e-9:
            unpacked_ids.append(pkg.id)
            continue

        orients = pkg.orientations()
        best_rank: tuple[int, int, int, int] | None = None
        best_placement: Placement | None = None

        # Sort EPs in preference order (z, y, x) so first valid orient per EP often wins early.
        sorted_eps = sorted(eps, key=lambda pt: (pt[2], pt[1], pt[0]))
        for ep_x, ep_y, ep_z in sorted_eps:
            if best_rank is not None and (ep_z, ep_y, ep_x) >= best_rank[:3]:
                break
            for orient_idx, (dx, dy, dz) in enumerate(orients):
                if not _fits_inside(ep_x, ep_y, ep_z, dx, dy, dz, container):
                    continue
                candidate = Placement(
                    package_id=pkg.id,
                    x=ep_x,
                    y=ep_y,
                    z=ep_z,
                    dx=dx,
                    dy=dy,
                    dz=dz,
                )
                if any(boxes_overlap(candidate, existing) for existing in placed):
                    continue
                if min_support > 0.0:
                    if placement_support_ratio(candidate, placed) + 1e-12 < min_support:
                        continue

                rank = (ep_z, ep_y, ep_x, orient_idx)
                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_placement = candidate
                break  # Best orientation order found for this lowest (z, y, x) EP.

        if best_placement is None:
            unpacked_ids.append(pkg.id)
            continue

        placed.append(best_placement)
        total_weight += pkg.weight
        eps = update_extreme_points(eps, best_placement, placed, container)

    runtime_s = time.perf_counter() - t0
    return PackingSolution(
        container=container,
        placements=placed,
        method_name=f"ep_{sort_rule}",
        metadata={
            "sort_rule": sort_rule,
            "unpacked_ids": unpacked_ids,
            "runtime_s": runtime_s,
            "min_support": min_support,
            "extreme_points": eps,
        },
    )


def pack_meta_baseline(
    container: Container,
    packages: list[Package],
    rules: tuple[str, ...] = ("volume", "linf", "l1", "l2"),
    min_support: float = 0.0,
) -> tuple[PackingSolution, list[PackingSolution]]:
    """Run EP first-fit across multiple sort rules and select the best solution.

    Selection criterion: highest packed volume (utilisation %), then highest number
    of packed boxes, then earliest rule in ``rules``.
    """
    if not rules:
        raise ValueError("rules must contain at least one sort rule.")

    all_solutions: list[PackingSolution] = [
        pack_extreme_point(container, packages, sort_rule=rule, min_support=min_support)
        for rule in rules
    ]

    best_idx = max(
        range(len(all_solutions)),
        key=lambda idx: (
            sum(pl.volume for pl in all_solutions[idx].placements),
            len(all_solutions[idx].placements),
            -idx,
        ),
    )
    return all_solutions[best_idx], all_solutions
