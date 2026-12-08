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
    assert "Support ratio:" in content


def test_plot_packing_marks_unsupported_boxes(tmp_path: Path) -> None:
    from src.model import Container, Package, PackingSolution, Placement

    container = Container(length=100, width=100, height=100, max_weight=1000.0)
    p1 = Package("T1-01", 10, 10, 10, 1.0, (True, True, True))
    p2 = Package("T1-02", 10, 10, 10, 1.0, (True, True, True))
    # T1-02 sits with 50% support (< 75%), so it should be flagged with (!) and legend entry.
    sol = PackingSolution(
        container=container,
        placements=[
            Placement("T1-01", 0, 0, 0, 10, 10, 10),
            Placement("T1-02", 5, 0, 10, 10, 10, 10),
        ],
        method_name="test",
    )
    out_html = tmp_path / "unsupported_test.html"
    plot_packing(sol, [p1, p2], title="Unsupported Test", out_html=out_html)
    content = out_html.read_text(encoding="utf-8")
    assert "T1-02 (!)" in content
    # Plotly escapes '<' as '\u003c' inside inline JSON scripts.
    assert "unsupported (\\u003c75%)" in content or "unsupported (<75%)" in content

