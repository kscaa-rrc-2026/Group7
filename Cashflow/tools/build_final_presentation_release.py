from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.add_architecture_diagrams import _svg
from tools.build_demo_packages import build_logic_workbook
from tools.build_enterprise_v3_release import _v3_demo_html


OUTPUT = ROOT / f"FINAL_MSME_CASHFLOW_PRESENTATION_PACKAGE_{datetime.now():%Y%m%d_%H%M%S}"
SAMPLES = ROOT / "sample_data_v2"
DOCS = ROOT / "docs"


def _latest(pattern: str, bundle_name: str, excluded_prefix: str | None = None) -> Path:
    candidates = [path for path in ROOT.glob(pattern) if not excluded_prefix or not path.name.startswith(excluded_prefix)]
    if not candidates:
        raise FileNotFoundError(pattern)
    return max(candidates, key=lambda path: path.stat().st_mtime) / bundle_name


def _copy_samples(destination: Path) -> None:
    for category, pattern in [("regular", "*_Sample_60.xlsx"), ("edge_cases", "*_Edge_Cases_60.xlsx")]:
        folder = destination / "samples" / category
        folder.mkdir(parents=True, exist_ok=True)
        for source in sorted(SAMPLES.glob(pattern)):
            shutil.copy2(source, folder / source.name)


def _clean_runtime(destination: Path) -> None:
    data = destination / "data"
    data.mkdir(parents=True, exist_ok=True)
    for database in data.glob("*.db"):
        database.unlink()
    caches = list((destination / "_internal").rglob("__pycache__"))
    for cache in caches:
        shutil.rmtree(cache)


def _architecture(version: str, executable: str) -> str:
    modules = {
        "V1": ["Validated sales, purchase, and bank inputs", "Daily cash roll-forward", "Scenario timing and assumptions", "Cash-gap detection and recommendations", "Payment behavior and saved runs"],
        "V2": ["V1 forecasting foundation", "Approved cash-gap action workflow", "Four-line adjusted forecast", "Collection, payment, and funding actions", "Extended statistics and confidence"],
        "V3": ["CFO cockpit and 12-month plan", "13-week liquidity and funding waterfall", "Manufacturing and working capital", "Stress testing, debt, and covenants", "Plan controls, approval, and freeze"],
    }[version]
    persistence = "SQLAlchemy and local SQLite" if version != "V3" else "SQLAlchemy runtime DB plus V3 governance SQLite"
    return _svg(version, executable, modules, persistence)


def _modern_guide(version: str, executable: str, screenshot: str) -> str:
    content = {
        "V1": {
            "title": "See the cash position before it becomes a problem.",
            "subtitle": "Validated daily cash forecasting from receivables, payables, assumptions and scenario timing.",
            "features": ["30/60/90-day cash", "Lowest cash and funding requirement", "Expected, conservative and optimistic timing", "Payment behavior and model confidence", "CSV/Excel exports and saved runs"],
            "effects": [("Opening cash", "Shifts the full daily cash path"), ("Scenario", "Changes receipt timing and future-order probability"), ("Horizon", "Changes the number of forecast days"), ("Source upload", "Replaces sample schedules after validation")],
        },
        "V2": {
            "title": "Turn a projected cash gap into an owned action.",
            "subtitle": "Action-adjusted cash forecasting with approval, persistence and explicit model confidence.",
            "features": ["Base, assumption, action-adjusted and statistical lines", "Collection and supplier-payment actions", "Funding actions", "Approval-controlled application", "Sales, purchase, fixed-cost and seasonal models"],
            "effects": [("Approve action", "Allows the action to affect the adjusted forecast"), ("Revised date", "Moves the selected cash event"), ("Revised amount", "Changes the approved cash event value"), ("Funding action", "Adds approved liquidity without changing operations")],
        },
    }[version]
    feature_html = "".join(f"<li>{item}</li>" for item in content["features"])
    effect_html = "".join(f"<tr><td>{name}</td><td>{effect}</td></tr>" for name, effect in content["effects"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{version} Modern UI Guide</title>
<style>:root{{--ink:#102a2d;--muted:#617276;--paper:#f4f7f4;--brand:#0b6b61;--deep:#06483f;--accent:#e89b2c;--line:#dce6e1}}*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 Aptos,"Trebuchet MS",sans-serif}}header{{padding:58px 7vw;color:white;background:linear-gradient(120deg,var(--deep),var(--brand))}}h1{{font:700 clamp(2rem,5vw,4rem)/1.05 Bahnschrift,Aptos,sans-serif;margin:.3rem 0}}main{{max-width:1200px;margin:auto;padding:30px 20px 70px}}section{{background:white;border:1px solid var(--line);border-radius:18px;padding:28px;margin:18px 0;box-shadow:0 12px 35px #15483f0d}}.shot{{width:100%;border:1px solid var(--line);border-radius:14px;box-shadow:0 15px 35px #102a2d1a}}.action{{border-left:5px solid var(--accent);background:#fff4df;padding:15px;border-radius:10px}}table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:12px;border-bottom:1px solid var(--line)}}code{{background:#edf3ef;padding:2px 6px;border-radius:5px}}</style></head><body>
<header><div>{version} / MODERN UI</div><h1>{content['title']}</h1><p>{content['subtitle']}</p></header><main>
<section><h2>Start the application</h2><ol><li>Double-click <code>{executable}</code>.</li><li>Start with sample data.</li><li>Review the key metrics and chart.</li><li>Use regular uploads, then edge cases if time permits.</li></ol><div class="action">Close older versions first. {version} uses localhost port {'8501' if version == 'V1' else '8502'}.</div></section>
<section><h2>Modern workspace</h2><img class="shot" src="assets/{screenshot}" alt="{version} modern executable screenshot"></section>
<section><h2>Key features</h2><ul>{feature_html}</ul></section>
<section><h2>What changes when an input changes?</h2><table><thead><tr><th>Input or action</th><th>Direct effect</th></tr></thead><tbody>{effect_html}</tbody></table></section>
<section><h2>Presentation support</h2><p>Open <a href="../../START_PRESENTATION_HERE.html">START_PRESENTATION_HERE.html</a> for the talk track, computations and likely questions. Open <a href="../System_Architecture.svg">System_Architecture.svg</a> for the technology flow.</p></section>
</main></body></html>"""


def _start_here(version: str, executable: str, header: str) -> str:
    return f"""MSME CASH FLOW {version} - MODERN PRESENTATION BUILD

EXPECTED HEADER: {header}

1. Close any older {version} app or browser tab.
2. Double-click {executable}.
3. Start with the built-in sample data.
4. Open demo\{version}_Features_and_Usage.html for the visual walkthrough.
5. Open demo\Excel_Logic_Demonstration_{version}.xlsx for formula illustrations.
6. Use samples\regular for uploads and samples\edge_cases for validation demonstrations.
7. Open ..\START_PRESENTATION_HERE.html for presenter notes.

Keep the executable beside its _internal and data folders.
"""


def _build_version(version: str, source: Path, executable: str, screenshot_source: Path) -> None:
    destination = OUTPUT / version
    shutil.copytree(source, destination)
    _clean_runtime(destination)
    _copy_samples(destination)
    (destination / "System_Architecture.svg").write_text(_architecture(version, executable), encoding="utf-8")
    demo = destination / "demo"
    assets = demo / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    build_logic_workbook(version, demo / f"Excel_Logic_Demonstration_{version}.xlsx")
    if version in {"V1", "V2"}:
        screenshot_name = f"{version}-modern-executable.png"
        shutil.copy2(screenshot_source, assets / screenshot_name)
        (demo / f"{version}_Features_and_Usage.html").write_text(_modern_guide(version, executable, screenshot_name), encoding="utf-8")
        header = "See the cash position before it becomes a problem." if version == "V1" else "Turn a projected cash gap into an owned action."
    else:
        for image in sorted((DOCS / "v3_demo_screenshots").glob("*.png")):
            shutil.copy2(image, assets / image.name)
        (demo / "V3_Features_and_Usage.html").write_text(_v3_demo_html(), encoding="utf-8")
        header = "Cash clarity for faster decisions."
        version_docs = destination / "docs"
        version_docs.mkdir(parents=True, exist_ok=True)
        for source_doc in DOCS.glob("V3_*.md"):
            shutil.copy2(source_doc, version_docs / source_doc.name)
    docs = destination / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for notes in ["PRESENTATION_SPEAKING_NOTES.md", "PRESENTATION_SPEAKING_NOTES.html"]:
        shutil.copy2(DOCS / notes, docs / notes)
    (destination / "START_HERE.txt").write_text(_start_here(version, executable, header), encoding="utf-8")


def main() -> None:
    v1 = _latest("dist_build_20*", "MSMECashFlowProjectionApp", excluded_prefix="dist_build_v")
    v2 = _latest("dist_build_v2_modern_*", "MSMECashFlowProjectionAppV2")
    v3 = _latest("dist_build_v3_*", "MSMECashFlowProjectionAppV3")
    OUTPUT.mkdir(parents=True, exist_ok=False)
    _build_version("V1", v1, "MSMECashFlowProjectionApp.exe", DOCS / "final_exec_screenshots" / "V1-executable.png")
    _build_version("V2", v2, "MSMECashFlowProjectionAppV2.exe", DOCS / "final_exec_screenshots" / "V2-executable.png")
    _build_version("V3", v3, "MSMECashFlowProjectionAppV3.exe", DOCS / "v3_demo_screenshots" / "01-cfo-cockpit.png")
    shutil.copy2(DOCS / "PRESENTATION_SPEAKING_NOTES.md", OUTPUT / "PRESENTATION_SPEAKING_NOTES.md")
    shutil.copy2(DOCS / "PRESENTATION_SPEAKING_NOTES.html", OUTPUT / "START_PRESENTATION_HERE.html")
    (OUTPUT / "PACKAGE_README.txt").write_text(
        "MSME CASH FLOW FINAL PRESENTATION PACKAGE\n\n"
        "Start with START_PRESENTATION_HERE.html.\n"
        "Run order: V1 visibility, V2 actions, V3 enterprise planning and governance.\n"
        "Ports: V1=8501, V2=8502, V3=8503. Close older app processes before presenting.\n"
        "Each version contains its executable, samples, edge cases, Excel logic workbook, HTML guide, architecture diagram and speaking notes.\n",
        encoding="utf-8",
    )
    print(OUTPUT)


if __name__ == "__main__":
    main()
