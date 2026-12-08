"""Unit tests for src.model dataclasses and orientation logic."""

from src.model import Container, Package, PackingSolution, Placement


def test_container_defaults_and_volume() -> None:
    c = Container()
    assert (c.length, c.width, c.height) == (590, 235, 239)
    assert c.max_weight == 21700.0
    assert c.volume == 590 * 235 * 239
    assert c.volume_m3 == c.volume / 1_000_000.0


def test_placement_bounds_and_volume() -> None:
    pl = Placement(package_id="T1-01", x=10, y=20, z=30, dx=40, dy=50, dz=60)
    assert (pl.x2, pl.y2, pl.z2) == (50, 70, 90)
    assert pl.volume == 40 * 50 * 60


def test_orientations_cube() -> None:
    cube = Package(
        id="C1",
        length=50,
        width=50,
        height=50,
        weight=125.0,
        vertical_allowed=(True, True, True),
    )
    assert cube.orientations() == [(50, 50, 50)]


def test_orientations_fully_rotatable_non_cube() -> None:
    box = Package(
        id="B1",
        length=10,
        width=20,
        height=30,
        weight=6.0,
        vertical_allowed=(True, True, True),
    )
    orients = box.orientations()
    assert len(orients) == 6
    assert len(set(orients)) == 6


def test_orientations_only_height_vertical() -> None:
    box = Package(
        id="B2",
        length=10,
        width=20,
        height=30,
        weight=6.0,
        vertical_allowed=(False, False, True),
    )
    orients = box.orientations()
    assert len(orients) <= 2
    assert set(orients) == {(10, 20, 30), (20, 10, 30)}

    square_base = Package(
        id="B3",
        length=20,
        width=20,
        height=30,
        weight=12.0,
        vertical_allowed=(False, False, True),
    )
    assert square_base.orientations() == [(20, 20, 30)]


def test_packing_solution_container_reference() -> None:
    c = Container(100, 100, 100, 500.0)
    sol = PackingSolution(container=c, placements=[], method_name="empty")
    assert sol.container is c
    assert sol.method_name == "empty"
