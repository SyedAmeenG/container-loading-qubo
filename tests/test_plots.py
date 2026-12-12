"""Tests for Matplotlib PNG and rotating GIF utilities in src.plots."""

from pathlib import Path

from src.baseline import pack_extreme_point
from src.dataset import load_instance_json
from src.plots import make_rotating_gif, plot_packing_png

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


def test_plot_packing_png_and_gif_created(tmp_path: Path) -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    sol = pack_extreme_point(container, packages, sort_rule="volume", min_support=0.75)

    png_path = tmp_path / "small.png"
    plot_packing_png(sol, packages, title="Small Test PNG", path=png_path)
    assert png_path.exists()
    assert png_path.stat().st_size > 5000

    gif_path = tmp_path / "small.gif"
    make_rotating_gif(sol, packages, title="Small Test GIF", path=gif_path, n_frames=6, fps=10)
    assert gif_path.exists()
    assert gif_path.stat().st_size > 2000
