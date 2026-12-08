"""Unit tests for upper bounds, support ratio, and summary metrics."""

from pathlib import Path

from src.baseline import pack_extreme_point, pack_meta_baseline
from src.dataset import load_instance_json
from src.metrics import (
    summarise,
    support_ratio,
    upper_bound_pct,
    volume_upper_bound_pct,
    weight_upper_bound_pct,
)
from src.model import Container, Package, PackingSolution, Placement

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


def test_support_ratio_floor_and_half_overhang() -> None:
    container = Container(length=100, width=100, height=100, max_weight=1000.0)
    p1 = Placement("B1", 0, 0, 0, 10, 10, 10)
    # B2 sits at z=10 with footprint [5, 15] x [0, 10]: half over B1 ([5, 10]), half over air.
    p2 = Placement("B2", 5, 0, 10, 10, 10, 10)

    sol_floor = PackingSolution(container=container, placements=[p1], method_name="test")
    mean_f, min_f = support_ratio(sol_floor)
    assert mean_f == 1.0
    assert min_f == 1.0

    sol_half = PackingSolution(container=container, placements=[p1, p2], method_name="test")
    mean_h, min_h = support_ratio(sol_half)
    assert abs(min_h - 0.5) < 1e-9
    assert abs(mean_h - 0.75) < 1e-9


def test_utilisation_never_exceeds_upper_bound() -> None:
    for name in ("small", "medium", "large", "large_weight_stress"):
        container, packages, _ = load_instance_json(PROCESSED_DIR / f"{name}.json")
        best, all_sols = pack_meta_baseline(container, packages)
        ub = upper_bound_pct(container, packages)
        for sol in all_sols + [best]:
            s = summarise(sol, packages)
            assert s["utilisation_pct"] <= ub + 1e-9
            assert s["upper_bound_pct"] == ub
            assert abs(s["gap_pct"] - (ub - s["utilisation_pct"])) < 1e-9


def test_large_weight_stress_bounded_by_weight_upper_bound() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "large_weight_stress.json")
    w_ub = weight_upper_bound_pct(container, packages)
    v_ub = volume_upper_bound_pct(container, packages)
    assert abs(w_ub - 72.4258) < 0.1
    assert v_ub == 100.0

    for rule in ("volume", "linf", "l1", "l2"):
        sol = pack_extreme_point(container, packages, sort_rule=rule)
        s = summarise(sol, packages)
        assert s["utilisation_pct"] <= w_ub + 1e-9
        assert s["weight_ok"] is True
        assert s["total_weight_kg"] <= 12000.0 + 1e-9
