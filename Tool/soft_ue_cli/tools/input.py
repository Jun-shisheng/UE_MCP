"""Input tools — trigger player input actions."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "trigger-input",
    "Trigger an input action or key press in the game world.",
    params={
        "action": ParamSpec(type="string", required=True, positional=True,
                            description="Input action name or key name"),
        "player_index": ParamSpec(type="integer", description="Player controller index"),
        "key": ParamSpec(type="string", description="Key name (if triggering a key press)"),
        "action_name": ParamSpec(type="string",
                                 description="Action name (if triggering a named action)"),
        "release": ParamSpec(type="boolean",
                             description="Release instead of press (default: press)"),
        "target": ParamSpec(type="array",
                            description="Target location [X, Y, Z] for aim/move actions"),
        "target_actor": ParamSpec(type="string",
                                  description="Target actor name for aim actions"),
    },
    category="input",
)
def cmd_trigger_input(args: argparse.Namespace) -> None:
    arguments: dict = {"action": args.action}
    if args.player_index is not None:
        arguments["player_index"] = args.player_index
    if args.key:
        arguments["key"] = args.key
    if args.action_name:
        arguments["action_name"] = args.action_name
    if args.release:
        arguments["pressed"] = False
    if args.target:
        if isinstance(args.target, list):
            arguments["target"] = args.target
        else:
            arguments["target"] = parse_json_arg(args.target, "--target")
    if args.target_actor:
        arguments["target_actor"] = args.target_actor
    print_json(run_tool("trigger-input", arguments))
