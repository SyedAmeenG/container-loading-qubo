"""Streamlit AppTest smoke tests verifying every page renders without exception."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py")
PAGES = (
    "Overview",
    "Results",
    "3D Layout Viewer",
    "Live Run",
    "Penalty Sweep",
    "Hardware Readiness",
    "About",
)


def test_all_streamlit_pages_render_without_exception() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception

    for page_name in PAGES:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception, f"Exception on page {page_name!r}: {at.exception}"
