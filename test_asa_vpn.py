"""Unit tests for asa_vpn.py using a local loopback HTTP server."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading

PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPT_PATH = PROJECT_ROOT / "asa_vpn.py"


class _PortalHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = b"SSL VPN Portal OK"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _parse_json_stdout(proc: subprocess.CompletedProcess[str]) -> dict[str, object]:
    raw = (proc.stdout or "").strip()
    assert raw, f"Expected JSON on stdout, got empty output. stderr={proc.stderr!r}"
    return json.loads(raw)


def test_monitor_tracks_http_status_and_latency() -> None:
    """Verify asa_vpn.py reports HTTP 200, availability, and latency metrics."""
    assert SCRIPT_PATH.is_file(), f"Missing target script: {SCRIPT_PATH}"

    server = ThreadingHTTPServer(("127.0.0.1", 0), _PortalHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        url = f"http://127.0.0.1:{port}/+CSCOE+/logon.html"
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--url",
                url,
                "--iterations",
                "3",
                "--latency-threshold-ms",
                "5000",
            ],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    payload = _parse_json_stdout(proc)
    assert payload["status"] == "healthy"
    assert float(payload["availability_pct"]) == 100.0

    samples = payload["samples"]
    assert isinstance(samples, list)
    assert len(samples) == 3
    assert samples[0]["http_status"] == 200
    assert isinstance(payload["avg_latency_ms"], (int, float))


def test_monitor_rejects_invalid_scheme() -> None:
    """Verify unsupported URL schemes return exit code 1 and JSON error."""
    assert SCRIPT_PATH.is_file(), f"Missing target script: {SCRIPT_PATH}"

    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--url", "ftp://127.0.0.1/file"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 1, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    data = _parse_json_stdout(proc)
    assert data["status"] == "error"