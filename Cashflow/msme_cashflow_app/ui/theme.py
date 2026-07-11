from __future__ import annotations

from collections.abc import Iterable

import streamlit as st


def apply_modern_theme() -> None:
    st.markdown(
        """
        <style>
        :root{--ink:#102a2d;--muted:#617276;--paper:#f4f7f4;--surface:#fff;--line:#dce6e1;--brand:#0b6b61;--deep:#06483f;--accent:#e89b2c;--accent-soft:#fff3dc}
        .stApp{background:radial-gradient(circle at 88% 2%,rgba(91,171,153,.14),transparent 25rem),linear-gradient(180deg,#f9fbf9 0%,var(--paper) 100%);color:var(--ink)}
        html,body,[class*="css"]{font-family:"Aptos","Trebuchet MS",sans-serif}h1,h2,h3,[data-testid="stMetricLabel"]{font-family:"Bahnschrift","Aptos Display",sans-serif;letter-spacing:-.015em}
        [data-testid="stHeader"]{background:transparent}[data-testid="stAppDeployButton"],[data-testid="stMainMenu"],[data-testid="stToolbarActions"]{display:none!important}
        [data-testid="stSidebar"]{background:linear-gradient(180deg,#0d302f 0%,#102725 100%);border-right:1px solid rgba(255,255,255,.08)}[data-testid="stSidebar"] *{color:#edf7f4}
        [data-testid="stSidebar"] [data-baseweb="input"],[data-testid="stSidebar"] [data-baseweb="select"]>div,[data-testid="stSidebar"] [data-baseweb="base-input"]{background:rgba(255,255,255,.09);border-color:rgba(255,255,255,.16)}
        [data-testid="stSidebar"] input{color:var(--ink)!important}[data-testid="stSidebar"] div[data-baseweb="select"]>div *{color:var(--ink)!important}
        [data-testid="stSidebar"] div[data-testid="stExpander"]{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.19)}[data-testid="stSidebar"] div[data-testid="stExpander"] details>summary{background:#153c39!important}[data-testid="stSidebar"] div[data-testid="stExpander"] details>summary *{color:#f3fbf8!important}
        .block-container{max-width:1500px;padding-top:1.35rem;padding-bottom:3rem}.modern-hero{position:relative;overflow:hidden;padding:1.55rem 1.7rem;border-radius:22px;color:#f7fffc;background:linear-gradient(120deg,var(--deep),var(--brand));box-shadow:0 18px 45px rgba(9,61,55,.18);margin-bottom:1rem}.modern-hero:after{content:"";position:absolute;width:230px;height:230px;border-radius:50%;right:-70px;top:-105px;border:34px solid rgba(255,255,255,.08)}
        .modern-eyebrow{font-size:.73rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;opacity:.78}.modern-hero h1{margin:.35rem 0 .2rem;font-size:clamp(1.7rem,3vw,2.55rem);color:#fff}.modern-hero p{margin:0;max-width:800px;color:#d8eeea}.modern-status{display:flex;flex-wrap:wrap;gap:.5rem;margin-top:1rem}.modern-chip{border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.10);border-radius:999px;padding:.35rem .65rem;font-size:.78rem}
        .modern-kicker{color:var(--brand);font-weight:800;font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;margin-bottom:.1rem}.modern-action{border:1px solid #efc77f;border-left:5px solid var(--accent);background:linear-gradient(90deg,var(--accent-soft),#fffaf0);color:#633f07;border-radius:13px;padding:.8rem 1rem;margin:.55rem 0 1rem}.modern-action strong{display:block;margin-bottom:.15rem}
        [data-testid="stMetric"]{background:rgba(255,255,255,.88);border:1px solid var(--line);border-radius:16px;padding:.9rem 1rem;box-shadow:0 8px 24px rgba(21,72,63,.06)}[data-testid="stMetricValue"]{color:var(--ink);font-size:1.55rem}[data-testid="stMetricLabel"]{color:var(--muted)!important}
        [data-testid="stTabs"] [data-baseweb="tab-list"]{gap:.25rem;background:#e9f0ec;padding:.3rem;border-radius:14px}[data-testid="stTabs"] button[role="tab"]{border-radius:10px;padding:.55rem .8rem;color:var(--muted)}[data-testid="stTabs"] button[aria-selected="true"]{background:#fff;color:var(--deep)!important;box-shadow:0 4px 14px rgba(16,42,45,.08)}
        [data-testid="stDataFrame"],[data-testid="stPlotlyChart"]{border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#fff}div.stButton>button[kind="primary"],div.stFormSubmitButton>button[kind="primary"]{background:var(--accent);color:#322000;border:0;font-weight:800}div.stButton>button,div.stFormSubmitButton>button{border-radius:10px;min-height:2.7rem}div[data-testid="stExpander"]{border-color:var(--line);border-radius:13px;background:rgba(255,255,255,.68)}
        @media(max-width:760px){.block-container{padding-left:1rem;padding-right:1rem}.modern-hero{border-radius:16px;padding:1.2rem}[data-testid="stTabs"] [data-baseweb="tab-list"]{overflow-x:auto}}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_product_hero(version: str, eyebrow: str, title: str, description: str, chips: Iterable[str]) -> None:
    chip_html = "".join(f'<span class="modern-chip">{chip}</span>' for chip in chips)
    st.markdown(
        f'<div class="modern-hero"><div class="modern-eyebrow">{eyebrow} / {version}</div><h1>{title}</h1><p>{description}</p><div class="modern-status">{chip_html}</div></div>',
        unsafe_allow_html=True,
    )


def action_required(title: str, detail: str) -> None:
    st.markdown(f'<div class="modern-action"><strong>{title}</strong>{detail}</div>', unsafe_allow_html=True)


def section_intro(kicker: str, title: str, detail: str) -> None:
    st.markdown(f'<div class="modern-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.subheader(title)
    st.caption(detail)
