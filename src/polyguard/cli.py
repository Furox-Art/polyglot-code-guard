"""Command-line interface for Polyguard."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .runner import _validate_timeout, render_report, run_checks


def _timeout_arg(value: str) -> float:
    try:
        return _validate_timeout(float(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polyguard",
        description="Run project test suites and fail closed when verification is incomplete.",
    )
    parser.add_argument("verify", nargs="?", choices=["verify"], default="verify")
    parser.add_argument("--path", default=".", help="Project directory to verify.")
    parser.add_argument("--config", help="Path to a Polyguard TOML config (default: .polyguard.toml in project root).")
    parser.add_argument("--timeout", type=_timeout_arg, default=120, help="Timeout per command in seconds (1-3600).")
    parser.add_argument("--details", action="store_true", help="Show per-language diagnostics.")
    parser.add_argument("--json", action="store_true", help="Emit a machine-readable JSON report.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    report = run_checks(Path(args.path), timeout=args.timeout, config_path=args.config)
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(errors="replace")
        except (ValueError, OSError):
            pass
    try:
        print(render_report(report, details=args.details, as_json=args.json))
    except (BrokenPipeError, UnicodeEncodeError):
        # Closed pipe / unencodable stdout: fail cleanly, never traceback.
        try:
            import os

            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except OSError:
            pass
        return 1
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
