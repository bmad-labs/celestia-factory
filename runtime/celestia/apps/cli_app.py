# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
import argparse
import json
import sys
import traceback
from pathlib import Path
from typing import NoReturn

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from celestia.shared.transports.cli.install_check import (
    VersionProbe,
    probe_tool_version,
    run_install_check,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.response import Response


class _InputError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    """Raises on bad input, so the CLI answers with the response shape instead of argparse usage."""

    def error(self, message: str) -> NoReturn:
        raise _InputError(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="celestia")
    commands = parser.add_subparsers(dest="command", required=True)
    install_check = commands.add_parser(
        "install-check",
        help="check that uv, tmux, git, gh and claude are installed at their minimum versions",
    )
    install_check.add_argument("--json", action="store_true", help="print the response object only")
    return parser


def main(argv: list[str] | None = None, probe: VersionProbe = probe_tool_version) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        _build_parser().parse_args(argv)
        response, summary = run_install_check(probe)
    except _InputError as error:
        response = Response.failure(ErrorCode.INPUT_INVALID, str(error))
        summary = response.message
    except Exception:  # noqa: BLE001 -- every CLI outcome, even a crash, uses the response shape
        # The CLI keeps no log, so the detail goes to stderr; stdout stays the response shape.
        traceback.print_exc()
        response = Response.failure(ErrorCode.UNKNOWN)
        summary = response.message
    print(json.dumps(response.to_dict()) if "--json" in argv else summary)
    return response.exit_code


if __name__ == "__main__":
    sys.exit(main())
