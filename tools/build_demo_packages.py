from __future__ import annotations

import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "sample_data_v2"
OUTPUT = ROOT / f"release_packages_{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def _style_workbook(workbook: Workbook) -> None:
    header_fill = PatternFill("solid", fgColor="17324D")
    header_font = Font(color="FFFFFF", bold=True)
    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2"
        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for column_cells in sheet.columns:
            width = min(max(max(len(str(cell.value or "")) for cell in column_cells) + 2, 12), 34)
            sheet.column_dimensions[column_cells[0].column_letter].width = width


def _add_instructions(sheet, version: str, features: list[str]) -> None:
    sheet.append([f"MSME Cash Flow Planning {version} - Excel Demonstration"])
    sheet.append(["Purpose", "Illustrates the core calculation logic used by the application. Blue cells are inputs; formula cells calculate outputs."])
    sheet.append(["How to use", "Change input cells in the input sheets, then open/recalculate the workbook in Excel."])
    sheet.append(["Important", "This workbook is a demonstration companion, not an accounting ledger or statutory financial model."])
    sheet.append([])
    sheet.append(["Included features"])
    for feature in features:
        sheet.append(["", feature])
    sheet.freeze_panes = "A1"
    sheet.column_dimensions["A"].width = 24
    sheet.column_dimensions["B"].width = 100
    sheet["A1"].font = Font(size=16, bold=True, color="17324D")


def _add_cashflow_sheet(workbook: Workbook, sheet_name: str, months: int = 12) -> None:
    sheet = workbook.create_sheet(sheet_name)
    sheet.append(["Month", "Opening Cash", "Receipts", "Other Inflows", "Payments", "Other Outflows", "Net Movement", "Closing Cash", "Logic"])
    start = date(2026, 7, 1)
    for index in range(months):
        row = index + 2
        month = (start.replace(day=1) + timedelta(days=32 * index)).replace(day=1)
        sheet.cell(row, 1, month)
        sheet.cell(row, 2, 250000 if index == 0 else f"=H{row - 1}")
        sheet.cell(row, 3, 180000 + index * 5000)
        sheet.cell(row, 4, 20000 if index % 3 == 0 else 0)
        sheet.cell(row, 5, 145000 + index * 3500)
        sheet.cell(row, 6, 35000 if index in {1, 5, 9} else 18000)
        sheet.cell(row, 7, f"=C{row}+D{row}-E{row}-F{row}")
        sheet.cell(row, 8, f"=B{row}+G{row}")
        sheet.cell(row, 9, "Opening + receipts + inflows - payments - outflows")
    for row in range(2, months + 2):
        sheet.cell(row, 1).number_format = "mmm-yy"
        for column in range(2, 9):
            sheet.cell(row, column).number_format = "#,##0.00"
    sheet.append([])
    sheet.append(["Minimum Cash", "=MIN(H2:H13)"])
    sheet.append(["Funding Need vs Buffer", "=MAX(0,250000-MIN(H2:H13))"])


def _add_version_sheet(workbook: Workbook) -> None:
    sheet = workbook.create_sheet("Plan_Versions")
    sheet.append(["Month", "Actual", "Approved Budget", "Latest Estimate", "Downside", "Latest vs Budget", "Actual vs Budget"])
    for index in range(12):
        row = index + 2
        sheet.cell(row, 1, f"=Cashflow_Logic!A{row}")
        sheet.cell(row, 2, 180000 + index * 3000)
        sheet.cell(row, 3, f"=Cashflow_Logic!H{row}")
        sheet.cell(row, 4, f"=C{row}-(10000*{index + 1})")
        sheet.cell(row, 5, f"=D{row}-(35000*{index + 1})")
        sheet.cell(row, 6, f"=D{row}-C{row}")
        sheet.cell(row, 7, f"=B{row}-C{row}")


def _add_v2_actions_sheet(workbook: Workbook) -> None:
    sheet = workbook.create_sheet("Actions")
    sheet.append(["Action", "Original Amount", "Revised Amount", "Cash Impact", "Approval Status", "Logic"])
    actions = [
        ("Delay vendor payment", 60000, 60000, "approved", "Timing action preserves amount and shifts date"),
        ("Part-pay vendor", 90000, 35000, "approved", "Immediate payment is revised amount; balance is deferred"),
        ("Add overdraft", 0, 200000, "pending", "Funding action adds revised amount to available liquidity"),
    ]
    for row, (action, original, revised, status, logic) in enumerate(actions, 2):
        sheet.cell(row, 1, action)
        sheet.cell(row, 2, original)
        sheet.cell(row, 3, revised)
        sheet.cell(row, 4, f"=C{row}-B{row}")
        sheet.cell(row, 5, status)
        sheet.cell(row, 6, logic)
        for column in range(2, 5):
            sheet.cell(row, column).number_format = "#,##0.00"


def _add_v3_manufacturing_sheets(workbook: Workbook) -> None:
    manufacturing = workbook.create_sheet("Manufacturing")
    manufacturing.append(["Month", "Demand Units", "Capacity Units", "Yield %", "Planned Production", "Good Output", "Scrap", "Utilization %", "Material Cost", "Conversion Cost", "Total Cost"])
    for index in range(12):
        row = index + 2
        manufacturing.cell(row, 1, f"=Cashflow_Logic!A{row}")
        manufacturing.cell(row, 2, 1600 + index * 40)
        manufacturing.cell(row, 3, 1800)
        manufacturing.cell(row, 4, 96)
        manufacturing.cell(row, 5, f"=MIN(B{row}/(D{row}/100),C{row})")
        manufacturing.cell(row, 6, f"=E{row}*D{row}/100")
        manufacturing.cell(row, 7, f"=E{row}-F{row}")
        manufacturing.cell(row, 8, f"=E{row}/C{row}*100")
        manufacturing.cell(row, 9, f"=E{row}*42")
        manufacturing.cell(row, 10, f"=F{row}*(18+12)")
        manufacturing.cell(row, 11, f"=I{row}+J{row}")

    wc = workbook.create_sheet("Working_Capital")
    wc.append(["Month", "Revenue", "COGS", "DSO Days", "DIO Days", "DPO Days", "AR", "Inventory", "AP", "CCC Days", "Cash Release"])
    for index in range(12):
        row = index + 2
        wc.cell(row, 1, f"=Cashflow_Logic!A{row}")
        wc.cell(row, 2, f"=Cashflow_Logic!C{row}")
        wc.cell(row, 3, f"=Cashflow_Logic!E{row}")
        wc.cell(row, 4, 45)
        wc.cell(row, 5, 30)
        wc.cell(row, 6, 35)
        wc.cell(row, 7, f"=B{row}*D{row}/30")
        wc.cell(row, 8, f"=C{row}*E{row}/30")
        wc.cell(row, 9, f"=C{row}*F{row}/30")
        wc.cell(row, 10, f"=D{row}+E{row}-F{row}")
        wc.cell(row, 11, f"=-(G{row}+H{row}-I{row})" if row == 2 else f"=-(G{row}+H{row}-I{row})+(G{row-1}+H{row-1}-I{row-1})")

    treasury = workbook.create_sheet("Treasury")
    treasury.append(["Metric", "Value", "Logic"])
    treasury.append(["Minimum Cash Buffer", 250000, "Policy input"])
    treasury.append(["Committed Facility", 500000, "Approved liquidity source"])
    treasury.append(["Debt Opening Principal", 750000, "Opening debt balance"])
    treasury.append(["Annual Interest Rate", 12, "Interest rate input"])
    treasury.append(["Monthly Interest", "=B4*B5/100/12", "Opening principal x annual rate / 12"])
    treasury.append(["Funding Need", "=MAX(0,B2-MIN(Cashflow_Logic!H2:H13))", "Minimum buffer less minimum cash"])
    treasury.append(["Overdraft Draw", "=MIN(B3,B7)", "Draw is limited by facility and need"])

    controls = workbook.create_sheet("Controls")
    controls.append(["Control", "Formula / Test", "Expected Result"])
    controls.append(["Cash roll-forward", "Opening + receipts + inflows - payments - outflows = closing", "PASS"])
    controls.append(["Budget version", "Approved Budget remains separate from Latest Estimate", "PASS"])
    controls.append(["Capacity", "Planned production does not exceed capacity", "Review shortfall"])
    controls.append(["Liquidity", "Closing cash remains above buffer or has funded facility", "Review breaches"])


def build_logic_workbook(version: str, destination: Path) -> None:
    workbook = Workbook()
    instructions = workbook.active
    instructions.title = "Instructions"
    features = {
        "V1": ["Validated sales, purchase, and bank inputs", "Daily deterministic cash projection", "Basic cash-gap and forecast view"],
        "V2": ["Approved cash-gap actions", "Action-adjusted forecast comparison", "Extended sales, purchase, fixed-cost, and seasonal statistics"],
        "V3": ["12-month plan versions and variance analysis", "13-week liquidity and funding waterfall", "Manufacturing capacity, yield, inventory, working capital, debt, covenants, and governance controls"],
    }[version]
    _add_instructions(instructions, version, features)
    _add_cashflow_sheet(workbook, "Cashflow_Logic")
    if version in {"V2", "V3"}:
        _add_version_sheet(workbook)
    if version == "V2":
        _add_v2_actions_sheet(workbook)
    if version == "V3":
        _add_v3_manufacturing_sheets(workbook)
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    _style_workbook(workbook)
    workbook.save(destination)


def build_html(version: str, destination: Path) -> None:
    features = {
        "V1": ["Validated sales, purchase, and bank inputs", "Daily deterministic cash projection", "Basic cash-gap and forecast view"],
        "V2": ["Approved cash-gap actions", "Action-adjusted forecast comparison", "Extended statistical forecasting"],
        "V3": ["12-month plan versions and variance analysis", "13-week liquidity and funding waterfall", "Manufacturing, working capital, treasury, and governance controls"],
    }[version]
    content = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MSME Cash Flow {version} Demo Guide</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;background:#f4f7f9;color:#17202a;margin:0}}header{{background:#17324d;color:#fff;padding:38px 8vw}}main{{max-width:1100px;margin:28px auto;padding:0 24px}}section{{background:#fff;border-radius:10px;padding:22px 26px;margin:18px 0;box-shadow:0 2px 12px #17324d18}}h1,h2{{margin-top:0}}.tag{{display:inline-block;background:#d9eef2;color:#135a66;border-radius:16px;padding:5px 12px;margin:3px;font-size:13px}}code{{background:#eef1f3;padding:2px 5px;border-radius:4px}}li{{margin:9px 0}}.note{{border-left:4px solid #f08a24;padding-left:14px}}</style></head>
<body><header><h1>MSME Cash Flow Planning {version}</h1><p>Offline demo guide for the packaged CFO planning application.</p></header><main>
<section><h2>Start the application</h2><ol><li>Open the executable in this folder: <code>MSMECashFlowProjectionApp{version.replace('V1','').replace('V2','V2').replace('V3','V3')}.exe</code>.</li><li>The app opens in your browser on its dedicated localhost port.</li><li>Use the bundled validated sample set first, then test uploads from <code>samples/regular</code> and <code>samples/edge_cases</code>.</li></ol></section>
<section><h2>Demo sequence</h2><ol><li>Run the app with the validated sample set.</li><li>Review the opening cash, lowest projected cash, and funding requirement.</li><li>Open the Excel logic workbook and change blue input cells to demonstrate the calculation mechanics.</li><li>Upload the edge-case files and review validation, confidence, and exception behavior.</li><li>Save or export the plan outputs where the version supports persistence.</li></ol></section>
<section><h2>Key features</h2><p>{''.join(f'<span class="tag">{feature}</span>' for feature in features)}</p>
<ul>{''.join(f'<li>{feature}</li>' for feature in features)}</ul></section>
<section><h2>Demo files</h2><ul><li><code>samples/regular</code>: standard 60-row sales, purchase, and bank data.</li><li><code>samples/edge_cases</code>: zero, full, partial, decimal, year-boundary, long-text, high-value, and small-movement cases.</li><li><code>demo/Excel_Logic_Demonstration_{version}.xlsx</code>: formula-based companion model.</li></ul></section>
<section class="note"><h2>Interpretation</h2><p>This package is intended for demonstration and planning workflow review. Confirm ERP/GL mappings, tax rules, inventory valuation, debt terms, approvals, and statutory reporting policies before production use.</p></section>
</main></body></html>"""
    destination.write_text(content, encoding="utf-8")


def _copy_samples(destination: Path) -> None:
    regular = destination / "samples" / "regular"
    edge = destination / "samples" / "edge_cases"
    regular.mkdir(parents=True, exist_ok=True)
    edge.mkdir(parents=True, exist_ok=True)
    for source in SAMPLES.glob("*_Sample_60.xlsx"):
        shutil.copy2(source, regular / source.name)
    for source in SAMPLES.glob("*_Edge_Cases_60.xlsx"):
        shutil.copy2(source, edge / source.name)


def _write_start_here(destination: Path, version: str, executable: str) -> None:
    text = f"""MSME CASH FLOW {version} DEMO PACKAGE

1. Double-click {executable}.
2. Use the browser page that opens automatically.
3. Start with the validated sample set.
4. Use samples\\regular and samples\\edge_cases for upload testing.
5. Open demo\\Excel_Logic_Demonstration_{version}.xlsx for the formula demonstration.
6. Open demo\\{version}_Features_and_Usage.html for the offline demo guide.

The executable folder contents are self-contained. Keep the executable beside its _internal and data folders.
"""
    (destination / "START_HERE.txt").write_text(text, encoding="utf-8")


def build_package(version: str, source_bundle: Path, executable: str) -> None:
    destination = OUTPUT / version
    destination.mkdir(parents=True, exist_ok=True)
    for item in source_bundle.iterdir():
        target = destination / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)
    _copy_samples(destination)
    demo = destination / "demo"
    demo.mkdir(parents=True, exist_ok=True)
    build_logic_workbook(version, demo / f"Excel_Logic_Demonstration_{version}.xlsx")
    build_html(version, demo / f"{version}_Features_and_Usage.html")
    _write_start_here(destination, version, executable)


def main() -> None:
    bundles = {
        "V1": (ROOT / "dist_build" / "MSMECashFlowProjectionApp", "MSMECashFlowProjectionApp.exe"),
        "V2": (ROOT / "dist_build_v2_20260711_001953" / "MSMECashFlowProjectionAppV2", "MSMECashFlowProjectionAppV2.exe"),
        "V3": (ROOT / "dist_build_v3_20260711_010109" / "MSMECashFlowProjectionAppV3", "MSMECashFlowProjectionAppV3.exe"),
    }
    OUTPUT.mkdir(parents=True, exist_ok=False)
    for version, (bundle, executable) in bundles.items():
        if not bundle.exists():
            raise FileNotFoundError(bundle)
        build_package(version, bundle, executable)
        print(f"{version}: {OUTPUT / version}")


if __name__ == "__main__":
    main()
