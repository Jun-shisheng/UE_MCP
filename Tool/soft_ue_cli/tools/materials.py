"""Material tools — query materials, compile, MPC management."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "query-material",
    "Inspect a Material or MaterialInstance: expressions, parameters, parent chain.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Material asset path"),
        "include": ParamSpec(type="string", description="Comma-separated sections to include"),
        "include_positions": ParamSpec(type="boolean", description="Include node position data"),
        "no_defaults": ParamSpec(type="boolean", description="Exclude default parameter values"),
        "parameter_filter": ParamSpec(type="string", description="Filter parameters by name"),
        "parent_chain": ParamSpec(type="boolean", description="Walk up the parent chain"),
    },
    category="materials",
)
def cmd_query_material(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include:
        arguments["include"] = args.include
    if args.include_positions:
        arguments["include_positions"] = True
    if args.no_defaults:
        arguments["include_defaults"] = False
    if args.parameter_filter:
        arguments["parameter_filter"] = args.parameter_filter
    if args.parent_chain:
        arguments["parent_chain"] = True
    print_json(run_tool("query-material", arguments))


@register(
    "compile-material",
    "Compile a Material or MaterialInstance asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Material asset path"),
    },
    category="materials",
)
def cmd_compile_material(args: argparse.Namespace) -> None:
    print_json(run_tool("compile-material", {"asset_path": args.asset_path}))


@register(
    "query-mpc",
    "Get or set a Material Parameter Collection value.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="MPC asset path"),
        "action": ParamSpec(type="string", description="get (default) or set"),
        "parameter_name": ParamSpec(type="string",
                                    description="Parameter name (required for set)"),
        "value": ParamSpec(type="any", description="New value (number or JSON array for vectors)"),
        "world": ParamSpec(type="string", enum=["editor", "pie", "game"],
                           description="Target world context"),
    },
    category="materials",
)
def cmd_query_mpc(args: argparse.Namespace) -> None:
    import sys

    arguments: dict = {"asset_path": args.asset_path}
    if args.action:
        arguments["action"] = args.action
    if args.parameter_name:
        arguments["parameter_name"] = args.parameter_name
    if args.value is not None:
        val = args.value.strip()
        if val.startswith("["):
            arguments["value"] = parse_json_arg(val, "--value")
        else:
            try:
                arguments["value"] = float(val)
            except ValueError:
                print(f"error: expected a number or JSON array, got '{val}'", file=sys.stderr)
                sys.exit(1)
    if args.world:
        arguments["world"] = args.world
    print_json(run_tool("query-mpc", arguments))
