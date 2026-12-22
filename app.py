#!/usr/bin/env python3
"""Flask full-stack web wrapper for Cisco ASA/FTD VPN monitoring and hardening."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from flask import Flask, jsonify, render_template, request

PROJECT_ROOT = Path(__file__).resolve().parent


def _load_module_from_candidates(module_name: str, filenames: tuple[str, ...]) -> ModuleType:
    """Load a module from the project root or Scripts/scripts subdirectories."""
    search_dirs = (
        PROJECT_ROOT,
        PROJECT_ROOT / "Scripts",
        PROJECT_ROOT / "scripts",
    )
    for directory in search_dirs:
        if not directory.is_dir():
            continue
        for filename in filenames:
            candidate = directory / filename
            if candidate.is_file():
                dir_str = str(directory)
                if dir_str not in sys.path:
                    sys.path.insert(0, dir_str)
                spec = importlib.util.spec_from_file_location(module_name, candidate)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[module_name] = module
                    spec.loader.exec_module(module)
                    return module
    raise FileNotFoundError(
        f"Could not find any of {filenames} under {[str(d) for d in search_dirs]}"
    )


def _resolve_callable(module: ModuleType, names: tuple[str, ...]):
    for name in names:
        fn = getattr(module, name, None)
        if callable(fn):
            return fn
    raise AttributeError(f"Module '{module.__name__}' is missing any expected callable from {names}")


_harden_mod = _load_module_from_candidates("asa_harden", ("asa_harden.py",))
_monitor_mod = _load_module_from_candidates(
    "asa_vpn",
    ("asa_vpn.py", "asa_vpn_monitor.py"),
)

build_hardening_commands = _resolve_callable(_harden_mod, ("build_hardening_commands",))
run_monitor = _resolve_callable(_monitor_mod, ("run_monitor",))

app = Flask(__name__)


def _parse_int(payload: dict[str, object], key: str, default: int) -> int:
    value = payload.get(key, default)
    if isinstance(value, bool):
        raise ValueError(f"{key} must be an integer, not a boolean")
    return int(value)


def _parse_float(payload: dict[str, object], key: str, default: float) -> float:
    value = payload.get(key, default)
    if isinstance(value, bool):
        raise ValueError(f"{key} must be a number, not a boolean")
    return float(value)


@app.get("/")
def index() -> str:
    """Render the full-stack web dashboard."""
    return render_template("index.html")


@app.get("/api/health")
def api_health():
    """Lightweight health check for local dashboard/test verification."""
    return jsonify({"status": "ok", "project_root": str(PROJECT_ROOT)}), 200


@app.post("/api/monitor")
def api_monitor():
    """Run SSL VPN portal availability and latency probes and return JSON."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "error": "Request body must be a JSON object"}), 400

    url = str(payload.get("url", "")).strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return jsonify({"status": "error", "error": "URL must start with http:// or https://"}), 400

    try:
        iterations = _parse_int(payload, "iterations", 3)
        threshold_ms = _parse_float(payload, "latency_threshold_ms", 500.0)
        insecure_tls = bool(payload.get("insecure_tls", False))

        report = run_monitor(
            url=url,
            iterations=iterations,
            latency_threshold_ms=threshold_ms,
            insecure_tls=insecure_tls,
        )
        return jsonify(report), 200
    except (ValueError, TypeError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


@app.post("/api/harden/dry-run")
def api_harden_dry_run():
    """Generate ASA hardening CLI commands in safe dry-run mode (no SSH applied)."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "error": "Request body must be a JSON object"}), 400

    host = str(payload.get("host", "127.0.0.1")).strip() or "127.0.0.1"
    tls_version = str(payload.get("tls_version", "tlsv1.2")).strip()
    commit_memory = bool(payload.get("commit_memory", True))

    try:
        idle_min = _parse_int(payload, "idle_timeout_min", 30)
        session_min = _parse_int(payload, "session_timeout_min", 480)

        commands = build_hardening_commands(
            tls_version=tls_version,
            idle_timeout_minutes=idle_min,
            session_timeout_minutes=session_min,
            commit_memory=commit_memory,
        )
        return jsonify(
            {
                "status": "dry_run_ready",
                "host": host,
                "tls_version": tls_version,
                "idle_timeout_minutes": idle_min,
                "session_timeout_minutes": session_min,
                "nvram_commit": commit_memory,
                "commands": commands,
            }
        ), 200
    except (ValueError, TypeError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)