"""PIE (Play-In-Editor) tools — session control, tick, pawn inspection."""

from __future__ import annotations

import argparse
import sys

from ..cli.helpers import ensure_pie_running, parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "pie-session",
    "Control the Play-In-Editor session: start, stop, restart, get-state, wait-for.",
    params={
        "action": ParamSpec(type="string", required=True, positional=True,
                            enum=["start", "stop", "restart", "get-state", "wait-for"],
                            description="Session action"),
        "mode": ParamSpec(type="string", description="Play mode override"),
        "map": ParamSpec(type="string", description="Map path to load on start"),
        "timeout": ParamSpec(type="number", description="Timeout in seconds"),
        "include": ParamSpec(type="string", description="Comma-separated info to include in state"),
        "actor_name": ParamSpec(type="string", description="Actor name for wait-for condition"),
        "property": ParamSpec(type="string", description="Property path for wait-for condition"),
        "operator": ParamSpec(type="string",
                              description="Comparison operator for wait-for"),
        "expected": ParamSpec(type="any", description="Expected value for wait-for"),
        "wait_timeout": ParamSpec(type="number", description="Wait-for poll timeout"),
    },
    category="pie",
)
def cmd_pie_session(args: argparse.Namespace) -> None:
    arguments: dict = {"action": args.action}
    if args.mode:
        arguments["mode"] = args.mode
    if args.map:
        arguments["map"] = args.map
    if args.timeout is not None:
        arguments["timeout"] = args.timeout
    if args.include:
        arguments["include"] = args.include.split(",")
    if args.actor_name:
        arguments["actor_name"] = args.actor_name
    if args.property:
        arguments["property"] = args.property
    if args.operator:
        arguments["operator"] = args.operator
    if args.expected is not None:
        arguments["expected"] = parse_json_arg(args.expected, "--expected")
    if args.wait_timeout is not None:
        arguments["wait_timeout"] = args.wait_timeout
    print_json(run_tool("pie-session", arguments))


@register(
    "pie-tick",
    "Advance PIE by a number of frames.",
    params={
        "frames": ParamSpec(type="integer", required=True, positional=True,
                            description="Number of frames to advance"),
        "delta": ParamSpec(type="number", description="Fixed delta time per frame"),
        "no_auto_start": ParamSpec(type="boolean", description="Don't auto-start PIE"),
        "map": ParamSpec(type="string", description="Map path for auto-start"),
    },
    category="pie",
)
def cmd_pie_tick(args: argparse.Namespace) -> None:
    arguments: dict = {"frames": args.frames}
    if args.delta is not None:
        arguments["delta"] = args.delta
    if args.no_auto_start:
        arguments["auto_start"] = False
    if args.map:
        arguments["map"] = args.map
    print_json(run_tool("pie-tick", arguments))


@register(
    "exec-console-command",
    "Execute a UE console command in editor or PIE world.",
    params={
        "command_parts": ParamSpec(type="string", required=True, positional=True,
                                   description="Console command string"),
        "world": ParamSpec(type="string", required=True, positional=True,
                           enum=["editor", "pie", "game"],
                           description="Target world (pie requires running PIE)"),
        "player_index": ParamSpec(type="integer", description="Player controller index"),
        "auto_start_pie": ParamSpec(type="boolean", description="Auto-start PIE if not running"),
        "map": ParamSpec(type="string", description="Map path for auto-start"),
        "pie_timeout": ParamSpec(type="number", description="PIE start timeout"),
    },
    category="pie",
)
def cmd_exec_console_command(args: argparse.Namespace) -> None:
    if args.world == "pie":
        ensure_pie_running(
            auto_start=args.auto_start_pie,
            map_path=args.map,
            timeout=args.pie_timeout,
            command_name="exec-console-command",
        )
    arguments: dict = {
        "command": " ".join(args.command_parts),
        "world": args.world,
    }
    if args.player_index is not None:
        arguments["player_index"] = args.player_index
    print_json(run_tool("exec-console-command", arguments))


@register(
    "inspect-pawn-possession",
    "Inspect which controllers possess which pawns in the current world.",
    params={
        "world": ParamSpec(type="string", required=True, positional=True,
                           enum=["editor", "pie", "game"],
                           description="Target world"),
        "class_filter": ParamSpec(type="string", description="Filter by class"),
        "actor_name": ParamSpec(type="string", description="Filter by actor name"),
        "include_hidden": ParamSpec(type="boolean", description="Include hidden actors"),
        "auto_start_pie": ParamSpec(type="boolean", description="Auto-start PIE"),
        "map": ParamSpec(type="string", description="Map path for auto-start"),
        "pie_timeout": ParamSpec(type="number", description="PIE start timeout"),
    },
    category="pie",
)
def cmd_inspect_pawn_possession(args: argparse.Namespace) -> None:
    if args.world == "pie":
        ensure_pie_running(
            auto_start=args.auto_start_pie,
            map_path=args.map,
            timeout=args.pie_timeout,
            command_name="inspect-pawn-possession",
        )
    arguments: dict = {"world": args.world}
    if args.class_filter:
        arguments["class_filter"] = args.class_filter
    if args.actor_name:
        arguments["actor_name"] = args.actor_name
    if args.include_hidden:
        arguments["include_hidden"] = True
    print_json(run_tool("inspect-pawn-possession", arguments))
