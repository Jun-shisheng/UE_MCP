"""Blueprint tools — query, inspect, compile, modify interfaces and asset properties."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "query-blueprint",
    "Inspect a Blueprint asset: variables, functions, components, events, interfaces.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path, e.g. /Game/BP_Hero"),
        "include": ParamSpec(type="string", description="Comma-separated sections to include"),
        "no_detail": ParamSpec(type="boolean", description="Omit detailed per-item info"),
        "property_filter": ParamSpec(type="string", description="Filter properties by name wildcard"),
        "category_filter": ParamSpec(type="string", description="Filter properties by category wildcard"),
        "include_inherited": ParamSpec(type="boolean", description="Include inherited properties"),
        "component_filter": ParamSpec(type="string", description="Filter components by name wildcard"),
        "include_non_overridden": ParamSpec(type="boolean", description="Include non-overridden functions"),
        "search": ParamSpec(type="string", description="Search across variables, functions, and components"),
    },
    category="blueprints",
)
def cmd_query_blueprint(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include:
        arguments["include"] = args.include
    if args.no_detail:
        arguments["detailed"] = False
    if args.property_filter:
        arguments["property_filter"] = args.property_filter
    if args.category_filter:
        arguments["category_filter"] = args.category_filter
    if args.include_inherited:
        arguments["include_inherited"] = True
    if args.component_filter:
        arguments["component_filter"] = args.component_filter
    if args.include_non_overridden:
        arguments["include_non_overridden"] = True
    if args.search:
        arguments["search"] = args.search
    print_json(run_tool("query-blueprint", arguments))


@register(
    "query-blueprint-graph",
    "Inspect a Blueprint's event graph or function graph nodes and connections.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "node_guid": ParamSpec(type="string", description="Filter to a specific node by GUID"),
        "callable_name": ParamSpec(type="string", description="Filter to a specific function/event graph"),
        "list_callables": ParamSpec(type="boolean", description="List available callable graphs"),
        "graph_name": ParamSpec(type="string", description="Filter by graph name"),
        "graph_type": ParamSpec(type="string", description="Filter by graph type"),
        "include_positions": ParamSpec(type="boolean", description="Include node position data"),
        "search": ParamSpec(type="string", description="Search node names and class paths"),
        "include_anim_node_properties": ParamSpec(type="boolean",
                                                   description="Include animation node properties"),
    },
    category="blueprints",
)
def cmd_query_blueprint_graph(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.node_guid:
        arguments["node_guid"] = args.node_guid
    if args.callable_name:
        arguments["callable_name"] = args.callable_name
    if args.list_callables:
        arguments["list_callables"] = True
    if args.graph_name:
        arguments["graph_name"] = args.graph_name
    if args.graph_type:
        arguments["graph_type"] = args.graph_type
    if args.include_positions:
        arguments["include_positions"] = True
    if args.search:
        arguments["search"] = args.search
    if args.include_anim_node_properties:
        arguments["include_anim_node_properties"] = True
    print_json(run_tool("query-blueprint-graph", arguments))


@register(
    "compile-blueprint",
    "Compile a Blueprint asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
    },
    category="blueprints",
)
def cmd_compile_blueprint(args: argparse.Namespace) -> None:
    print_json(run_tool("compile-blueprint", {"asset_path": args.asset_path}))


@register(
    "set-asset-property",
    "Set a property value on a Blueprint or asset default object.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint/asset path"),
        "property_path": ParamSpec(type="string", required=True, positional=True,
                                   description="Property path (dot-separated for nested)"),
        "value": ParamSpec(type="any", description="New value (JSON-serializable)"),
        "component_name": ParamSpec(type="string", description="Target component, if setting a component property"),
        "clear_override": ParamSpec(type="boolean", description="Remove the property override"),
    },
    category="blueprints",
)
def cmd_set_asset_property(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "property_path": args.property_path,
    }
    if args.value is not None:
        arguments["value"] = parse_json_arg(args.value, "value")
    if args.component_name:
        arguments["component_name"] = args.component_name
    if args.clear_override:
        arguments["clear_override"] = True
    print_json(run_tool("set-asset-property", arguments))


@register(
    "modify-interface",
    "Add or remove an interface from a Blueprint.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "action": ParamSpec(type="string", required=True, positional=True,
                            enum=["add", "remove"], description="add or remove"),
        "interface_class": ParamSpec(type="string", required=True, positional=True,
                                     description="Interface class path"),
    },
    category="blueprints",
)
def cmd_modify_interface(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "action": args.action,
        "interface_class": args.interface_class,
    }
    print_json(run_tool("modify-interface", arguments))
