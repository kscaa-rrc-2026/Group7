from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _formula_count(path: Path) -> int:
    workbook = load_workbook(path, data_only=False)
    return sum(
        1
        for sheet in workbook.worksheets
        for row in sheet.iter_rows()
        for cell in row
        if isinstance(cell.value, str) and cell.value.startswith("=")
    )


def _data_rows(path: Path) -> int:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    return max(sheet.max_row - 1, 0)


def validate(root: Path) -> None:
    expected = {
        "V1": "MSMECashFlowProjectionApp.exe",
        "V2": "MSMECashFlowProjectionAppV2.exe",
        "V3": "MSMECashFlowProjectionAppV3.exe",
    }
    for version, exe_name in expected.items():
        folder = root / version
        _assert(folder.exists(), f"Missing {version} folder")
        _assert((folder / exe_name).exists(), f"Missing {version} executable")
        _assert((folder / "START_HERE.txt").exists(), f"Missing {version} START_HERE.txt")
        _assert((folder / "demo" / f"Excel_Logic_Demonstration_{version}.xlsx").exists(), f"Missing {version} Excel demo")
        _assert((folder / "demo" / f"{version}_Features_and_Usage.html").exists(), f"Missing {version} HTML guide")
        _assert((folder / "System_Architecture.svg").exists(), f"Missing {version} architecture diagram")

    v3 = root / "V3"
    sample_files = list((v3 / "samples").glob("*/*.xlsx"))
    _assert(len(sample_files) == 6, f"Expected 6 V3 sample files, found {len(sample_files)}")
    for sample in sample_files:
        rows = _data_rows(sample)
        _assert(rows >= 50, f"{sample.name} has only {rows} data rows")

    formula_count = _formula_count(v3 / "demo" / "Excel_Logic_Demonstration_V3.xlsx")
    _assert(formula_count > 20, f"V3 Excel demo has too few formulas: {formula_count}")

    docs = sorted((v3 / "docs").glob("V3_*.md"))
    _assert(len(docs) >= 5, f"Expected V3 docs, found {len(docs)}")
    screenshot_files = sorted((v3 / "demo" / "assets").glob("*.png"))
    _assert(len(screenshot_files) == 4, f"Expected 4 V3 demo screenshots, found {len(screenshot_files)}")
    html_text = (v3 / "demo" / "V3_Features_and_Usage.html").read_text(encoding="utf-8")
    for screenshot in screenshot_files:
        _assert(f"assets/{screenshot.name}" in html_text, f"HTML guide does not reference {screenshot.name}")
    bytecode_caches = list((v3 / "_internal").rglob("__pycache__"))
    _assert(not bytecode_caches, f"V3 bundle contains stale bytecode caches: {len(bytecode_caches)}")
    theme_text = (v3 / "_internal" / "msme_cashflow_app_v3" / "ui" / "theme.py").read_text(encoding="utf-8")
    _assert("Cash clarity for faster decisions." in theme_text, "V3 modern UI marker is missing")
    _assert(not list((v3 / "data").glob("*.db")), "V3 release should not contain verification databases")
    print(f"VALID_RELEASE={root}")
    print(f"V3_SAMPLE_FILES={len(sample_files)}")
    print(f"V3_EXCEL_FORMULAS={formula_count}")
    print(f"V3_DOCS={len(docs)}")
    print(f"V3_DEMO_SCREENSHOTS={len(screenshot_files)}")
    print("V3_STALE_BYTECODE=0")
    print("V3_MODERN_UI_MARKER=present")
    print("V3_RUNTIME_DATABASES=clean")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools\\validate_enterprise_release.py <release-folder>")
    validate(Path(sys.argv[1]).resolve())


if __name__ == "__main__":
    main()
