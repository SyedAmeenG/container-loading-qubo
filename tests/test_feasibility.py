"""Unit tests for geometry overlap, boundary, orientation, duplicate, and weight checks."""

import numpy as np

from src.feasibility import (
    boxes_overlap,
    check_solution,
    find_overlaps_numpy,
    find_overlaps_python,
)
from src.model import Container, Package, PackingSolution, Placement


def _make_pkg(
    pid: str,
    dims: tuple[int, int, int] = (20, 30, 40),
    weight: float = 24.0,
    vertical_allowed: tuple[bool, bool, bool] = (True, True, True),
) -> Package:
    return Package(
        id=pid,
        length=dims[0],
        width=dims[1],
        height=dims[2],
        weight=weight,
        vertical_allowed=vertical_allowed,
    )


def test_overlap_touching_1cm_overlap_and_separated() -> None:
    base = Placement("A", 0, 0, 0, 20, 30, 40)

    # Touching along x, y, and z faces -> no overlap
    touch_x = Placement("B", 20, 0, 0, 10, 30, 40)
    touch_y = Placement("C", 0, 30, 0, 20, 10, 40)
    touch_z = Placement("D", 0, 0, 40, 20, 30, 10)
    assert boxes_overlap(base, touch_x) is False
    assert boxes_overlap(base, touch_y) is False
    assert boxes_overlap(base, touch_z) is False

    # 1 cm overlap on all three axes -> overlap
    overlap_1cm = Placement("E", 19, 29, 39, 10, 10, 10)
    assert boxes_overlap(base, overlap_1cm) is True

    # Overlapping in x and y, but separated on z -> no overlap
    sep_z = Placement("F", 19, 29, 45, 10, 10, 10)
    assert boxes_overlap(base, sep_z) is False


def test_boundary_flush_and_1cm_over_walls() -> None:
    container = Container(100, 80, 60, 1000.0)
    pkg = _make_pkg("P1", dims=(100, 80, 60), weight=100.0)

    # Flush with every wall -> valid
    flush_sol = PackingSolution(
        container=container,
        placements=[Placement("P1", 0, 0, 0, 100, 80, 60)],
        method_name="test",
    )
    rep_ok = check_solution(flush_sol, [pkg])
    assert rep_ok.is_feasible is True
    assert rep_ok.boundary_violations == []

    # 1 cm over any wall (negative min or past max on x, y, z) -> boundary violation
    small_pkg = _make_pkg("P1", dims=(10, 10, 10), weight=1.0)
    bad_positions = [
        (-1, 0, 0),
        (0, -1, 0),
        (0, 0, -1),
        (91, 0, 0),
        (0, 71, 0),
        (0, 0, 51),
    ]
    for x, y, z in bad_positions:
        bad_sol = PackingSolution(
            container=container,
            placements=[Placement("P1", x, y, z, 10, 10, 10)],
            method_name="test",
        )
        rep_bad = check_solution(bad_sol, [small_pkg])
        assert rep_bad.is_feasible is False
        assert rep_bad.boundary_violations == ["P1"]


def test_duplicate_and_disallowed_orientation_flagged() -> None:
    container = Container(200, 200, 200, 1000.0)
    pkg1 = _make_pkg("P1", dims=(10, 20, 30), vertical_allowed=(False, False, True))
    pkg2 = _make_pkg("P2", dims=(10, 20, 30), vertical_allowed=(False, False, True))

    # Duplicate P1
    dup_sol = PackingSolution(
        container=container,
        placements=[
            Placement("P1", 0, 0, 0, 10, 20, 30),
            Placement("P1", 50, 0, 0, 10, 20, 30),
        ],
        method_name="test",
    )
    rep_dup = check_solution(dup_sol, [pkg1, pkg2])
    assert rep_dup.is_feasible is False
    assert rep_dup.duplicate_package_ids == ["P1"]

    # Disallowed orientation: height=30 is only allowed vertical, so dz=10 is invalid
    orient_sol = PackingSolution(
        container=container,
        placements=[Placement("P2", 0, 0, 0, 30, 20, 10)],
        method_name="test",
    )
    rep_orient = check_solution(orient_sol, [pkg1, pkg2])
    assert rep_orient.is_feasible is False
    assert rep_orient.invalid_orientation_ids == ["P2"]


def test_over_payload_sets_weight_ok_false() -> None:
    container = Container(200, 200, 200, 100.0)
    pkg1 = _make_pkg("P1", dims=(10, 10, 10), weight=60.0)
    pkg2 = _make_pkg("P2", dims=(10, 10, 10), weight=41.0)
    sol = PackingSolution(
        container=container,
        placements=[
            Placement("P1", 0, 0, 0, 10, 10, 10),
            Placement("P2", 20, 0, 0, 10, 10, 10),
        ],
        method_name="test",
    )
    rep = check_solution(sol, [pkg1, pkg2])
    assert rep.weight_ok is False
    assert rep.is_feasible is False
    assert rep.total_weight == 101.0


def test_numpy_vs_reference_overlap_200_random_placements() -> None:
    rng = np.random.default_rng(12345)
    placements: list[Placement] = []
    for idx in range(200):
        x, y, z = rng.integers(0, 100, size=3).tolist()
        dx, dy, dz = rng.integers(5, 35, size=3).tolist()
        placements.append(Placement(f"B{idx:03d}", x, y, z, dx, dy, dz))

    np_pairs = find_overlaps_numpy(placements)
    py_pairs = find_overlaps_python(placements)
    assert np_pairs == py_pairs
    assert len(np_pairs) > 0
