"""Unit tests for Plotly 3D packing visualisation."""

from pathlib import Path

from src.baseline import pack_extreme_point
from src.dataset import load_instance_json
from src.viz import plot_packing

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


def test_plot_packing_writes_non_empty_html(tmp_path: Path) -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    sol = pack_extreme_point(container, packages, sort_rule="volume")
    out_html = tmp_path / "small_test.html"
    written = plot_packing(sol, packages, title="Small Test", out_html=out_html)
    assert written.exists()
    content = written.read_text(encoding="utf-8")
    assert len(content) > 500
    assert "plotly" in content.lower()
