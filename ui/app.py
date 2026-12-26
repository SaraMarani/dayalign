"""Streamlit entry point: add numbered Python pages under ui/pages/."""

import sys
from pathlib import Path

import streamlit as st

UI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(UI_DIR.parent))

st.set_page_config(page_title="DayAlign", page_icon="📅")
paths = sorted((UI_DIR / "pages").glob("[0-9]*_*.py"))
if not paths:
    st.info("هنوز صفحه‌ای اضافه نشده است.")
else:
    st.navigation([st.Page(path.relative_to(UI_DIR)) for path in paths]).run()
