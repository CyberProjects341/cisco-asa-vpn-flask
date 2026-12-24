# Automated Vulnerability Assessment, Safe Attack Simulation & Hardening Console for Cisco ASA/FTD VPN Services (Built In Flask)

A Flask-based defensive security web console and CLI toolkit for probing SSL VPN portal availability and generating **safe, auditable dry-run** Cisco ASA/FTD hardening baselines.

---

## 5 Ws Overview

### Who
- **Author / Maintainer:** Karthik Shankar Prasad (`CyberProjects341` on GitHub).
- **Target Audience:** SOC Analysts, Security Analysts, Network Engineers, GRC/Vulnerability Management analysts, and technical recruiters evaluating hands-on defensive automation and lab engineering.

### What
- A dual-interface security lab combining:
  - A **Flask web console** (`app.py` + `templates/`) exposing JSON endpoints for portal monitoring and dry-run hardening previews.
  - A **SSL VPN portal monitor** (`asa_vpn.py`) that checks reachability, HTTP status codes, availability percentages, latency thresholds, and `healthy` / `degraded` states.
  - A **Cisco ASA/FTD hardening command builder** (`asa_harden.py`) that produces `DRY_RUN_READY` CLI baselines (TLS 1.2 enforcement, modern cipher suites, legacy cipher removal, WebVPN timeouts, and optional NVRAM commit) without pushing live SSH changes.
  - A **thin CLI wrapper** (`Scripts\asa_vpn.py`) that delegates execution to the root `asa_vpn.py` to avoid duplicating `argparse` flags.
  - A **pytest test suite** covering monitoring, hardening, CLI subprocess behavior, and Flask routes.

### Why
- Firewall and VPN changes carry high operational risk; teams need deterministic pre-change previews and repeatable availability checks before touching production appliances.
- Demonstrates defensive engineering discipline: separation of concerns, JSON-first telemetry, safe dry-run defaults, regression testing, and clean Git/GitHub publishing workflows.

### Where
- **Local Workstation:** `C:\dev\cisco-asa-vpn-flask` (Windows PowerShell, Python 3.11.4, `pytest 9.2.0`, VS Code).
- **Web Console URL:** `http://127.0.0.1:5000` (local lab binding; use a production WSGI server for shared deployments).
- **Remote Repository:** `https://github.com/CyberProjects341/cisco-asa-vpn-flask.git` (branch `main`).

### How
1. Start the Flask console (`py app.py`) and optionally a local probe target (`py -m http.server 8080 --bind 127.0.0.1`).
2. Run portal probes or generate dry-run ASA CLI commands via the browser UI, JSON API (`POST /api/monitor`, `POST /api/harden/dry-run`), or CLI (`py .\asa_vpn.py ...`).
3. Validate behavior with `py -m pytest` before committing and pushing to `origin/main`.

---

## Project Structure & File Meanings

| Path | Role / Meaning |
| :--- | :--- |
| `app.py` | Flask web application entry point serving the UI and JSON API endpoints (`/api/monitor`, `/api/harden/dry-run`). |
| `asa_vpn.py` | Core SSL VPN portal monitoring and probing module/CLI (iterations, status codes, latency SLA checks, optional TLS bypass). |
| `asa_harden.py` | Cisco ASA/FTD hardening baseline builder generating dry-run CLI commands (`DRY_RUN_READY`) without live SSH execution. |
| `Scripts\asa_vpn.py` | Minimal wrapper script delegating CLI execution to the root `asa_vpn.py` via `importlib` so `argparse` flags stay in one place. |
| `templates/` | HTML templates rendered by Flask for the interactive lab dashboard. |
| `test_asa_vpn.py` | Root-level unit tests for VPN monitoring logic. |
| `test_asa_harden.py` | Root-level unit tests for hardening command generation. |
| `test_webapp.py` | Root-level integration tests for Flask routes and API responses. |
| `tests/` | Additional test suite directory (including `tests/test_asa_vpn_monitor.py` for subprocess CLI checks and any nested copies). |
| `*.png` | Lab screenshots and telemetry captures documenting UI states, healthy/degraded probes, dry-run output, and IDE setup. |
| `.gitignore` | Excludes Python bytecode (`__pycache__`, `*.py[cod]`), `.pytest_cache`, virtual environments, backups (`*.bak`), and secrets (`.env`). |
| `README.md` | Project documentation, architecture notes, CLI/API reference, and operational guidance. |

---

## Screenshots & Visual Captures

| Capture | What It Shows |
| :--- | :--- |
| `cisco_asa_image.PNG` | Main **Cisco ASA/FTD VPN Lab Console** layout with SSL VPN Portal Monitor, Hardening Command Builder (Dry-Run), and live JSON output. |
| `vpn-monitor-healthy.png` | Healthy baseline JSON response from `/api/monitor` against a local test target (`reachable: true`, HTTP `200`, `status: "healthy"`). |
| `SSL_Degraded.PNG` | Degraded/unreachable detection when a target endpoint fails to connect or breaches latency thresholds. |
| `DRY_RUN_READY.PNG` | `DRY_RUN_READY` JSON output showing generated Cisco ASA CLI commands and `nvram_commit: true`. |
| `05-vscode-flask-running.png` | VS Code workspace alongside the running Flask server on `http://127.0.0.1:5000`. |
| `06-asa-vpn-cli-help.png` | CLI `--help` output from PowerShell showing available flags for the VPN monitor script. |
---

## Command-Line Interface (CLI) Reference

### Help Commands

```powershell
# Root scripts
py .\asa_vpn.py --help
py .\asa_harden.py --help

# Wrapper / companion scripts
py .\Scripts\asa_vpn.py --help
py .\Scripts\asa_harden.py --help

Monitoring & Wrapper Execution
# Run a direct SSL VPN portal probe against a local test server
py .\asa_vpn.py --url [http://127.0.0.1:8080](http://127.0.0.1:8080) --iterations 3 --latency-threshold-ms 500

# Invoke via the wrapper script
py .\Scripts\asa_vpn.py --url [http://127.0.0.1:8080](http://127.0.0.1:8080) --iterations 3 --latency-threshold-ms 500

Local Web Server & Test Target
# Terminal 1: Flask lab console
py .\app.py
# Terminal 2: Local HTTP test endpoint
py -m http.server 8080 --bind 127.0.0.1

API Reference
POST /api/monitor

$body = @{
    url = "[http://127.0.0.1:8080](http://127.0.0.1:8080)"
    iterations = 3
    latency_threshold_ms = 500
    insecure_tls = $false
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "[http://127.0.0.1:5000/api/monitor](http://127.0.0.1:5000/api/monitor)" -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 5

POST /api/harden/dry-run

$body = @{
    host = "127.0.0.1"
    tls_version = "tlsv1.2"
    idle_timeout_minutes = 30
    session_timeout_minutes = 480
    nvram_commit = $true
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "[http://127.0.0.1:5000/api/harden/dry-run](http://127.0.0.1:5000/api/harden/dry-run)" -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 5

Sample Dry-Run Response:

{
  "commands": [
    "configure terminal",
    "ssl server-version tlsv1.2",
    "ssl cipher tlsv1.2 custom \"ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384\"",
    "no ssl encryption rc4-md5",
    "no ssl encryption des",
    "no ssl encryption 3des",
    "webvpn",
    "inactivity-timeout 1800",
    "session-timeout 480",
    "exit",
    "end",
    "write memory"
  ],
  "host": "127.0.0.1",
  "nvram_commit": true,
  "status": "dry_run_ready",
  "tls_version": "tlsv1.2"
}

Testing & Verification

py -m pytest --version
py -m pytest

What I Learned
Single-source CLI delegation: Wrapping Scripts\asa_vpn.py around the root asa_vpn.py via importlib.util.spec_from_file_location avoids flag drift and sys.path shadowing.

Safe-by-default security tooling: Separating read-only telemetry and dry-run CLI generation from live firewall mutations makes lab tools auditable and safe to demo.

Test discovery hygiene: Duplicate test filenames across root and tests/ trigger pytest import-file mismatches, and subprocess tests break fast when hardcoded script paths drift from repo layout.

Git & GitHub onboarding on Windows: Initializing main, configuring origin, authenticating gh / Git Credential Manager, and creating an empty remote repository (without a conflicting browser README) prevent push rejections.

Technical Challenges Encountered
pytest collection collisions: Duplicate test_asa_harden.py and test_webapp.py files in both root and tests/ caused import mismatches until consolidated/cleaned.

Stale subprocess test path: tests/test_asa_vpn_monitor.py referenced scripts/asa_vpn_monitor.py, returning exit code 2 until updated to the actual script path (and ensuring invalid-scheme handling aligns).

CRLF/LF line-ending warnings: Windows Git operations surfaced LF will be replaced by CRLF notices on tracked text files.

Remote setup & auth friction: origin already existed locally, the GitHub repo initially didn't exist on CyberProjects341 (Repository not found), and gh required browser device auth before pushing main.

Security & Lab Disclaimer
Built strictly for authorized, isolated lab environments and educational demonstrations. Review and validate all generated Cisco ASA/FTD CLI commands in a staging lab before applying changes to production devices.
