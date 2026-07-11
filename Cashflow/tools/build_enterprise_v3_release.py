from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.add_architecture_diagrams import _svg
from tools.build_demo_packages import build_html, build_logic_workbook


PREVIOUS_RELEASE = ROOT / "release_packages_20260711_011229"
FRESH_V3_BUNDLE = max(ROOT.glob("dist_build_v3_*"), key=lambda path: path.stat().st_mtime) / "MSMECashFlowProjectionAppV3"
SAMPLES = ROOT / "sample_data_v2"
DOCS = ROOT / "docs"
SCREENSHOTS = DOCS / "v3_demo_screenshots"
OUTPUT = ROOT / f"release_packages_MODERN_UI_{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def _copy_tree(source: Path, destination: Path) -> None:
    if not source.exists():
        raise FileNotFoundError(source)
    shutil.copytree(source, destination)


def _copy_samples(destination: Path) -> None:
    regular = destination / "samples" / "regular"
    edge = destination / "samples" / "edge_cases"
    regular.mkdir(parents=True, exist_ok=True)
    edge.mkdir(parents=True, exist_ok=True)
    for source in SAMPLES.glob("*_Sample_60.xlsx"):
        shutil.copy2(source, regular / source.name)
    for source in SAMPLES.glob("*_Edge_Cases_60.xlsx"):
        shutil.copy2(source, edge / source.name)


def _write_start_here(destination: Path) -> None:
    text = """MSME CASH FLOW V3 ENTERPRISE DEMO PACKAGE

BUILD: V3 MODERN UI
EXPECTED HOME-PAGE HEADER: Cash clarity for faster decisions.

1. Double-click MSMECashFlowProjectionAppV3.exe.
2. The browser should open automatically at http://127.0.0.1:8503.
3. Start with samples\\regular, then test the validation path with samples\\edge_cases.
4. Open demo\\Excel_Logic_Demonstration_V3.xlsx for the formula companion model.
5. Open demo\\V3_Features_and_Usage.html for the offline demo guide.
6. Open System_Architecture.svg for the technology stack and module flow.
7. Read docs\\V3_OPERATOR_GUIDE.md before using the package for a management demo.

The executable folder contents are self-contained. Keep the executable beside its _internal and data folders.
If the expected header is not visible, close any earlier V3 window and use this folder's executable.
"""
    (destination / "START_HERE.txt").write_text(text, encoding="utf-8")


def _write_architecture(destination: Path) -> None:
    modules = [
        "C-suite cockpit and progressive disclosure",
        "12-month plan versions, variance, and integrated statements",
        "13-week liquidity, funding waterfall, debt, and covenants",
        "Cash-gap action workflow with approval and audit",
        "Manufacturing capacity, yield, inventory, and working capital",
        "AR/AP aging, concentration, sensitivity, and reverse stress",
        "Statistical forecast confidence and data quality controls",
    ]
    persistence = "SQLAlchemy runtime DB plus V3 governance SQLite"
    svg = _svg("V3", "MSMECashFlowProjectionAppV3.exe", modules, persistence)
    (destination / "System_Architecture.svg").write_text(svg, encoding="utf-8")


def _write_demo(destination: Path) -> None:
    demo = destination / "demo"
    demo.mkdir(parents=True, exist_ok=True)
    build_logic_workbook("V3", demo / "Excel_Logic_Demonstration_V3.xlsx")
    assets = demo / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for screenshot in sorted(SCREENSHOTS.glob("*.png")):
        shutil.copy2(screenshot, assets / screenshot.name)
    html = demo / "V3_Features_and_Usage.html"
    html.write_text(_v3_demo_html(), encoding="utf-8")


def _v3_demo_html() -> str:
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MSME CFO Planning V3 | Interactive Demo Guide</title>
<style>
:root{--ink:#102a2d;--muted:#617276;--paper:#f3f7f4;--brand:#0b6b61;--deep:#06483f;--accent:#e89b2c;--line:#dce6e1}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:Aptos,"Trebuchet MS",sans-serif;line-height:1.55}
header{padding:72px 7vw 60px;color:#fff;background:radial-gradient(circle at 85% 5%,#2f8c7c 0,transparent 26rem),linear-gradient(125deg,var(--deep),var(--brand))}
header h1{font:700 clamp(2.2rem,5vw,4.6rem)/1.02 Bahnschrift,Aptos,sans-serif;max-width:900px;margin:.5rem 0 1rem;letter-spacing:-.04em}header p{max-width:760px;color:#d8eeea;font-size:1.12rem}
.eyebrow{font-weight:800;letter-spacing:.15em;text-transform:uppercase;font-size:.75rem;color:#b8ddd5}.pill{display:inline-block;border:1px solid #ffffff42;border-radius:999px;padding:.35rem .7rem;margin:.3rem .25rem 0 0;background:#ffffff12;font-size:.82rem}
main{max-width:1280px;margin:0 auto;padding:34px 24px 80px}.nav{display:flex;gap:.55rem;flex-wrap:wrap;margin-bottom:28px}.nav a{color:var(--deep);text-decoration:none;background:#fff;border:1px solid var(--line);padding:.55rem .8rem;border-radius:999px;font-weight:700}
section{background:#fff;border:1px solid var(--line);border-radius:20px;padding:clamp(22px,4vw,42px);margin:22px 0;box-shadow:0 12px 38px #15483f0c}h2{font:700 clamp(1.5rem,3vw,2.35rem)/1.15 Bahnschrift,Aptos,sans-serif;margin:0 0 .65rem;letter-spacing:-.025em}h3{margin:.25rem 0}.lede{color:var(--muted);max-width:800px;margin-top:0}.shot{width:100%;border:1px solid var(--line);border-radius:14px;box-shadow:0 16px 36px #102a2d1a;margin:18px 0 6px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}.card{border:1px solid var(--line);border-radius:14px;padding:18px;background:#fbfdfb}.card strong{display:block;color:var(--brand);margin-bottom:5px}.action{border-left:5px solid var(--accent);background:#fff5e3;padding:16px 18px;border-radius:12px;margin:16px 0}.steps{counter-reset:step;display:grid;gap:12px}.step{display:grid;grid-template-columns:38px 1fr;gap:12px;align-items:start}.step:before{counter-increment:step;content:counter(step);display:grid;place-items:center;width:32px;height:32px;border-radius:50%;background:var(--brand);color:#fff;font-weight:800}
table{width:100%;border-collapse:collapse;margin-top:16px}th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--line);padding:13px 10px}th{font-size:.75rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}.term{border-bottom:1px dotted var(--brand);cursor:help}.note{color:var(--muted);font-size:.9rem}code{background:#edf3ef;border-radius:5px;padding:2px 6px}@media(max-width:700px){header{padding:48px 24px}main{padding:24px 14px}section{border-radius:14px;padding:20px}table{display:block;overflow-x:auto}}
</style></head><body>
<header><div class="eyebrow">Offline executive product tour</div><h1>From cash data to a governed management decision.</h1><p>This guide shows the redesigned V3 experience, the purpose of each key workspace and exactly what changes when management adjusts an input or completes an action.</p><span class="pill">12-month cash plan</span><span class="pill">13-week liquidity</span><span class="pill">Manufacturing</span><span class="pill">Approval trail</span></header>
<main><nav class="nav"><a href="#start">Demo flow</a><a href="#cockpit">CFO cockpit</a><a href="#treasury">Treasury</a><a href="#operations">Operations</a><a href="#governance">Governance</a><a href="#effects">Input effects</a></nav>
<section id="start"><div class="eyebrow" style="color:var(--brand)">Five-minute walkthrough</div><h2>Start once, then move by decision.</h2><p class="lede">Double-click <code>MSMECashFlowProjectionAppV3.exe</code>. Use the bundled sample data first. The left control rail is the only place for source, plan identity, liquidity assumptions and manufacturing drivers; all workspaces reuse those values.</p><div class="steps"><div class="step"><div><strong>Set the planning cut-off.</strong><br>Confirm the as-of date and data source.</div></div><div class="step"><div><strong>Review the CFO cockpit.</strong><br>Start with funding gap, runway, risks and recommended responses.</div></div><div class="step"><div><strong>Test management choices.</strong><br>Adjust collection, payment, cash-buffer or facility assumptions once in the control rail.</div></div><div class="step"><div><strong>Assign the response.</strong><br>Stage collection, payment or funding actions with owner and decision due date.</div></div><div class="step"><div><strong>Govern the baseline.</strong><br>Save, review controls, approve, then freeze the formal plan version.</div></div></div></section>
<section id="cockpit"><h2>CFO cockpit: attention before detail</h2><p class="lede">The first view surfaces cash sufficiency, funding need, runway, covenant buffer and model confidence. Amber panels indicate an input or decision that needs management action.</p><img class="shot" src="assets/01-cfo-cockpit.png" alt="V3 CFO cockpit screenshot"><div class="grid"><div class="card"><strong>Lowest forecast cash</strong>Identifies the tightest point in the latest estimate, not merely the year-end balance.</div><div class="card"><strong>Funding gap</strong>Shows the maximum shortfall after the minimum-cash policy and committed facility.</div><div class="card"><strong>Forecast confidence</strong>Uses the weakest selected model rating so uncertainty is not hidden by aggregation.</div></div></section>
<section id="treasury"><h2>Treasury: resilience and funding sequence</h2><p class="lede">The treasury workspace combines the 13-week forecast, funding waterfall, debt and covenant tests, working-capital bridge, sensitivity and reverse stress.</p><img class="shot" src="assets/02-treasury.png" alt="V3 treasury screenshot"><div class="action"><strong>What a funding action changes:</strong> increasing the committed facility reduces the unfunded gap and changes the funding waterfall. It does not improve underlying operating cash generation.</div></section>
<section id="operations"><h2>Operations: one driver, multiple consequences</h2><p class="lede">Operating assumptions and manufacturing drivers are entered once. Their effects flow into production, capacity shortfall, inventory, supplier cash outflow and working capital.</p><img class="shot" src="assets/03-operations.png" alt="V3 operations screenshot"><div class="grid"><div class="card"><strong>Yield</strong>Lower yield increases gross production required for the same good output, raising material usage and cash cost.</div><div class="card"><strong>Safety stock</strong>Higher safety stock protects service continuity but ties up more cash in inventory.</div><div class="card"><strong>Capacity</strong>Higher capacity reduces modeled shortfall; it does not automatically add capex or labor unless entered as assumptions.</div></div></section>
<section id="governance"><h2>Governance: draft, approve, freeze</h2><p class="lede">Controls and source lineage are saved with each plan. Approval records management acceptance; freeze locks the version as a formal baseline.</p><img class="shot" src="assets/04-governance.png" alt="V3 governance screenshot"><div class="action"><strong>Sequence matters:</strong> remediate failed controls, save the draft, approve after review, and freeze only when the plan becomes the comparison baseline.</div></section>
<section id="effects"><h2>What changes when an input changes?</h2><table><thead><tr><th>Input or action</th><th>Direct model effect</th><th>Management interpretation</th></tr></thead><tbody>
<tr><td>Collection realization</td><td>Scales forecast customer receipts.</td><td>Lower values reduce closing cash and may create an earlier funding requirement.</td></tr>
<tr><td>Collection delay</td><td>Moves receipts later without changing their nominal value.</td><td>Tests timing risk and short-term liquidity even when annual sales remain unchanged.</td></tr>
<tr><td>Supplier cost factor</td><td>Scales forecast supplier payments.</td><td>Models inflation, purchase-volume pressure or adverse payment outcomes.</td></tr>
<tr><td>Minimum cash buffer</td><td>Changes the policy breach threshold.</td><td>A higher buffer shortens <span class="term" title="Days before forecast cash falls below management's minimum cash policy.">cash runway</span> and can increase modeled funding need.</td></tr>
<tr><td>Committed facility</td><td>Increases immediately available funding capacity.</td><td>Reduces the unfunded gap but may add financing cost outside this input.</td></tr>
<tr><td>Manufacturing yield</td><td>Changes good output produced from gross units.</td><td>Lower yield raises production requirement, unit cash cost and capacity pressure.</td></tr>
<tr><td>Stage cash action</td><td>Adds a pending decision record only.</td><td>No governed cash benefit is recognized until the action is approved and persisted.</td></tr>
<tr><td>Freeze plan</td><td>Locks the saved version.</td><td>Creates an immutable baseline for future actual-versus-plan variance.</td></tr>
</tbody></table><p class="note">Hover over dotted finance terms for a brief contextual explanation. In the application, the same explanations appear from the help icon beside labeled inputs and metrics.</p></section>
<section><h2>Files included</h2><p><code>samples/regular</code> contains standard 60-row source files. <code>samples/edge_cases</code> contains deliberate boundary conditions. <code>Excel_Logic_Demonstration_V3.xlsx</code> demonstrates the main calculation flow. <a href="../System_Architecture.svg">System_Architecture.svg</a> shows the technology stack and module flow.</p><p class="note">The package is a planning and workflow demonstration. Confirm ERP/GL mappings, tax rules, inventory valuation, debt terms, permissions and statutory reporting policies before production deployment.</p></section>
</main></body></html>"""


def _copy_docs(destination: Path) -> None:
    docs_destination = destination / "docs"
    docs_destination.mkdir(parents=True, exist_ok=True)
    for source in sorted(DOCS.glob("V3_*.md")):
        shutil.copy2(source, docs_destination / source.name)


def _build_v3(destination: Path) -> None:
    _copy_tree(FRESH_V3_BUNDLE, destination)
    data_directory = destination / "data"
    data_directory.mkdir(parents=True, exist_ok=True)
    for database_file in data_directory.glob("*.db"):
        database_file.unlink()
    _copy_samples(destination)
    _write_demo(destination)
    _write_architecture(destination)
    _copy_docs(destination)
    _write_start_here(destination)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=False)
    _copy_tree(PREVIOUS_RELEASE / "V1", OUTPUT / "V1")
    _copy_tree(PREVIOUS_RELEASE / "V2", OUTPUT / "V2")
    _build_v3(OUTPUT / "V3")
    print(OUTPUT)
    print(OUTPUT / "V3" / "MSMECashFlowProjectionAppV3.exe")


if __name__ == "__main__":
    main()
