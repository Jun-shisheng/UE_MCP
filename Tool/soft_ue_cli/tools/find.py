"""Search tools — find references, validate class paths, class hierarchy."""

from __future__ import annotations

import argparse

from ..cli.helpers import print_json, run_tool
from .registry import ParamSpec, register


@register(
    "find-references",
    "Find all references to an asset, variable, function, or node class.",
    params={
        "type": ParamSpec(type="string", required=True, positional=True,
                          enum=["asset", "variable", "function", "node_class"],
                          description="Type of reference to search for"),
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Asset path to search within"),
        "variable_name": ParamSpec(type="string", description="Variable name filter"),
        "node_class": ParamSpec(type="string", description="Node class filter"),
        "function_name": ParamSpec(type="string", description="Function name filter"),
        "limit": ParamSpec(type="integer", description="Max results"),
        "search": ParamSpec(type="string", description="Search within reference details"),
    },
    category="find",
)
def cmd_find_references(args: argparse.Namespace) -> None:
    arguments: dict = {
        "type": args.type,
        "asset_path": args.asset_path,
    }
    if args.variable_name:
        arguments["variable_name"] = args.variable_name
    if args.node_class:
        arguments["node_class"] = args.node_class
    if args.function_name:
        arguments["function_name"] = args.function_name
    if args.limit is not None:
        arguments["limit"] = args.limit
    if args.search:
        arguments["search"] = args.search
    print_json(run_tool("find-references", arguments))


@register(
    "validate-class-path",
    "Validate a UE class path and return ancestor chain info.",
    params={
        "class_path": ParamSpec(type="string", required=True, positional=True,
                                description="UE class path to validate"),
        "parent_depth": ParamSpec(type="integer",
                                  description="How many parent classes to include"),
    },
    category="find",
)
def cmd_validate_class_path(args: argparse.Namespace) -> None:
    arguments: dict = {"class_path": args.class_path}
    if args.parent_depth is not None:
        arguments["parent_depth"] = args.parent_depth
    print_json(run_tool("validate-class-path", arguments))


@register(
    "get-class-hierarchy",
    "Get the class hierarchy tree for a UE class.",
    params={
        "class_name": ParamSpec(type="string", required=True, positional=True,
                                description="UE class name"),
        "direction": ParamSpec(type="string", enum=["children", "parents"],
                               description="children (subclasses) or parents (ancestors)"),
        "depth": ParamSpec(type="integer", description="How many levels to traverse"),
        "no_blueprints": ParamSpec(type="boolean",
                                   description="Exclude Blueprint subclasses"),
    },
    bridge_tool="get-class-hierarchy",
    category="find",
)
def cmd_class_hierarchy(args: argparse.Namespace) -> None:
    arguments: dict = {"class_name": args.class_name}
    if args.direction:
        arguments["direction"] = args.direction
    if args.depth is not None:
        arguments["depth"] = args.depth
    if args.no_blueprints:
        arguments["include_blueprints"] = False
    print_json(run_tool("get-class-hierarchy", arguments))
