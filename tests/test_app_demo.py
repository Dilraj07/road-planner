"""AppTest verification for the Streamlit Co-Design Simulator (`app_demo.py`)."""
from __future__ import annotations

import pathlib

from streamlit.testing.v1 import AppTest

APP_PATH = str(pathlib.Path(__file__).resolve().parents[1] / "app_demo.py")


def test_streamlit_app_renders_without_exceptions() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception, f"AppTest raised: {at.exception}"
    assert len(at.metric) >= 5
    # Verify toggling vehicle screen runs live solve cleanly
    at.selectbox[2].set_value("OFF (Unscreened)").run()
    assert not at.exception
