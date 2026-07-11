from __future__ import annotations

from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "release_packages_20260711_011229"


def _svg(version: str, app_name: str, modules: list[str], persistence: str) -> str:
    module_lines = "".join(
        f'<text x="58" y="{352 + index * 25}" class="body">&#8226; {escape(module)}</text>'
        for index, module in enumerate(modules)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="820" viewBox="0 0 1400 820">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f5f8fa"/><stop offset="1" stop-color="#e5eef2"/></linearGradient>
  <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="5" stdDeviation="6" flood-color="#17324d" flood-opacity="0.16"/></filter>
  <marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L0,6 L9,3 z" fill="#557080"/></marker>
</defs>
<rect width="1400" height="820" fill="url(#bg)"/>
<text x="60" y="58" class="title">MSME Cash Flow Projection App {escape(version)} System Architecture</text>
<text x="60" y="88" class="subtitle">Desktop packaged deployment | {escape(app_name)} | Python 3.13</text>

<rect x="50" y="130" width="240" height="140" rx="14" class="box user"/>
<text x="75" y="165" class="heading">Users</text><text x="75" y="193" class="body">CFO / Finance team</text><text x="75" y="218" class="body">Browser on localhost</text><text x="75" y="243" class="body">Excel register uploads</text>

<rect x="360" y="110" width="300" height="180" rx="14" class="box ui"/>
<text x="390" y="150" class="heading">Streamlit UI</text><text x="390" y="180" class="body">{escape(app_name)}.exe</text><text x="390" y="207" class="body">PyInstaller onedir runtime</text><text x="390" y="234" class="body">Port: 8501 / 8502 / 8503</text><text x="390" y="261" class="body">Plotly interactive charts</text>

<rect x="730" y="110" width="300" height="180" rx="14" class="box logic"/>
<text x="760" y="150" class="heading">Data and validation</text><text x="760" y="180" class="body">pandas data frames</text><text x="760" y="207" class="body">openpyxl Excel I/O</text><text x="760" y="234" class="body">Schema normalization</text><text x="760" y="261" class="body">Reconciliation controls</text>

<rect x="1100" y="110" width="250" height="180" rx="14" class="box store"/>
<text x="1130" y="150" class="heading">Persistence</text><text x="1130" y="180" class="body">SQLite</text><text x="1130" y="207" class="body">{escape(persistence)}</text><text x="1130" y="234" class="body">Audit / plan versions</text><text x="1130" y="261" class="body">Runtime data folder</text>

<rect x="250" y="330" width="900" height="330" rx="16" class="box core"/>
<text x="285" y="370" class="heading">Application calculation layer</text>
{module_lines}
<text x="730" y="352" class="body">&#8226; Daily, weekly, and monthly cash projections</text>
<text x="730" y="377" class="body">&#8226; Statistical forecasting and confidence</text>
<text x="730" y="402" class="body">&#8226; Scenario and variance analysis</text>
<text x="730" y="427" class="body">&#8226; Excel / CSV / HTML demo outputs</text>
<text x="730" y="452" class="body">&#8226; Python Decimal and pandas calculations</text>
<text x="730" y="477" class="body">&#8226; statsmodels and scikit-learn runtime support</text>

<line x1="290" y1="200" x2="360" y2="200" class="arrow"/><line x1="660" y1="200" x2="730" y2="200" class="arrow"/><line x1="1030" y1="200" x2="1100" y2="200" class="arrow"/>
<line x1="510" y1="290" x2="510" y2="330" class="arrow"/><line x1="880" y1="290" x2="880" y2="330" class="arrow"/><line x1="1225" y1="290" x2="1110" y2="330" class="arrow"/>
<line x1="700" y1="660" x2="700" y2="735" class="arrow"/>
<rect x="430" y="735" width="540" height="55" rx="12" class="output"/><text x="700" y="769" text-anchor="middle" class="heading">Management outputs: CFO cockpit, controls, funding actions, and demo exports</text>

<style>
.title{{font:700 30px Segoe UI,Arial,sans-serif;fill:#17324d}}.subtitle{{font:16px Segoe UI,Arial,sans-serif;fill:#557080}}.heading{{font:700 18px Segoe UI,Arial,sans-serif;fill:#17324d}}.body{{font:15px Segoe UI,Arial,sans-serif;fill:#253746}}.box{{stroke:#17324d;stroke-width:1.5;filter:url(#shadow)}}.user{{fill:#fff5e8}}.ui{{fill:#e8f3f5}}.logic{{fill:#f1f4e8}}.store{{fill:#f5eaf5}}.core{{fill:#ffffff}}.output{{fill:#d9eef2;stroke:#135a66;stroke-width:1.5;filter:url(#shadow)}}.arrow{{stroke:#557080;stroke-width:2.5;marker-end:url(#arrow)}}
</style></svg>'''


def main() -> None:
    definitions = {
        "V1": (
            "MSMECashFlowProjectionApp.exe",
            ["Input loaders and import validation", "Deterministic forecast engine", "Cash-gap simulation", "SQLite forecast-run persistence"],
            "SQLAlchemy models and forecast runs",
        ),
        "V2": (
            "MSMECashFlowProjectionAppV2.exe",
            ["V1 forecast and validation foundation", "Approved cash-gap action workflow", "Adjusted four-line forecast", "Extended statistical forecasting"],
            "SQLAlchemy models plus approved actions",
        ),
        "V3": (
            "MSMECashFlowProjectionAppV3.exe",
            ["V2 action and statistical foundation", "12-month plan versions and variance", "Manufacturing capacity and cost drivers", "Working capital, treasury, debt, covenants", "Governance controls and audit events"],
            "SQLAlchemy runtime DB plus V3 governance SQLite",
        ),
    }
    for version, (app_name, modules, persistence) in definitions.items():
        folder = ROOT / version
        (folder / "System_Architecture.svg").write_text(_svg(version, app_name, modules, persistence), encoding="utf-8")
        start_here = folder / "START_HERE.txt"
        start_text = start_here.read_text(encoding="utf-8")
        if "System_Architecture.svg" not in start_text:
            start_here.write_text(start_text + "\n7. Open System_Architecture.svg for the technology stack and module flow.\n", encoding="utf-8")
        html = folder / "demo" / f"{version}_Features_and_Usage.html"
        html_text = html.read_text(encoding="utf-8")
        if "System_Architecture.svg" not in html_text:
            html_text = html_text.replace("<section class=\"note\">", '<section><h2>System architecture</h2><p>Open <a href="../System_Architecture.svg">System_Architecture.svg</a> for the application flow and technology stack.</p></section><section class="note">')
            html.write_text(html_text, encoding="utf-8")
        print(f"{version}: {folder / 'System_Architecture.svg'}")


if __name__ == "__main__":
    main()
