#!/usr/bin/env python3
"""Thin CLI wrapper delegating execution to the repository-root asa_vpn.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import runpy
import sys


def _load_root_module():
    root_path = Path(__file__).resolve().parent.parent / "asa_vpn.py"
    if not root_path.is_file():
        raise FileNotFoundError(f"Root asa_vpn.py not found at {root_path}")

    spec = importlib.util.spec_from_file_location("root_asa_vpn", root_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load module spec from {root_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("root_asa_vpn", module)
    spec.loader.exec_module(module)
    return module, root_path


def main(argv: list[str] | None = None) -> int:
    module, root_path = _load_root_module()

    if hasattr(module, "main") and callable(module.main):
        original_argv = sys.argv
        try:
            if argv is not None:
                sys.argv = [str(root_path), *argv]
            result = module.main()
            return int(result) if isinstance(result, int) else 0
        finally:
            sys.argv = original_argv

    # Fallback if root asa_vpn.py only executes under __main__
    original_argv = sys.argv
    try:
        sys.argv = [str(root_path), *(argv if argv is not None else sys.argv[1:])]
        runpy.run_path(str(root_path), run_name="__main__")
        return 0
    except SystemExit as exc:
        if isinstance(exc.code, int):
            return exc.code
        return 0 if exc.code is None else 1
    finally:
        sys.argv = original_argv


if __name__ == "__main__":
    raise SystemExit(main())