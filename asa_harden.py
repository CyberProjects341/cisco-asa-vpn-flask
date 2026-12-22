#!/usr/bin/env python3
"""Enforce Cisco ASA VPN crypto baselines, session timeouts, and non-volatile memory commit."""

from __future__ import annotations

import argparse
import json
import sys
import time


def _json_error(message: str) -> int:
    print(json.dumps({"status": "error", "error": message}, indent=2))
    return 1


def build_hardening_commands(
    tls_version: str = "tlsv1.2",
    idle_timeout_minutes: int = 30,
    session_timeout_minutes: int = 480,
    commit_memory: bool = True,
) -> list[str]:
    """Generate ordered Cisco ASA CLI commands for crypto, timeouts, and NVRAM persistence."""
    if tls_version not in {"tlsv1.2", "tlsv1.3"}:
        raise ValueError("tls_version must be 'tlsv1.2' or 'tlsv1.3'")
    if idle_timeout_minutes < 1 or session_timeout_minutes < 1:
        raise ValueError("Timeouts must be at least 1 minute")

    commands = [
        "configure terminal",
        f"ssl server-version {tls_version}",
        'ssl cipher tlsv1.2 custom "ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384"',
        "no ssl encryption rc4-md5",
        "no ssl encryption des",
        "no ssl encryption 3des",
        "webvpn",
        f" inactivity-timeout {idle_timeout_minutes * 60}",
        f" session-timeout {session_timeout_minutes}",
        "exit",
        "vpn-sessiondb max-anyconnect-premium-or-essentials-limit default",
    ]
    if commit_memory:
        commands.append("end")
        commands.append("write memory")
    return commands


def apply_via_paramiko(
    host: str,
    port: int,
    username: str,
    password: str,
    commands: list[str],
    timeout: float = 10.0,
) -> dict[str, object]:
    """Connect over SSH using Paramiko and push hardening commands to a Cisco ASA device."""
    try:
        import paramiko  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Paramiko is not installed. Install with: pip install paramiko") from exc

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(
            hostname=host,
            port=port,
            username=username,
            password=password,
            timeout=timeout,
            look_for_keys=False,
            allow_agent=False,
        )
        shell = client.invoke_shell()
        time.sleep(0.5)
        outputs: list[str] = []
        for cmd in commands:
            shell.send(cmd + "\n")
            time.sleep(0.3)
            if shell.recv_ready():
                outputs.append(shell.recv(65535).decode("utf-8", errors="replace"))
        return {
            "transport": "paramiko_ssh",
            "host": host,
            "port": port,
            "commands_sent": len(commands),
            "output_chunks": len(outputs),
        }
    finally:
        client.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or apply Cisco ASA VPN hardening commands and commit NVRAM."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Target Cisco ASA management/SSH IP")
    parser.add_argument("--port", type=int, default=22, help="SSH port (default: 22)")
    parser.add_argument("--username", default="", help="SSH username for Paramiko connection")
    parser.add_argument("--password", default="", help="SSH password for Paramiko connection")
    parser.add_argument(
        "--tls-version",
        choices=["tlsv1.2", "tlsv1.3"],
        default="tlsv1.2",
        help="Enforced TLS server version (default: tlsv1.2)",
    )
    parser.add_argument(
        "--idle-timeout-min",
        type=int,
        default=30,
        help="VPN idle timeout in minutes (default: 30)",
    )
    parser.add_argument(
        "--session-timeout-min",
        type=int,
        default=480,
        help="VPN max session timeout in minutes (default: 480)",
    )
    parser.add_argument(
        "--no-write-memory",
        action="store_true",
        help="Omit 'write memory' non-volatile memory commit step",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Connect via Paramiko and apply commands instead of dry-run mode",
    )
    args = parser.parse_args(argv)

    try:
        commands = build_hardening_commands(
            tls_version=args.tls_version,
            idle_timeout_minutes=args.idle_timeout_min,
            session_timeout_minutes=args.session_timeout_min,
            commit_memory=not args.no_write_memory,
        )
    except ValueError as exc:
        return _json_error(f"Invalid hardening parameter: {exc}")

    if not args.apply:
        print(
            json.dumps(
                {
                    "status": "dry_run_ready",
                    "host": args.host,
                    "tls_version": args.tls_version,
                    "idle_timeout_minutes": args.idle_timeout_min,
                    "session_timeout_minutes": args.session_timeout_min,
                    "nvram_commit": not args.no_write_memory,
                    "commands": commands,
                },
                indent=2,
            )
        )
        return 0

    if not args.username:
        return _json_error("--username is required when --apply is set")

    try:
        ssh_result = apply_via_paramiko(
            host=args.host,
            port=args.port,
            username=args.username,
            password=args.password,
            commands=commands,
        )
    except (RuntimeError, OSError) as exc:
        return _json_error(f"Hardening execution failed: {exc}")

    print(
        json.dumps(
            {
                "status": "applied",
                "nvram_commit": not args.no_write_memory,
                "commands": commands,
                "ssh": ssh_result,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())