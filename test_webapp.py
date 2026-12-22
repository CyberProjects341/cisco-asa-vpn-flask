"""Tests for the Flask full-stack routes and JSON API endpoints."""

from __future__ import annotations

import importlib.util
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def _load_flask_app():
    here = Path(__file__).resolve().parent
    candidates = (
        here / "app.py",
        here.parent / "app.py",
    )
    for app_path in candidates:
        if app_path.is_file():
            project_root = app_path.parent
            root_str = str(project_root)
            if root_str not in sys.path:
                sys.path.insert(0, root_str)

            spec = importlib.util.spec_from_file_location("cisco_asa_webapp", app_path)
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            sys.modules["app"] = module
            spec.loader.exec_module(module)
            return module.app

    raise FileNotFoundError(f"Could not find app.py in: {candidates}")


app = _load_flask_app()


class _TestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = b"OK"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def test_index_page_renders() -> None:
    """Verify the main HTML dashboard loads cleanly."""
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"<html" in resp.data.lower() or b"<!doctype html" in resp.data.lower()


def test_api_health() -> None:
    """Verify the health endpoint responds if present."""
    client = app.test_client()
    resp = client.get("/api/health")
    if resp.status_code == 404:
        return
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"


def test_api_harden_dry_run() -> None:
    """Verify /api/harden/dry-run returns hardening commands and NVRAM commit."""
    client = app.test_client()
    resp = client.post(
        "/api/harden/dry-run",
        json={"host": "127.0.0.1", "tls_version": "tlsv1.2", "commit_memory": True},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "dry_run_ready"
    assert "write memory" in data["commands"]


def test_api_monitor_with_local_server() -> None:
    """Verify /api/monitor probes a local HTTP endpoint and returns telemetry JSON."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _TestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        client = app.test_client()
        resp = client.post(
            "/api/monitor",
            json={
                "url": f"http://127.0.0.1:{port}/",
                "iterations": 2,
                "latency_threshold_ms": 5000.0,
            },
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "healthy"
    assert data["iterations"] == 2