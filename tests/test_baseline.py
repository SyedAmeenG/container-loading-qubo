"""Unit tests for the Extreme-Point baseline and meta-baseline."""

from pathlib import Path

import pytest

from src.baseline import pack_extreme_point, pack_meta_baseline, update_extreme_points
from src.dataset import load_instance_json
from src.feasibility import check_solution
from src.metrics import upper_bound_pct
from src.model import Container, Package, Placement

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
RULES = ("volume", "linf", "l1", "l2")
INSTANCES = ("small", "medium", "large", "large_weight_stress")


@pytest.mark.parametrize("instance_name", INSTANCES)
@pytest.mark.parametrize("rule", RULES)
def test_all_rules_on_all_processed_instances(instance_name: str, rule: str) -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / f"{instance_name}.json")
    sol = pack_extreme_point(container, packages, sort_rule=rule)
    rep = check_solution(sol, packages)
    assert rep.is_feasible is True
    assert rep.boundary_violations == []
    assert rep.overlap_violations == []
    assert rep.weight_ok is True
    assert rep.utilisation_pct <= upper_bound_pct(container, packages) + 1e-9


def test_determinism_two_runs_identical() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "medium.json")
    for rule in RULES:
        sol_a = pack_extreme_point(container, packages, sort_rule=rule)
        sol_b = pack_extreme_point(container, packages, sort_rule=rule)
        assert sol_a.placements == sol_b.placements
        assert sol_a.metadata["unpacked_ids"] == sol_b.metadata["unpacked_ids"]


def test_eight_cubes_pack_100_percent() -> None:
    container = Container(length=10, width=10, height=10, max_weight=1000.0)
    cubes = [
        Package(
            id=f"C-{i:02d}",
            length=5,
            width=5,
            height=5,
            weight=1.0,
            vertical_allowed=(True, True, True),
        )
        for i in range(1, 9)
    ]
    sol = pack_extreme_point(container, cubes, sort_rule="volume")
    rep = check_solution(sol, cubes)
    assert rep.is_feasible is True
    assert rep.n_packed == 8
    assert abs(rep.utilisation_pct - 100.0) < 1e-9


def test_unfit_box_reported_unpacked_no_crash() -> None:
    container = Container(length=10, width=10, height=10, max_weight=1000.0)
    too_tall = Package(
        id="BIG-01",
        length=5,
        width=5,
        height=15,
        weight=1.0,
        vertical_allowed=(False, False, True),
    )
    fits = Package(
        id="OK-01",
        length=5,
        width=5,
        height=5,
        weight=1.0,
        vertical_allowed=(True, True, True),
    )
    sol = pack_extreme_point(container, [too_tall, fits], sort_rule="volume")
    rep = check_solution(sol, [too_tall, fits])
    assert rep.is_feasible is True
    assert rep.n_packed == 1
    assert sol.metadata["unpacked_ids"] == ["BIG-01"]


def test_disallowed_orientations_never_used() -> None:
    container = Container(length=100, width=50, height=20, max_weight=1000.0)
    # 10x30x15 where ONLY 15 (height) is allowed vertical.
    # Because container height is 20, dz=15 fits, whereas dz=30 wouldn't anyway,
    # and dz=10 is disallowed even though 10 <= 20.
    pkg = Package(
        id="OR-01",
        length=10,
        width=30,
        height=15,
        weight=1.0,
        vertical_allowed=(False, False, True),
    )
    sol = pack_extreme_point(container, [pkg], sort_rule="volume")
    assert len(sol.placements) == 1
    pl = sol.placements[0]
    assert (pl.dx, pl.dy, pl.dz) in pkg.orientations()
    assert pl.dz == 15


def test_extreme_points_after_5x5x5_at_origin() -> None:
    container = Container(length=10, width=10, height=10, max_weight=1000.0)
    box = Placement("B1", 0, 0, 0, 5, 5, 5)
    eps = update_extreme_points([(0, 0, 0)], box, [box], container)
    for expected in ((5, 0, 0), (0, 5, 0), (0, 0, 5)):
        assert expected in eps


def test_meta_baseline_selects_best_rule() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    best, all_sols = pack_meta_baseline(container, packages, rules=RULES)
    assert len(all_sols) == len(RULES)
    best_vol = sum(pl.volume for pl in best.placements)
    for sol in all_sols:
        assert best_vol >= sum(pl.volume for pl in sol.placements)


@pytest.mark.parametrize("instance_name", INSTANCES)
@pytest.mark.parametrize("rule", RULES)
def test_min_support_075_enforced_for_every_box(instance_name: str, rule: str) -> None:
    from src.baseline import placement_support_ratio

    container, packages, _ = load_instance_json(PROCESSED_DIR / f"{instance_name}.json")
    sol = pack_extreme_point(container, packages, sort_rule=rule, min_support=0.75)
    rep = check_solution(sol, packages)
    assert rep.is_feasible is True
    for idx, pl in enumerate(sol.placements):
        ratio = placement_support_ratio(pl, sol.placements[:idx] + sol.placements[idx + 1 :])
        assert ratio + 1e-9 >= 0.75

