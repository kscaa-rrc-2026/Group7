from __future__ import annotations

import argparse
import base64
import subprocess
import tempfile
import time
from pathlib import Path

from capture_v3_screenshots import ChromeWebSocket, _wait_for_debugger, _wait_for_text


def capture(edge: Path, url: str, expected_text: str, destination: Path, debug_port: int) -> None:
    profile = Path(tempfile.gettempdir()) / f"msme-demo-edge-{debug_port}"
    process = subprocess.Popen(
        [
            str(edge), "--headless", "--disable-gpu", "--hide-scrollbars",
            "--window-size=1600,1000", "--force-device-scale-factor=1",
            f"--remote-debugging-port={debug_port}", "--remote-allow-origins=*",
            f"--user-data-dir={profile}", "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    client = None
    try:
        page = _wait_for_debugger(debug_port)
        client = ChromeWebSocket(page["webSocketDebuggerUrl"])
        client.command("Page.enable")
        client.command("Runtime.enable")
        client.command("Page.navigate", {"url": url})
        _wait_for_text(client, expected_text)
        time.sleep(3)
        client.command("Runtime.evaluate", {"expression": "window.scrollTo(0, 0)"})
        result = client.command("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(base64.b64decode(result["data"]))
        print(destination.resolve())
    finally:
        if client is not None:
            client.close()
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edge", type=Path, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--debug-port", type=int, required=True)
    args = parser.parse_args()
    capture(args.edge, args.url, args.expected, args.destination, args.debug_port)


if __name__ == "__main__":
    main()
