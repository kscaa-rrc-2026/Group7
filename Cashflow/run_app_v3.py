from __future__ import annotations

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

from streamlit.web.cli import main as streamlit_main


def _runtime_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _configure_environment() -> tuple[Path, Path]:
    runtime_root = _runtime_root()
    bundle_root = _bundle_root()
    data_dir = runtime_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MSME_CASHFLOW_DATABASE_URL", f"sqlite:///{data_dir / 'msme_cashflow_v3.db'}")
    os.environ.setdefault("MSME_CASHFLOW_V3_STORE", str(data_dir / "msme_cashflow_v3_governance.db"))
    return runtime_root, bundle_root


def _wait_and_open_browser(host: str, port: int, timeout_seconds: int = 45) -> None:
    deadline = time.time() + timeout_seconds
    url = f"http://{host}:{port}"
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.5)


def main() -> None:
    runtime_root, bundle_root = _configure_environment()
    app_path = bundle_root / "app_v3.py"
    host = "127.0.0.1"
    port = 8503
    os.chdir(runtime_root)
    threading.Thread(target=_wait_and_open_browser, args=(host, port), daemon=True).start()
    sys.argv = [
        "streamlit",
        "run",
        str(app_path),
        "--global.developmentMode",
        "false",
        "--server.headless",
        "true",
        "--server.port",
        str(port),
        "--server.address",
        host,
        "--browser.serverPort",
        str(port),
        "--browser.serverAddress",
        host,
        "--browser.gatherUsageStats",
        "false",
        "--theme.base",
        "light",
        "--theme.primaryColor",
        "#0B6B61",
        "--theme.backgroundColor",
        "#F4F7F4",
        "--theme.secondaryBackgroundColor",
        "#E7EFEB",
        "--theme.textColor",
        "#102A2D",
    ]
    raise SystemExit(streamlit_main())


if __name__ == "__main__":
    main()
