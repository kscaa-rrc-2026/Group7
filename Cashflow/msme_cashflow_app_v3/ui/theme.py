from __future__ import annotations

import streamlit as st


def apply_v3_theme() -> None:
    """Apply the offline-safe V3 visual system without changing Streamlit behavior."""
    st.markdown(
        """
        <style>
        :root {
            --ink: #102a2d;
            --muted: #617276;
            --paper: #f4f7f4;
            --surface: #ffffff;
            --line: #dce6e1;
            --brand: #0b6b61;
            --brand-deep: #06483f;
            --accent: #e89b2c;
            --accent-soft: #fff3dc;
            --danger: #b94a48;
        }
        .stApp {
            background:
                radial-gradient(circle at 88% 2%, rgba(91, 171, 153, .14), transparent 25rem),
                linear-gradient(180deg, #f9fbf9 0%, var(--paper) 100%);
            color: var(--ink);
        }
        html, body, [class*="css"] {
            font-family: "Aptos", "Trebuchet MS", sans-serif;
        }
        h1, h2, h3, [data-testid="stMetricLabel"] {
            font-family: "Bahnschrift", "Aptos Display", sans-serif;
            letter-spacing: -.015em;
        }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stAppDeployButton"], [data-testid="stMainMenu"], [data-testid="stToolbarActions"] { display: none !important; }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0d302f 0%, #102725 100%);
            border-right: 1px solid rgba(255,255,255,.08);
        }
        [data-testid="stSidebar"] * { color: #edf7f4; }
        [data-testid="stSidebar"] [data-baseweb="input"],
        [data-testid="stSidebar"] [data-baseweb="select"] > div,
        [data-testid="stSidebar"] [data-baseweb="base-input"] {
            background: rgba(255,255,255,.09);
            border-color: rgba(255,255,255,.16);
        }
        [data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.12); }
        .block-container { max-width: 1500px; padding-top: 1.35rem; padding-bottom: 3rem; }
        .v3-hero {
            position: relative;
            overflow: hidden;
            padding: 1.55rem 1.7rem;
            border-radius: 22px;
            color: #f7fffc;
            background: linear-gradient(120deg, var(--brand-deep), var(--brand));
            box-shadow: 0 18px 45px rgba(9, 61, 55, .18);
            margin-bottom: 1rem;
        }
        .v3-hero:after {
            content: "";
            position: absolute;
            width: 230px; height: 230px; border-radius: 50%;
            right: -70px; top: -105px;
            border: 34px solid rgba(255,255,255,.08);
        }
        .v3-eyebrow { font-size: .73rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; opacity: .78; }
        .v3-hero h1 { margin: .35rem 0 .2rem; font-size: clamp(1.7rem, 3vw, 2.55rem); color: #fff; }
        .v3-hero p { margin: 0; max-width: 760px; color: #d8eeea; }
        .v3-status-row { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1rem; }
        .v3-chip { border: 1px solid rgba(255,255,255,.22); background: rgba(255,255,255,.10); border-radius: 999px; padding: .35rem .65rem; font-size: .78rem; }
        .v3-section-kicker { color: var(--brand); font-weight: 800; font-size: .72rem; letter-spacing: .12em; text-transform: uppercase; margin-bottom: .1rem; }
        .v3-action-panel {
            border: 1px solid #efc77f;
            border-left: 5px solid var(--accent);
            background: linear-gradient(90deg, var(--accent-soft), #fffaf0);
            color: #633f07;
            border-radius: 13px;
            padding: .8rem 1rem;
            margin: .55rem 0 1rem;
        }
        .v3-action-panel strong { display: block; margin-bottom: .15rem; }
        [data-testid="stMetric"] {
            background: rgba(255,255,255,.86);
            border: 1px solid var(--line);
            border-radius: 16px;
            padding: .9rem 1rem;
            box-shadow: 0 8px 24px rgba(21, 72, 63, .06);
        }
        [data-testid="stMetricValue"] { color: var(--ink); font-size: 1.55rem; }
        [data-testid="stMetricLabel"] { color: var(--muted) !important; }
        [data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: .25rem; background: #e9f0ec; padding: .3rem; border-radius: 14px;
        }
        [data-testid="stTabs"] button[role="tab"] { border-radius: 10px; padding: .55rem .8rem; color: var(--muted); }
        [data-testid="stTabs"] button[aria-selected="true"] { background: #fff; color: var(--brand-deep) !important; box-shadow: 0 4px 14px rgba(16,42,45,.08); }
        [data-testid="stDataFrame"], [data-testid="stPlotlyChart"] {
            border: 1px solid var(--line); border-radius: 14px; overflow: hidden; background: #fff;
        }
        div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] {
            background: var(--accent); color: #322000; border: 0; font-weight: 800;
        }
        div.stButton > button, div.stFormSubmitButton > button { border-radius: 10px; min-height: 2.7rem; }
        div[data-testid="stExpander"] { border-color: var(--line); border-radius: 13px; background: rgba(255,255,255,.68); }
        [data-testid="stSidebar"] div[data-testid="stExpander"] { background: rgba(255,255,255,.06); border-color: rgba(255,255,255,.19); }
        [data-testid="stSidebar"] div[data-testid="stExpander"] details { background: transparent; }
        [data-testid="stSidebar"] div[data-testid="stExpander"] details > summary { background: #153c39 !important; }
        [data-testid="stSidebar"] div[data-testid="stExpander"] details > summary * { color: #f3fbf8 !important; }
        [data-testid="stSidebar"] input { color: var(--ink) !important; }
        [data-testid="stSidebar"] div[data-baseweb="select"] > div * { color: var(--ink) !important; }
        .v3-footnote { color: var(--muted); font-size: .78rem; }
        @media (max-width: 760px) {
            .block-container { padding-left: 1rem; padding-right: 1rem; }
            .v3-hero { border-radius: 16px; padding: 1.2rem; }
            [data-testid="stTabs"] [data-baseweb="tab-list"] { overflow-x: auto; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(as_of_date, fiscal_year: str, source_label: str) -> None:
    st.markdown(
        f"""
        <div class="v3-hero">
          <div class="v3-eyebrow">Finance command centre / V3</div>
          <h1>Cash clarity for faster decisions.</h1>
          <p>One view of liquidity, operating drivers, funding choices and governance across the next 12 months.</p>
          <div class="v3-status-row">
            <span class="v3-chip">As of {as_of_date:%d %b %Y}</span>
            <span class="v3-chip">{fiscal_year}</span>
            <span class="v3-chip">{source_label}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def action_required(title: str, detail: str) -> None:
    st.markdown(
        f'<div class="v3-action-panel"><strong>{title}</strong>{detail}</div>',
        unsafe_allow_html=True,
    )


def section_intro(kicker: str, title: str, detail: str) -> None:
    st.markdown(f'<div class="v3-section-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.subheader(title)
    st.caption(detail)
