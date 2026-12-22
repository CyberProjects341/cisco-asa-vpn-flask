"""Unit tests for asa_harden.py dry-run hardening command generation."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
from types import ModuleType

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_harden_script() -> Path:
    candidates = (
        PROJECT_ROOT / "asa_harden.py",
        PROJECT_ROOT / "Scripts" / "asa_harden.py",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Could not find asa_harden.py in: {candidates}")


def _load_harden_module() -> ModuleType:
    script_path = _resolve_harden_script()
    spec = importlib.util.spec_from_file_location("asa_harden_under_test", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_hardening_commands_defaults_and_commit() -> None:
    mod = _load_harden_module()
    commands = mod.build_hardening_commands()

    assert isinstance(commands, list)
    assert commands[0] == "configure terminal"
    assert "ssl server-version tlsv1.2" in commands
    assert commands[-1] == "write memory"


def test_build_hardening_commands_tlsv1_3_without_commit() -> None:
    mod = _load_harden_module()
    commands = mod.build_hardening_commands(
        tls_version="tlsv1.3",
        idle_timeout_minutes=15,
        session_timeout_minutes=240,
        commit_memory=False,
    )

    assert isinstance(commands, list)
    assert "ssl server-version tlsv1.3" in commands
    assert "write memory" not in commands


@pytest.mark.parametrize(
    "kwargs",
    [
        {"tls_version": "sslv3"},
        {"tls_version": "tlsv1.0"},
        {"tls_version": "TLSv1.3"},
        {"idle_timeout_minutes": 0},
        {"session_timeout_minutes": 0},
    ],
)
def test_build_hardening_commands_rejects_invalid_values(kwargs: dict[str, object]) -> None:
    mod = _load_harden_module()
    with pytest.raises(ValueError):
        mod.build_hardening_commands(**kwargs)


def test_harden_cli_dry_run_exits_zero() -> None:
    script_path = _resolve_harden_script()
    proc = subprocess.run(
        [
            sys.executable,
            str(script_path),
            "--tls-version",
            "tlsv1.2",
            "--no-write-memory",
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"


def test_harden_cli_rejects_invalid_tls_choice() -> None:
    script_path = _resolve_harden_script()
    proc = subprocess.run(
        [sys.executable, str(script_path), "--tls-version", "sslv3"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 2, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    assert "invalid choice: 'sslv3'" in proc.stderr
