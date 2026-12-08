"""Plotly 3D interactive visualisation for container-loading solutions."""

from __future__ import annotations

from pathlib import Path

import plotly.graph_objects as go

from src.metrics import summarise
from src.model import Package, PackingSolution, Placement

# High-contrast qualitative palette for box types (cycled if > 15 types).
TYPE_PALETTE = [
    "#1f77b4",
    "#ff7f0e",
    "#2ca02c",
    "#d62728",
    "#9467bd",
    "#8c564b",
    "#e377c2",
    "#7f7f7f",
    "#bcbd22",
    "#17becf",
    "#393b79",
    "#637939",
    "#8c6d31",
    "#843c39",
    "#7b4173",
]

_CUBOID_I = [0, 0, 4, 4, 0, 0, 3, 3, 0, 0, 1, 1]
_CUBOID_J = [1, 2, 6, 7, 4, 5, 2, 6, 3, 7, 5, 6]
_CUBOID_K = [2, 3, 5, 6, 5, 1, 6, 7, 7, 4, 6, 2]


def _box_type_prefix(package_id: str) -> str:
    return package_id.split("-", 1)[0]


def _cuboid_edge_coords(
    x0: int, y0: int, z0: int, x1: int, y1: int, z1: int
) -> tuple[list[int | None], list[int | None], list[int | None]]:
    """Return x, y, z coordinate lists (with None breaks) for the 12 edges of a box."""
    edges = [
        ((x0, y0, z0), (x1, y0, z0)),
        ((x1, y0, z0), (x1, y1, z0)),
        ((x1, y1, z0), (x0, y1, z0)),
        ((x0, y1, z0), (x0, y0, z0)),
        ((x0, y0, z1), (x1, y0, z1)),
        ((x1, y0, z1), (x1, y1, z1)),
        ((x1, y1, z1), (x0, y1, z1)),
        ((x0, y1, z1), (x0, y0, z1)),
        ((x0, y0, z0), (x0, y0, z1)),
        ((x1, y0, z0), (x1, y0, z1)),
        ((x1, y1, z0), (x1, y1, z1)),
        ((x0, y1, z0), (x0, y1, z1)),
    ]
    xs: list[int | None] = []
    ys: list[int | None] = []
    zs: list[int | None] = []
    for (ax, ay, az), (bx, by, bz) in edges:
        xs.extend([ax, bx, None])
        ys.extend([ay, by, None])
        zs.extend([az, bz, None])
    return xs, ys, zs


def _cuboid_mesh_trace(
    pl: Placement,
    color: str,
    hover_text: str,
    type_prefix: str,
    show_legend: bool,
) -> go.Mesh3d:
    x0, y0, z0 = pl.x, pl.y, pl.z
    x1, y1, z1 = pl.x2, pl.y2, pl.z2
    vx = [x0, x1, x1, x0, x0, x1, x1, x0]
    vy = [y0, y0, y1, y1, y0, y0, y1, y1]
    vz = [z0, z0, z0, z0, z1, z1, z1, z1]
    return go.Mesh3d(
        x=vx,
        y=vy,
        z=vz,
        i=_CUBOID_I,
        j=_CUBOID_J,
        k=_CUBOID_K,
        color=color,
        opacity=0.65,
        flatshading=True,
        name=type_prefix,
        legendgroup=type_prefix,
        showlegend=show_legend,
        hoverinfo="text",
        text=hover_text,
    )


def plot_packing(
    solution: PackingSolution,
    packages: list[Package],
    title: str,
    out_html: str | Path,
) -> Path:
    """Render an interactive 3D Plotly visualisation of a PackingSolution to HTML."""
    out_path = Path(out_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    container = solution.container
    pkg_map = {pkg.id: pkg for pkg in packages}
    summary = summarise(solution, packages)

    fig = go.Figure()

    # 1. Container wireframe
    cx, cy, cz = _cuboid_edge_coords(0, 0, 0, container.length, container.width, container.height)
    fig.add_trace(
        go.Scatter3d(
            x=cx,
            y=cy,
            z=cz,
            mode="lines",
            line={"color": "#111111", "width": 4},
            name="Container",
            hoverinfo="skip",
        )
    )

    # 2. Colour map by box type prefix
    type_prefixes = sorted({_box_type_prefix(pkg.id) for pkg in packages})
    color_map = {
        prefix: TYPE_PALETTE[idx % len(TYPE_PALETTE)] for idx, prefix in enumerate(type_prefixes)
    }
    legend_shown: set[str] = set()

    edge_xs: list[int | None] = []
    edge_ys: list[int | None] = []
    edge_zs: list[int | None] = []
    label_xs: list[float] = []
    label_ys: list[float] = []
    label_zs: list[float] = []
    label_texts: list[str] = []
    label_hovers: list[str] = []

    for pl in solution.placements:
        prefix = _box_type_prefix(pl.package_id)
        color = color_map.get(prefix, "#1f77b4")
        pkg = pkg_map.get(pl.package_id)
        weight_kg = pkg.weight if pkg is not None else 0.0
        vol_m3 = pl.volume / 1_000_000.0
        hover_text = (
            f"<b>{pl.package_id}</b><br>"
            f"Pos (x,y,z): ({pl.x}, {pl.y}, {pl.z}) cm<br>"
            f"Dims (dx,dy,dz): ({pl.dx}, {pl.dy}, {pl.dz}) cm<br>"
            f"Volume: {vol_m3:.4f} m³ ({pl.volume:,} cm³)<br>"
            f"Weight: {weight_kg:.2f} kg"
        )

        show_legend = prefix not in legend_shown
        legend_shown.add(prefix)
        fig.add_trace(_cuboid_mesh_trace(pl, color, hover_text, prefix, show_legend))

        bx, by, bz = _cuboid_edge_coords(pl.x, pl.y, pl.z, pl.x2, pl.y2, pl.z2)
        edge_xs.extend(bx)
        edge_ys.extend(by)
        edge_zs.extend(bz)

        label_xs.append(pl.x + pl.dx / 2.0)
        label_ys.append(pl.y + pl.dy / 2.0)
        label_zs.append(pl.z + pl.dz / 2.0)
        label_texts.append(pl.package_id)
        label_hovers.append(hover_text)

    if edge_xs:
        fig.add_trace(
            go.Scatter3d(
                x=edge_xs,
                y=edge_ys,
                z=edge_zs,
                mode="lines",
                line={"color": "#222222", "width": 2},
                name="Box edges",
                showlegend=False,
                hoverinfo="skip",
            )
        )

    if label_texts:
        fig.add_trace(
            go.Scatter3d(
                x=label_xs,
                y=label_ys,
                z=label_zs,
                mode="text",
                text=label_texts,
                textfont={"size": 10, "color": "#111111"},
                hovertext=label_hovers,
                hoverinfo="text",
                name="Box labels",
                showlegend=False,
            )
        )

    packed_ids = {pl.package_id for pl in solution.placements}
    unpacked_ids = [pkg.id for pkg in packages if pkg.id not in packed_ids]
    unused_vol_m3 = max(0.0, container.volume_m3 - summary["packed_volume_m3"])
    unused_pct = max(0.0, 100.0 - summary["utilisation_pct"])
    unpacked_str = ", ".join(unpacked_ids) if unpacked_ids else "none"

    subtitle = (
        f"Method: {solution.method_name} | "
        f"Utilisation: {summary['utilisation_pct']:.2f}% | "
        f"Packed: {summary['n_packed']}/{summary['n_total']} | "
        f"Unused: {unused_vol_m3:.3f} m³ ({unused_pct:.2f}%) | "
        f"Unpacked: [{unpacked_str}]"
    )

    fig.update_layout(
        title={
            "text": f"{title}<br><sup>{subtitle}</sup>",
            "x": 0.5,
            "xanchor": "center",
        },
        scene={
            "aspectmode": "data",
            "xaxis_title": "X: Length (cm)",
            "yaxis_title": "Y: Width (cm)",
            "zaxis_title": "Z: Height (cm)",
        },
        margin={"l": 20, "r": 20, "t": 85, "b": 20},
    )

    fig.write_html(str(out_path), include_plotlyjs="cdn")
    return out_path
