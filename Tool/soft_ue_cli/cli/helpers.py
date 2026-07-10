"""Shared helpers for CLI tool handlers — arg parsing, output formatting, bridge dispatch."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def emit_structured_error(code: str, message: str, **extra: object) -> None:
    payload = {"success": False, "code": code, "error": message}
    payload.update(extra)
    print_json(payload)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------


def parse_vector(csv: str) -> list[float]:
    try:
        return [float(x) for x in csv.split(",")]
    except ValueError:
        print(f"error: expected comma-separated numbers, got '{csv}'", file=sys.stderr)
        sys.exit(1)


def parse_int_list(csv: str) -> list[int]:
    try:
        return [int(x) for x in csv.split(",")]
    except ValueError:
        print(f"error: expected comma-separated integers, got '{csv}'", file=sys.stderr)
        sys.exit(1)


def parse_json_arg(value: str, flag: str) -> object:
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        print(f"error: {flag} must be valid JSON", file=sys.stderr)
        sys.exit(1)


def parse_json_object_arg(value: object, flag: str) -> dict:
    if isinstance(value, dict):
        return value
    parsed = parse_json_arg(str(value), flag)
    if not isinstance(parsed, dict):
        print(f"error: {flag} must be a JSON object", file=sys.stderr)
        sys.exit(1)
    return parsed


def parse_optional_int_list(value: object | None) -> list[int] | None:
    if value is None:
        return None
    if isinstance(value, list):
        try:
            return [int(item) for item in value]
        except (TypeError, ValueError):
            print(f"error: expected integer list, got '{value}'", file=sys.stderr)
            sys.exit(1)
    return parse_int_list(str(value))


# ---------------------------------------------------------------------------
# Bridge dispatch
# ---------------------------------------------------------------------------


def run_tool(tool_name: str, arguments: dict) -> dict:
    """Call a bridge tool, handle errors, exit on failure."""
    from ..bridge.errors import BridgeError, ErrorKind, format_bug_nudge
    from ..bridge.client import call_tool

    try:
        return call_tool(tool_name, arguments)
    except BridgeError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        if exc.kind == ErrorKind.UNEXPECTED:
            print(format_bug_nudge(exc.tool_name, exc.message), file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# PIE helpers
# ---------------------------------------------------------------------------


def query_pie_state() -> dict | None:
    from ..bridge.errors import BridgeError
    from ..bridge.client import call_tool

    try:
        return call_tool("pie-session", {"action": "get-state"})
    except BridgeError:
        return None


def ensure_pie_running(
    *,
    auto_start: bool,
    map_path: str | None = None,
    timeout: float | None = None,
    command_name: str,
) -> None:
    from ..bridge.client import call_tool

    state = query_pie_state()
    if state and state.get("state") in {"running", "starting"}:
        return

    if not auto_start:
        emit_structured_error(
            "PIE_NOT_RUNNING",
            "PIE session is not running. Start PIE first or use --auto-start-pie.",
            command=command_name,
        )

    start_args: dict[str, object] = {"action": "start"}
    if map_path:
        start_args["map"] = map_path
    if timeout is not None:
        start_args["timeout"] = timeout
    call_tool("pie-session", start_args)


# ---------------------------------------------------------------------------
# MSYS path fix
# ---------------------------------------------------------------------------


def fix_msys_asset_path(path: str) -> str:
    """Reverse MSYS/Git Bash path mangling for UE asset paths."""
    if not path or "/" not in path:
        return path
    mount_points = ("/Game/", "/Engine/", "/Script/", "/Temp/", "/Niagara/", "/Paper2D/")
    for mp in mount_points:
        idx = path.find(mp[1:])
        if idx > 0 and path[0] != "/":
            return mp + path[idx + len(mp) - 1:]
    return path
