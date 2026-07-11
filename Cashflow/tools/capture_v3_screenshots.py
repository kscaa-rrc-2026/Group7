from __future__ import annotations

import argparse
import base64
import json
import os
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


class ChromeWebSocket:
    def __init__(self, url: str) -> None:
        parsed = urlparse(url)
        self.socket = socket.create_connection((parsed.hostname, parsed.port), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {parsed.path} HTTP/1.1\r\n"
            f"Host: {parsed.hostname}:{parsed.port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.socket.sendall(request.encode("ascii"))
        response = self._read_headers()
        if " 101 " not in response:
            raise RuntimeError(f"WebSocket upgrade failed: {response.splitlines()[0]}")
        self.command_id = 0

    def _read_headers(self) -> str:
        data = b""
        while b"\r\n\r\n" not in data:
            data += self.socket.recv(4096)
        return data.decode("latin-1")

    def _read_exact(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                raise ConnectionError("Chrome closed the DevTools socket.")
            data += chunk
        return data

    def _send_frame(self, payload: bytes, opcode: int = 1) -> None:
        length = len(payload)
        header = bytearray([0x80 | opcode])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.extend([0x80 | 126])
            header.extend(struct.pack("!H", length))
        else:
            header.extend([0x80 | 127])
            header.extend(struct.pack("!Q", length))
        mask = os.urandom(4)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.socket.sendall(bytes(header) + mask + masked)

    def _receive_message(self) -> str:
        payloads: list[bytes] = []
        while True:
            first, second = self._read_exact(2)
            finished = bool(first & 0x80)
            opcode = first & 0x0F
            length = second & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            masked = bool(second & 0x80)
            mask = self._read_exact(4) if masked else b""
            payload = self._read_exact(length)
            if masked:
                payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
            if opcode == 8:
                raise ConnectionError("Chrome closed the DevTools socket.")
            if opcode == 9:
                self._send_frame(payload, opcode=10)
                continue
            payloads.append(payload)
            if finished:
                return b"".join(payloads).decode("utf-8")

    def command(self, method: str, params: dict | None = None) -> dict:
        self.command_id += 1
        command_id = self.command_id
        message = json.dumps({"id": command_id, "method": method, "params": params or {}})
        self._send_frame(message.encode("utf-8"))
        while True:
            response = json.loads(self._receive_message())
            if response.get("id") == command_id:
                if "error" in response:
                    raise RuntimeError(response["error"])
                return response.get("result", {})

    def close(self) -> None:
        self.socket.close()


def _json_url(url: str):
    with urllib.request.urlopen(url, timeout=2) as response:
        return json.loads(response.read().decode("utf-8"))


def _wait_for_debugger(port: int) -> dict:
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            pages = _json_url(f"http://127.0.0.1:{port}/json/list")
            page = next((item for item in pages if item.get("type") == "page" and not str(item.get("url", "")).startswith("chrome-extension://")), None)
            if page:
                return page
        except OSError:
            time.sleep(0.25)
    raise TimeoutError("Microsoft Edge DevTools did not become ready.")


def _wait_for_text(client: ChromeWebSocket, text: str, timeout: int = 90) -> None:
    expression = f"document.body && document.body.innerText.includes({json.dumps(text)})"
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = client.command("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        if result.get("result", {}).get("value") is True:
            time.sleep(2)
            return
        time.sleep(0.5)
    diagnostic = client.command(
        "Runtime.evaluate",
        {"expression": "JSON.stringify({url: location.href, text: document.body ? document.body.innerText.slice(0, 1200) : ''})", "returnByValue": True},
    )
    raise TimeoutError(f"Page did not render expected text: {text}. State: {diagnostic.get('result', {}).get('value')}")


def capture(edge: Path, app_port: int, output: Path, debug_port: int = 9223, only: str | None = None) -> None:
    profile = Path(tempfile.gettempdir()) / f"msme-v3-edge-{os.getpid()}"
    process = subprocess.Popen(
        [
            str(edge),
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            "--window-size=1600,1000",
            "--force-device-scale-factor=1",
            f"--remote-debugging-port={debug_port}",
            "--remote-allow-origins=*",
            f"--user-data-dir={profile}",
            "about:blank",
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
        views = [
            ("01-cfo-cockpit.png", "CFO%20cockpit", "What needs attention now"),
            ("02-treasury.png", "Treasury", "Treasury and funding"),
            ("03-operations.png", "Operations", "Operations and working capital"),
            ("04-governance.png", "Governance", "Controls, versions and approvals"),
        ]
        if only:
            views = [view for view in views if view[0] == only]
            if not views:
                raise ValueError(f"Unknown screenshot filename: {only}")
        output.mkdir(parents=True, exist_ok=True)
        for filename, view, expected_text in views:
            client.command("Page.navigate", {"url": f"http://127.0.0.1:{app_port}/?view={view}"})
            _wait_for_text(client, expected_text)
            client.command("Runtime.evaluate", {"expression": "window.scrollTo(0, 0)"})
            result = client.command("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            destination = output / filename
            destination.write_bytes(base64.b64decode(result["data"]))
            print(destination)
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
    parser.add_argument("--app-port", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--edge", type=Path, required=True)
    parser.add_argument("--only", help="Capture only one configured screenshot filename.")
    args = parser.parse_args()
    capture(args.edge, args.app_port, args.output.resolve(), only=args.only)


if __name__ == "__main__":
    main()
