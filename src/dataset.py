"""Dataset loading, sampling, scaling, and JSON serialisation utilities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from typing import Any

import numpy as np

from src.model import Container, Package


DEFAULT_DENSITY_KG_M3 = 500.0


@dataclass(frozen=True)
class BoxType:
    """Single box-type specification parsed from an OR-Library wtpack problem."""

    type_index: int
    length: int
    width: int
    height: int
    vertical_allowed: tuple[bool, bool, bool]
    count: int
    weight: float
    load_bearing: tuple[float, float, float]


DEFAULT_DENSITY_KG_M3 = 500.0


@dataclass(frozen=True)
class RawProblem:
    """Single container-loading problem parsed from an OR-Library wtpack file."""

    container_length: int
    container_width: int
    container_height: int
    n_types: int
    total_cargo_volume_m3: float
    box_types: list[BoxType]
    source: str = ""
    problem_index: int = 0


def parse_wtpack(path: str | Path) -> list[RawProblem]:
    """Parse an OR-Library wtpack file into a list of RawProblem instances.

    Verified file structure across wtpack1..wtpack7:
        - No file-level problem count line and no per-problem seed/id line.
        - 100 problems concatenated directly, each consisting of:
            1. container length, width, height (3 ints, cm)
            2. number of box types n (int), total cargo volume (float, m^3)
            3. n lines of 11 numbers:
               L, vL, W, vW, H, vH, count, weight_kg, bear_L, bear_W, bear_H
    """
    file_path = Path(path)
    lines = [
        line.strip()
        for line in file_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    problems: list[RawProblem] = []
    cursor = 0
    problem_idx = 0

    while cursor < len(lines):
        c_tokens = lines[cursor].split()
        if len(c_tokens) != 3:
            raise ValueError(
                f"{file_path}: expected 3 container dims at line {cursor + 1}, got {c_tokens!r}"
            )
        c_len, c_wid, c_hgt = (int(tok) for tok in c_tokens)

        if cursor + 1 >= len(lines):
            raise ValueError(f"{file_path}: unexpected EOF reading header for problem {problem_idx}")
        h_tokens = lines[cursor + 1].split()
        if len(h_tokens) != 2:
            raise ValueError(
                f"{file_path}: expected 2 header tokens at line {cursor + 2}, got {h_tokens!r}"
            )
        n_types = int(h_tokens[0])
        total_vol_m3 = float(h_tokens[1])

        if cursor + 2 + n_types > len(lines):
            raise ValueError(
                f"{file_path}: truncated problem {problem_idx} (expected {n_types} box-type lines)"
            )

        box_types: list[BoxType] = []
        for t_offset in range(n_types):
            row = lines[cursor + 2 + t_offset].split()
            if len(row) != 11:
                raise ValueError(
                    f"{file_path}: expected 11 fields at line {cursor + 3 + t_offset}, got {len(row)}"
                )
            length, v_l, width, v_w, height, v_h, count = (int(row[i]) for i in range(7))
            for flag in (v_l, v_w, v_h):
                if flag not in (0, 1):
                    raise ValueError(f"{file_path}: invalid vertical flag {flag!r}")
            weight = float(row[7])
            bearing = (float(row[8]), float(row[9]), float(row[10]))
            box_types.append(
                BoxType(
                    type_index=t_offset + 1,
                    length=length,
                    width=width,
                    height=height,
                    vertical_allowed=(bool(v_l), bool(v_w), bool(v_h)),
                    count=count,
                    weight=weight,
                    load_bearing=bearing,
                )
            )

        problems.append(
            RawProblem(
                container_length=c_len,
                container_width=c_wid,
                container_height=c_hgt,
                n_types=n_types,
                total_cargo_volume_m3=total_vol_m3,
                box_types=box_types,
                source=file_path.name,
                problem_index=problem_idx,
            )
        )
        cursor += 2 + n_types
        problem_idx += 1

    return problems


def verify_weight_rule(problems: list[RawProblem], tolerance: float = 0.01) -> dict[str, Any]:
    """Check whether raw box weights follow weight_kg = (L * W * H) / 1000."""
    n_checked = 0
    max_abs_diff = 0.0
    worst_detail = ""

    for prob in problems:
        for bt in prob.box_types:
            expected = (bt.length * bt.width * bt.height) / 1000.0
            diff = abs(bt.weight - expected)
            n_checked += 1
            if diff > max_abs_diff:
                max_abs_diff = diff
                worst_detail = (
                    f"{prob.source}#p{prob.problem_index}:T{bt.type_index} "
                    f"raw={bt.weight}, vol/1000={expected:.4f}"
                )

    return {
        "n_checked": n_checked,
        "max_abs_diff": max_abs_diff,
        "tolerance": tolerance,
        "passes": max_abs_diff <= tolerance,
        "worst_detail": worst_detail,
    }


def expand_types(problem: RawProblem) -> list[Package]:
    """Expand a RawProblem's box types into individual Package instances with IDs like 'T3-07'."""
    packages: list[Package] = []
    for bt in problem.box_types:
        source_label = (
            f"{problem.source}#p{problem.problem_index}:T{bt.type_index}"
            if problem.source
            else f"p{problem.problem_index}:T{bt.type_index}"
        )
        for item_idx in range(1, bt.count + 1):
            packages.append(
                Package(
                    id=f"T{bt.type_index}-{item_idx:02d}",
                    length=bt.length,
                    width=bt.width,
                    height=bt.height,
                    weight=bt.weight,
                    vertical_allowed=bt.vertical_allowed,
                    load_bearing=bt.load_bearing,
                    source=source_label,
                )
            )
    return packages


def sample_instance(problem: RawProblem, n_boxes: int, seed: int) -> list[Package]:
    """Reproducibly sample n_boxes Packages from a problem, keeping >= 1 per type when possible."""
    if n_boxes < 0:
        raise ValueError(f"n_boxes must be non-negative, got {n_boxes}")
    if n_boxes == 0:
        return []

    rng = np.random.default_rng(seed)
    all_packages = expand_types(problem)
    if n_boxes > len(all_packages):
        raise ValueError(
            f"Requested n_boxes={n_boxes}, but problem only has {len(all_packages)} boxes."
        )

    # Group pool indices by box type prefix (e.g. "T3-").
    groups: list[list[int]] = []
    offset = 0
    for bt in problem.box_types:
        if bt.count > 0:
            groups.append(list(range(offset, offset + bt.count)))
            offset += bt.count

    chosen_indices: list[int] = []
    if n_boxes >= len(groups):
        chosen_set: set[int] = set()
        for grp in groups:
            pick = int(grp[int(rng.integers(len(grp)))])
            chosen_indices.append(pick)
            chosen_set.add(pick)
        remaining = [idx for idx in range(len(all_packages)) if idx not in chosen_set]
        extra_needed = n_boxes - len(chosen_indices)
        if extra_needed > 0:
            extra_picks = rng.choice(remaining, size=extra_needed, replace=False)
            chosen_indices.extend(int(i) for i in extra_picks)
    else:
        selected_group_ids = rng.choice(len(groups), size=n_boxes, replace=False)
        for gid in selected_group_ids:
            grp = groups[int(gid)]
            pick = int(grp[int(rng.integers(len(grp)))])
            chosen_indices.append(pick)

    chosen_indices.sort()
    return [all_packages[i] for i in chosen_indices]


def _package_fits_container(pkg: Package, container: Container) -> bool:
    """Return True if at least one allowed orientation fits inside the container."""
    return any(
        dx <= container.length and dy <= container.width and dz <= container.height
        for dx, dy, dz in pkg.orientations()
    )


def _scale_single_package(
    pkg: Package,
    scale_factor: float,
    density_kg_m3: float = DEFAULT_DENSITY_KG_M3,
) -> Package:
    """Scale a single Package by scale_factor, rounding dims to integer cm and recomputing weight."""
    new_l = max(1, int(round(pkg.length * scale_factor)))
    new_w = max(1, int(round(pkg.width * scale_factor)))
    new_h = max(1, int(round(pkg.height * scale_factor)))
    volume_m3 = (new_l * new_w * new_h) / 1_000_000.0
    new_weight = volume_m3 * density_kg_m3
    return Package(
        id=pkg.id,
        length=new_l,
        width=new_w,
        height=new_h,
        weight=new_weight,
        vertical_allowed=pkg.vertical_allowed,
        load_bearing=pkg.load_bearing,
        source=pkg.source,
    )


def _max_fit_scale_for_package(pkg: Package, container: Container) -> float:
    """Continuous upper bound on scale factor so pkg fits in at least one allowed orientation."""
    orient_bounds: list[float] = []
    for dx, dy, dz in pkg.orientations():
        orient_bounds.append(
            min(container.length / dx, container.width / dy, container.height / dz)
        )
    if not orient_bounds:
        raise ValueError(f"Package {pkg.id} has no allowed orientations.")
    return max(orient_bounds)


def scale_instance(
    packages: list[Package],
    container: Container,
    target_fill: float,
    density_kg_m3: float = DEFAULT_DENSITY_KG_M3,
) -> tuple[list[Package], float]:
    """Scale all package dimensions by a single common factor s to target fill ratio.

    Steps:
        1. Compute s so sum(scaled volumes) ~ target_fill * container.volume.
        2. Check that every scaled box fits inside container in >= 1 allowed orientation;
           if not, reduce s until every box fits and print a notice.
        3. Round dimensions to integer cm and recompute weights via volume_m3 * density_kg_m3.
    """
    if not packages:
        return [], 1.0
    if target_fill <= 0:
        raise ValueError(f"target_fill must be positive, got {target_fill}")

    raw_total_vol = sum(pkg.volume for pkg in packages)
    target_vol = target_fill * container.volume
    s_init = (target_vol / raw_total_vol) ** (1.0 / 3.0)

    s_max_continuous = min(_max_fit_scale_for_package(pkg, container) for pkg in packages)
    s = min(s_init, s_max_continuous)
    reduced = s < s_init

    scaled = [_scale_single_package(pkg, s, density_kg_m3=density_kg_m3) for pkg in packages]
    # Guard against integer rounding pushing a boundary dimension 1 cm past container wall.
    while not all(_package_fits_container(pkg, container) for pkg in scaled):
        reduced = True
        s *= 0.999
        if s <= 0:
            raise ValueError("Unable to find positive scale factor fitting all packages.")
        scaled = [_scale_single_package(pkg, s, density_kg_m3=density_kg_m3) for pkg in packages]

    if reduced:
        print(
            f"[scale_instance] Reduced scale factor from {s_init:.6f} to {s:.6f} "
            "so every box fits inside the container in an allowed orientation."
        )

    return scaled, float(s)


def save_instance_json(
    path: str | Path,
    container: Container,
    packages: list[Package],
    provenance: dict[str, Any],
) -> Path:
    """Save a problem instance and its provenance metadata to JSON."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    prov_payload = dict(provenance)
    prov_payload.setdefault("date", datetime.now().strftime("%Y-%m-%d"))

    payload = {
        "provenance": prov_payload,
        "container": {
            "length": int(container.length),
            "width": int(container.width),
            "height": int(container.height),
            "max_weight": float(container.max_weight),
        },
        "packages": [
            {
                "id": pkg.id,
                "length": int(pkg.length),
                "width": int(pkg.width),
                "height": int(pkg.height),
                "weight": float(pkg.weight),
                "vertical_allowed": [bool(v) for v in pkg.vertical_allowed],
                "load_bearing": [float(b) for b in pkg.load_bearing],
                "source": pkg.source,
            }
            for pkg in packages
        ],
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    return out_path


def load_instance_json(path: str | Path) -> tuple[Container, list[Package], dict[str, Any]]:
    """Load a container, list of Packages, and provenance dictionary from JSON."""
    in_path = Path(path)
    data = json.loads(in_path.read_text(encoding="utf-8"))

    c_raw = data["container"]
    container = Container(
        length=int(c_raw["length"]),
        width=int(c_raw["width"]),
        height=int(c_raw["height"]),
        max_weight=float(c_raw["max_weight"]),
    )
    packages = [
        Package(
            id=str(p["id"]),
            length=int(p["length"]),
            width=int(p["width"]),
            height=int(p["height"]),
            weight=float(p["weight"]),
            vertical_allowed=(
                bool(p["vertical_allowed"][0]),
                bool(p["vertical_allowed"][1]),
                bool(p["vertical_allowed"][2]),
            ),
            load_bearing=(
                float(p["load_bearing"][0]),
                float(p["load_bearing"][1]),
                float(p["load_bearing"][2]),
            ),
            source=str(p.get("source", "")),
        )
        for p in data["packages"]
    ]
    provenance = dict(data["provenance"])
    return container, packages, provenance
