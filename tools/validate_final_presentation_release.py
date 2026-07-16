from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def formulas(path: Path) -> int:
    workbook = load_workbook(path, data_only=False, read_only=True)
    return sum(1 for sheet in workbook.worksheets for row in sheet.iter_rows() for cell in row if isinstance(cell.value, str) and cell.value.startswith("="))


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools\\validate_final_presentation_release.py <folder>")
    root = Path(sys.argv[1]).resolve()
    require((root / "START_PRESENTATION_HERE.html").exists(), "Missing presentation HTML")
    require((root / "PRESENTATION_SPEAKING_NOTES.md").exists(), "Missing detailed speaking notes")
    executables = {"V1": "MSMECashFlowProjectionApp.exe", "V2": "MSMECashFlowProjectionAppV2.exe", "V3": "MSMECashFlowProjectionAppV3.exe"}
    markers = {"V1": "See the cash position before it becomes a problem.", "V2": "Turn a projected cash gap into an owned action.", "V3": "Cash clarity for faster decisions."}
    for version, executable in executables.items():
        folder = root / version
        require((folder / executable).exists(), f"Missing {version} executable")
        require((folder / "START_HERE.txt").exists(), f"Missing {version} start guide")
        require((folder / "System_Architecture.svg").exists(), f"Missing {version} architecture")
        require((folder / "demo" / f"{version}_Features_and_Usage.html").exists(), f"Missing {version} HTML demo")
        workbook = folder / "demo" / f"Excel_Logic_Demonstration_{version}.xlsx"
        require(workbook.exists() and formulas(workbook) > 10, f"Invalid {version} Excel logic workbook")
        require(len(list((folder / "samples").glob("*/*.xlsx"))) == 6, f"Invalid {version} sample count")
        app_packages = [folder / "_internal" / "msme_cashflow_app"]
        if version in {"V2", "V3"}:
            app_packages.append(folder / "_internal" / "msme_cashflow_app_v2")
        if version == "V3":
            app_packages.append(folder / "_internal" / "msme_cashflow_app_v3")
        require(not any(list(package.rglob("__pycache__")) for package in app_packages), f"{version} contains stale application bytecode")
        require(not list((folder / "data").glob("*.db")), f"{version} contains runtime databases")
        marker_file = {
            "V1": folder / "_internal" / "msme_cashflow_app" / "ui" / "dashboard.py",
            "V2": folder / "_internal" / "msme_cashflow_app_v2" / "ui" / "dashboard.py",
            "V3": folder / "_internal" / "msme_cashflow_app_v3" / "ui" / "theme.py",
        }[version]
        source_text = marker_file.read_text(encoding="utf-8", errors="ignore")
        require(markers[version] in source_text, f"{version} modern UI marker missing")
        print(f"{version}_VALID=true")
    print(f"VALID_PRESENTATION_PACKAGE={root}")


if __name__ == "__main__":
    main()
