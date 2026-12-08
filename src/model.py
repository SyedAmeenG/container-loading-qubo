"""Core data models for 3D container-loading optimisation.

Conventions:
    - All geometric dimensions and coordinates are integer centimetres.
    - Weights are floating-point kilograms.
    - Origin (0, 0, 0) is at the back-bottom-left corner of the container:
      x = length, y = width, z = height (vertical).
    - Default container dimensions (590 x 235 x 239 cm, 21700 kg max payload)
      are illustrative test values from the project brief and are configurable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Illustrative default container values from the project brief (configurable).
DEFAULT_CONTAINER_LENGTH_CM = 590
DEFAULT_CONTAINER_WIDTH_CM = 235
DEFAULT_CONTAINER_HEIGHT_CM = 239
DEFAULT_CONTAINER_MAX_WEIGHT_KG = 21700.0


@dataclass(frozen=True)
class Container:
    """Rectangular shipping container with interior dimensions (cm) and payload limit (kg).

    Default values (590 x 235 x 239 cm, 21700 kg) are illustrative test values
    from the project brief.
    """

    length: int = DEFAULT_CONTAINER_LENGTH_CM
    width: int = DEFAULT_CONTAINER_WIDTH_CM
    height: int = DEFAULT_CONTAINER_HEIGHT_CM
    max_weight: float = DEFAULT_CONTAINER_MAX_WEIGHT_KG

    @property
    def volume(self) -> int:
        """Container interior volume in cubic centimetres."""
        return self.length * self.width * self.height

    @property
    def volume_m3(self) -> float:
        """Container interior volume in cubic metres."""
        return self.volume / 1_000_000.0


@dataclass(frozen=True)
class Package:
    """A single box to be packed, with dimensions (cm), weight (kg), and orientation rules.

    Note:
        ``load_bearing`` (kg/cm^2 when length, width, or height is upright) is stored
        for reporting only and is NOT enforced (out of scope per project brief).
    """

    id: str
    length: int
    width: int
    height: int
    weight: float
    vertical_allowed: tuple[bool, bool, bool]
    load_bearing: tuple[float, float, float] = (0.0, 0.0, 0.0)
    source: str = ""

    @property
    def volume(self) -> int:
        """Box volume in cubic centimetres."""
        return self.length * self.width * self.height

    def orientations(self) -> list[tuple[int, int, int]]:
        """Return deduplicated allowed oriented (dx, dy, dz) dimension tuples.

        Each original dimension allowed to be vertical becomes ``dz`` in turn,
        while the remaining two dimensions may appear in either order for ``(dx, dy)``.
        """
        dims = (self.length, self.width, self.height)
        seen: dict[tuple[int, int, int], None] = {}
        for idx, allowed in enumerate(self.vertical_allowed):
            if not allowed:
                continue
            dz = dims[idx]
            other = [dims[j] for j in range(3) if j != idx]
            seen[(other[0], other[1], dz)] = None
            seen[(other[1], other[0], dz)] = None
        return list(seen.keys())


@dataclass(frozen=True)
class Placement:
    """A placed box identified by its back-bottom-left corner (x, y, z) and oriented dims."""

    package_id: str
    x: int
    y: int
    z: int
    dx: int
    dy: int
    dz: int

    @property
    def x2(self) -> int:
        """Upper x-coordinate (x + dx) in centimetres."""
        return self.x + self.dx

    @property
    def y2(self) -> int:
        """Upper y-coordinate (y + dy) in centimetres."""
        return self.y + self.dy

    @property
    def z2(self) -> int:
        """Upper z-coordinate (z + dz) in centimetres."""
        return self.z + self.dz

    @property
    def volume(self) -> int:
        """Placed box volume in cubic centimetres."""
        return self.dx * self.dy * self.dz


@dataclass
class PackingSolution:
    """Complete packing result produced by a solver or heuristic."""

    container: Container
    placements: list[Placement]
    method_name: str
    metadata: dict[str, Any] = field(default_factory=dict)
