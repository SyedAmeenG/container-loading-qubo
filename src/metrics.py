"""Evaluation metrics and upper-bound calculations for 3D container packing."""

from __future__ import annotations

from typing import Any

from src.baseline import placement_support_ratio
from src.feasibility import check_solution
from src.model import Container, Package, PackingSolution


def volume_upper_bound_pct(container: Container, packages: list[Package]) -> float:
    """Upper bound (%) on volume utilisation ignoring weight and geometry."""
    if container.volume <= 0:
        return 0.0
    total_vol = sum(pkg.volume for pkg in packages)
    return min(100.0, (total_vol / container.volume) * 100.0)


def weight_upper_bound_pct(container: Container, packages: list[Package]) -> float:
    """Upper bound (%) on volume utilisation under the payload limit, ignoring geometry.

    Uses the fractional 0-1 knapsack relaxation ordered by volume/weight descending,
    capped at 100% of container volume, so it is a guaranteed upper bound for any
    feasible integer packing.
    """
    if container.volume <= 0 or container.max_weight <= 0 or not packages:
        return 0.0

    # Zero-weight items contribute full volume at no weight cost.
    zero_weight_vol = sum(pkg.volume for pkg in packages if pkg.weight <= 0)
    positive_pkgs = [pkg for pkg in packages if pkg.weight > 0]
    positive_pkgs.sort(key=lambda pkg: pkg.volume / pkg.weight, reverse=True)

    packed_vol = float(zero_weight_vol)
    remaining_weight = float(container.max_weight)

    for pkg in positive_pkgs:
        if remaining_weight <= 0:
            break
        if pkg.weight <= remaining_weight:
            packed_vol += pkg.volume
            remaining_weight -= pkg.weight
        else:
            packed_vol += pkg.volume * (remaining_weight / pkg.weight)
            remaining_weight = 0.0
            break

    return min(100.0, (packed_vol / container.volume) * 100.0)


def upper_bound_pct(container: Container, packages: list[Package]) -> float:
    """Combined volume/weight upper bound (%) on achievable container utilisation."""
    return min(
        volume_upper_bound_pct(container, packages),
        weight_upper_bound_pct(container, packages),
    )


def support_ratio(solution: PackingSolution) -> tuple[float, float]:
    """Return (mean, min) base support ratio across all placed boxes in a solution."""
    placements = solution.placements
    if not placements:
        return 0.0, 0.0

    ratios = [
        placement_support_ratio(placements[i], placements[:i] + placements[i + 1 :])
        for i in range(len(placements))
    ]
    return sum(ratios) / len(ratios), min(ratios)


def summarise(solution: PackingSolution, packages: list[Package]) -> dict[str, Any]:
    """Build a summary metrics dictionary for a PackingSolution."""
    report = check_solution(solution, packages)
    ub_pct = upper_bound_pct(solution.container, packages)
    gap_pct = ub_pct - report.utilisation_pct
    sup_mean, sup_min = support_ratio(solution)

    return {
        "method": solution.method_name,
        "sort_rule": solution.metadata.get("sort_rule", ""),
        "n_packed": report.n_packed,
        "n_total": len(packages),
        "packed_volume_m3": report.packed_volume / 1_000_000.0,
        "utilisation_pct": report.utilisation_pct,
        "upper_bound_pct": ub_pct,
        "gap_pct": gap_pct,
        "total_weight_kg": report.total_weight,
        "weight_ok": report.weight_ok,
        "boundary_violations": len(report.boundary_violations),
        "overlap_violations": len(report.overlap_violations),
        "support_mean": sup_mean,
        "support_min": sup_min,
        "runtime_s": float(solution.metadata.get("runtime_s", 0.0)),
        "is_feasible": report.is_feasible,
    }
