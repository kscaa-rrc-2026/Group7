from __future__ import annotations

import os
import sys
from pathlib import Path


def _configure_source_environment() -> None:
    if getattr(sys, "frozen", False):
        root = Path(getattr(sys, "_MEIPASS"))
        runtime_root = Path(sys.executable).resolve().parent
    else:
        root = Path(__file__).resolve().parent
        runtime_root = root
    data_dir = runtime_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MSME_CASHFLOW_DATABASE_URL", f"sqlite:///{data_dir / 'msme_cashflow_v3.db'}")
    os.environ.setdefault("MSME_CASHFLOW_V3_STORE", str(data_dir / "msme_cashflow_v3_governance.db"))


_configure_source_environment()

import streamlit as st

from database import init_db
from msme_cashflow_app_v3.ui.dashboard import render_dashboard
from msme_cashflow_app_v3.ui.theme import apply_v3_theme


@st.cache_resource(show_spinner=False)
def _initialize_database() -> bool:
    init_db()
    return True


def main() -> None:
    st.set_page_config(
        page_title="MSME CFO Planning & Liquidity V3",
        page_icon="₹",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _initialize_database()
    apply_v3_theme()
    render_dashboard()


if __name__ == "__main__":
    main()
