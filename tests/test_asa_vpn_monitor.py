"""Unit tests for scripts/asa_vpn_monitor.py using a local loopback HTTP server."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = PROJECT_ROOT / "asa_vpn.py"


class _PortalHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"SSL VPN Portal OK")

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def test_monitor_tracks_http_status_and_latency() -> None:
    """Verify asa_vpn_monitor.py reports HTTP 200, availability, and latency metrics."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _PortalHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        url = f"http://127.0.0.1:{port}/+CSCOE+/logon.html"
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--url", url, "--iterations", "3"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    finally:
        server.shutdown()
        server.server_close()

    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["status"] == "healthy"
    assert payload["availability_pct"] == 100.0
    assert len(payload["samples"]) == 3
    assert payload["samples"][0]["http_status"] == 200
    assert isinstance(payload["avg_latency_ms"], float)


def test_monitor_rejects_invalid_scheme() -> None:
    """Verify unsupported URL schemes return exit code 1 and JSON error."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--url", "ftp://127.0.0.1/file"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["status"] == "error"
