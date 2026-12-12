"""Matplotlib PNG and GIF plotting utilities (white background, colour-blind-safe)."""

from __future__ import annotations

import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
from PIL import Image

from src.baseline import placement_support_ratio
from src.metrics import summarise
from src.model import Container, Package, PackingSolution, Placement

# Okabe-Ito + extended colour-blind-safe palette (up to 15 distinct colours)
CB_PALETTE = [
    "#0072B2",  # blue
    "#E69F00",  # orange
    "#009E73",  # bluish green
    "#CC79A7",  # reddish purple
    "#56B4E9",  # sky blue
    "#D55E00",  # vermillion
    "#F0E442",  # yellow
    "#332288",  # indigo
    "#44AA99",  # teal
    "#882255",  # wine
    "#117733",  # forest green
    "#999933",  # olive
    "#88CCEE",  # cyan
    "#AA4499",  # purple
    "#661100",  # brown
]

HATCH_PATTERNS = ["", "//", "\\\\", "xx", "..", "++", "--", "||"]

plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
    }
)


def type_color_map(packages: list[Package]) -> dict[str, str]:
    """Map sorted box type prefixes (e.g. 'T3') deterministically to colour-blind-safe colours."""
    prefixes = sorted({pkg.id.split("-", 1)[0] for pkg in packages})
    return {p: CB_PALETTE[i % len(CB_PALETTE)] for i, p in enumerate(prefixes)}


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return 0.299 * r + 0.587 * g + 0.114 * b


def _contrast_text(hex_color: str) -> str:
    return "#111111" if _luminance(hex_color) >= 0.55 else "#ffffff"


def _draw_wireframe_3d(ax: plt.Axes, container: Container) -> None:
    L, W, H = container.length, container.width, container.height
    edges = [
        ((0, 0, 0), (L, 0, 0)),
        ((L, 0, 0), (L, W, 0)),
        ((L, W, 0), (0, W, 0)),
        ((0, W, 0), (0, 0, 0)),
        ((0, 0, H), (L, 0, H)),
        ((L, 0, H), (L, W, H)),
        ((L, W, H), (0, W, H)),
        ((0, W, H), (0, 0, H)),
        ((0, 0, 0), (0, 0, H)),
        ((L, 0, 0), (L, 0, H)),
        ((L, W, 0), (L, W, H)),
        ((0, W, 0), (0, W, H)),
    ]
    for (x0, y0, z0), (x1, y1, z1) in edges:
        ax.plot([x0, x1], [y0, y1], [z0, z1], color="#111111", linewidth=1.2, zorder=1)


def _cuboid_faces(pl: Placement) -> list[list[tuple[int, int, int]]]:
    x0, y0, z0 = pl.x, pl.y, pl.z
    x1, y1, z1 = pl.x2, pl.y2, pl.z2
    return [
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
        [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
    ]


def draw_isometric_ax(
    ax: plt.Axes,
    solution: PackingSolution,
    color_map: dict[str, str],
    elev: float = 24.0,
    azim: float = -55.0,
    subtitle: str = "",
) -> None:
    """Draw isometric 3D container and boxes onto an existing 3D Matplotlib axis."""
    container = solution.container
    placements = solution.placements
    _draw_wireframe_3d(ax, container)

    for idx, pl in enumerate(placements):
        prefix = pl.package_id.split("-", 1)[0]
        color = color_map.get(prefix, "#0072B2")
        sup = placement_support_ratio(pl, placements[:idx] + placements[idx + 1 :])
        unsupported = sup + 1e-9 < 0.75
        edge_color = "#D55E00" if unsupported else "#1F1F1F"
        edge_lw = 2.0 if unsupported else 0.7
        poly = Poly3DCollection(
            _cuboid_faces(pl),
            facecolors=color,
            edgecolors=edge_color,
            linewidths=edge_lw,
            alpha=0.85,
        )
        ax.add_collection3d(poly)

    ax.set_xlim(0, container.length)
    ax.set_ylim(0, container.width)
    ax.set_zlim(0, container.height)
    ax.set_box_aspect((container.length, container.width, container.height))
    ax.set_xlabel("X Length (cm)", labelpad=8)
    ax.set_ylabel("Y Width (cm)", labelpad=8)
    ax.set_zlabel("Z Height (cm)", labelpad=6)
    ax.view_init(elev=elev, azim=azim)
    if subtitle:
        ax.set_title(subtitle, fontsize=10, pad=8)


def plot_packing_png(
    solution: PackingSolution,
    packages: list[Package],
    title: str,
    path: str | Path,
) -> Path:
    """Render 3-panel PNG (isometric 3D, top-down X-Y, side X-Z) at dpi=200."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    container = solution.container
    placements = solution.placements
    summary = summarise(solution, packages)
    cmap = type_color_map(packages)

    fig = plt.figure(figsize=(16, 6.5), dpi=200, facecolor="white")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.35, 1.0, 1.0], wspace=0.25)

    ax3d = fig.add_subplot(gs[0, 0], projection="3d")
    draw_isometric_ax(ax3d, solution, cmap, subtitle="Isometric 3D View")

    ax_top = fig.add_subplot(gs[0, 1])
    ax_side = fig.add_subplot(gs[0, 2])

    # Sort back-to-front for cleaner 2D overlap display
    top_order = sorted(range(len(placements)), key=lambda i: (placements[i].z, placements[i].z2))
    side_order = sorted(range(len(placements)), key=lambda i: (placements[i].y, placements[i].y2))

    has_unsupported = False
    sup_cache: dict[int, float] = {}
    for idx, pl in enumerate(placements):
        sup = placement_support_ratio(pl, placements[:idx] + placements[idx + 1 :])
        sup_cache[idx] = sup
        if sup + 1e-9 < 0.75:
            has_unsupported = True

    for idx in top_order:
        pl = placements[idx]
        color = cmap.get(pl.package_id.split("-", 1)[0], "#0072B2")
        unsup = sup_cache[idx] + 1e-9 < 0.75
        rect = mpatches.Rectangle(
            (pl.x, pl.y),
            pl.dx,
            pl.dy,
            facecolor=color,
            edgecolor="#D55E00" if unsup else "#1A1A1A",
            linewidth=2.0 if unsup else 0.8,
            alpha=0.82,
        )
        ax_top.add_patch(rect)
        lbl = f"{pl.package_id} (!)" if unsup else pl.package_id
        ax_top.text(
            pl.x + pl.dx / 2.0,
            pl.y + pl.dy / 2.0,
            lbl,
            ha="center",
            va="center",
            fontsize=6.5,
            color=_contrast_text(color),
            weight="bold",
        )

    ax_top.set_xlim(0, container.length)
    ax_top.set_ylim(0, container.width)
    ax_top.set_aspect("equal", adjustable="box")
    ax_top.set_xlabel("X Length (cm)")
    ax_top.set_ylabel("Y Width (cm)")
    ax_top.set_title("Top-Down View (X-Y)")
    ax_top.grid(True, linestyle=":", alpha=0.35)

    for idx in side_order:
        pl = placements[idx]
        color = cmap.get(pl.package_id.split("-", 1)[0], "#0072B2")
        unsup = sup_cache[idx] + 1e-9 < 0.75
        rect = mpatches.Rectangle(
            (pl.x, pl.z),
            pl.dx,
            pl.dz,
            facecolor=color,
            edgecolor="#D55E00" if unsup else "#1A1A1A",
            linewidth=2.0 if unsup else 0.8,
            alpha=0.82,
        )
        ax_side.add_patch(rect)
        lbl = f"{pl.package_id} (!)" if unsup else pl.package_id
        ax_side.text(
            pl.x + pl.dx / 2.0,
            pl.z + pl.dz / 2.0,
            lbl,
            ha="center",
            va="center",
            fontsize=6.5,
            color=_contrast_text(color),
            weight="bold",
        )

    ax_side.set_xlim(0, container.length)
    ax_side.set_ylim(0, container.height)
    ax_side.set_aspect("equal", adjustable="box")
    ax_side.set_xlabel("X Length (cm)")
    ax_side.set_ylabel("Z Height (cm)")
    ax_side.set_title("Side View (X-Z)")
    ax_side.grid(True, linestyle=":", alpha=0.35)

    packed_ids = {pl.package_id for pl in placements}
    unpacked_ids = [pkg.id for pkg in packages if pkg.id not in packed_ids]
    unused_m3 = max(0.0, container.volume_m3 - summary["packed_volume_m3"])
    unpacked_str = ", ".join(unpacked_ids) if unpacked_ids else "none"
    if len(unpacked_str) > 95:
        unpacked_str = unpacked_str[:92] + "..."

    subtitle = (
        f"Method: {solution.method_name} | Util: {summary['utilisation_pct']:.2f}% | "
        f"Packed: {summary['n_packed']}/{summary['n_total']} | "
        f"Unused: {unused_m3:.3f} m³ | Unpacked: [{unpacked_str}]"
    )
    fig.suptitle(f"{title}\n{subtitle}", fontsize=12, fontweight="bold", y=0.98)

    if has_unsupported:
        patch = mpatches.Patch(
            facecolor="none", edgecolor="#D55E00", linewidth=2.0, label="Support < 0.75 (!)"
        )
        ax_side.legend(handles=[patch], loc="upper right", frameon=True)

    fig.subplots_adjust(top=0.82, bottom=0.12, left=0.04, right=0.98)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out_path


def make_rotating_gif(
    solution: PackingSolution,
    packages: list[Package],
    title: str,
    path: str | Path,
    n_frames: int = 36,
    fps: int = 10,
) -> Path:
    """Render a compact 36-frame rotating 3D GIF at 10 fps."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmap = type_color_map(packages)
    summary = summarise(solution, packages)

    frames: list[Image.Image] = []
    angles = np.linspace(-60.0, 300.0, n_frames, endpoint=False)

    fig = plt.figure(figsize=(6.0, 4.8), dpi=90, facecolor="white")
    ax = fig.add_subplot(111, projection="3d")

    subtitle = (
        f"{solution.method_name} | Util: {summary['utilisation_pct']:.2f}% "
        f"({summary['n_packed']}/{summary['n_total']} boxes)"
    )

    for azim in angles:
        ax.cla()
        draw_isometric_ax(ax, solution, cmap, elev=24.0, azim=float(azim))
        ax.set_title(f"{title}\n{subtitle}", fontsize=10, pad=6)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=90, facecolor="white")
        buf.seek(0)
        img = Image.open(buf).convert("P", palette=Image.Palette.ADAPTIVE, colors=128)
        frames.append(img.copy())
        buf.close()

    plt.close(fig)
    duration_ms = int(round(1000 / fps))
    frames[0].save(
        out_path,
        save_all=True,
        append_images=frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
    )
    return out_path
