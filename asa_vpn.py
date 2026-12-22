#!/usr/bin/env python3
"""Monitor SSL VPN portal availability, HTTP status codes, and latency during stress runs."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from statistics import mean

DEFAULT_URL = "http://127.0.0.1:8080/+CSCOE+/logon.html"


def _json_error(message: str) -> int:
    print(json.dumps({"status": "error", "error": message}, indent=2))
    return 1


def probe_endpoint(url: str, timeout: float = 3.0, insecure_tls: bool = False) -> dict[str, object]:
    """Perform a single HTTP/HTTPS probe and measure round-trip latency in milliseconds."""
    context = None
    if url.lower().startswith("https://") and insecure_tls:
        context = ssl._create_unverified_context()

    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "ASA-VPN-Monitor/1.0"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "reachable": True,
                "http_status": resp.status,
                "latency_ms": elapsed_ms,
                "degraded": False,
            }
    except urllib.error.HTTPError as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "reachable": True,
            "http_status": exc.code,
            "latency_ms": elapsed_ms,
            "degraded": exc.code >= 500,
        }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "reachable": False,
            "http_status": None,
            "latency_ms": elapsed_ms,
            "degraded": True,
            "detail": str(exc),
        }


def run_monitor(
    url: str,
    iterations: int = 5,
    latency_threshold_ms: float = 500.0,
    timeout: float = 3.0,
    insecure_tls: bool = False,
) -> dict[str, object]:
    """Run multiple portal probes to measure availability, HTTP status codes, and latency."""
    if not (url.startswith("http://") or url.startswith("https://")):
        raise ValueError(f"Unsupported or invalid URL scheme: {url}")
    if iterations < 1:
        raise ValueError("iterations must be at least 1")
    if latency_threshold_ms <= 0:
        raise ValueError("latency-threshold-ms must be greater than 0")

    samples: list[dict[str, object]] = []
    latencies: list[float] = []
    up_count = 0

    for idx in range(1, iterations + 1):
        sample = probe_endpoint(url, timeout=timeout, insecure_tls=insecure_tls)
        latency = float(sample["latency_ms"])
        latencies.append(latency)
        is_degraded = bool(sample["degraded"]) or latency > latency_threshold_ms
        sample["degraded"] = is_degraded
        sample["sample_index"] = idx
        if bool(sample["reachable"]) and not is_degraded:
            up_count += 1
        samples.append(sample)

    avg_latency = round(mean(latencies), 2)
    max_latency = round(max(latencies), 2)
    availability_pct = round((up_count / iterations) * 100, 1)
    any_degraded = any(bool(s["degraded"]) for s in samples)

    if availability_pct == 100.0 and not any_degraded:
        status = "healthy"
    elif up_count > 0:
        status = "degraded"
    else:
        status = "down"

    return {
        "target_url": url,
        "iterations": iterations,
        "latency_threshold_ms": latency_threshold_ms,
        "availability_pct": availability_pct,
        "avg_latency_ms": avg_latency,
        "max_latency_ms": max_latency,
        "status": status,
        "samples": samples,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Track SSL VPN portal availability, HTTP response codes, and latency."
    )
    parser.add_argument(
        "--url",
        default=os.environ.get("ASA_VPN_URL", DEFAULT_URL),
        help=f"SSL VPN portal URL (default: {DEFAULT_URL})",
    )
    parser.add_argument("--iterations", type=int, default=5, help="Number of probe iterations (default: 5)")
    parser.add_argument(
        "--latency-threshold-ms",
        type=float,
        default=500.0,
        help="Latency threshold in ms above which response is flagged degraded (default: 500.0)",
    )
    parser.add_argument("--timeout", type=float, default=3.0, help="Per-request timeout in seconds")
    parser.add_argument(
        "--insecure-tls",
        action="store_true",
        help="Allow self-signed lab TLS certificates on HTTPS endpoints",
    )
    args = parser.parse_args(argv)

    try:
        report = run_monitor(
            url=args.url,
            iterations=args.iterations,
            latency_threshold_ms=args.latency_threshold_ms,
            timeout=args.timeout,
            insecure_tls=args.insecure_tls,
        )
    except ValueError as exc:
        return _json_error(f"Invalid parameter: {exc}")

    print(json.dumps(report, indent=2))
    return 0 if report["status"] != "down" else 1


if __name__ == "__main__":
    sys.exit(main())