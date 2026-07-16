from __future__ import annotations

import streamlit as st

from database import init_db
from msme_cashflow_app_v2.ui.dashboard import render_dashboard
from msme_cashflow_app.ui.theme import apply_modern_theme


@st.cache_resource(show_spinner=False)
def _initialize_database() -> bool:
    init_db()
    return True


def main() -> None:
    st.set_page_config(
        page_title="MSME Cash Flow Projection App V2",
        page_icon="INR",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _initialize_database()
    apply_modern_theme()
    render_dashboard()


if __name__ == "__main__":
    main()
