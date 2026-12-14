"""Smoke test: the Streamlit app starts and the Overview dashboard renders without an error."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_overview_page_loads():
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception and not at.error
    assert any("Retail command centre" in m.value for m in at.markdown)
