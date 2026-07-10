"""Graph tools — add, remove, connect Blueprint graph nodes."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_int_list, parse_json_arg, parse_json_object_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "add-graph-node",
    "Add a node to a Blueprint graph by class name.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "node_class": ParamSpec(type="string", required=True, positional=True,
                                description="UE node class name or path"),
        "graph_name": ParamSpec(type="string", description="Target graph name"),
        "position": ParamSpec(type="array", description="[X, Y] node position"),
        "no_auto_position": ParamSpec(type="boolean", description="Disable automatic positioning"),
        "connect_to_node": ParamSpec(type="string", description="Node GUID to connect output to"),
        "connect_to_pin": ParamSpec(type="string", description="Pin name on the target node"),
        "properties": ParamSpec(type="object", description="JSON object of node properties"),
    },
    category="graph",
)
def cmd_add_graph_node(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_class": args.node_class,
    }
    if args.graph_name:
        arguments["graph_name"] = args.graph_name
    if args.position:
        arguments["position"] = parse_int_list(args.position)
    if args.no_auto_position:
        arguments["auto_position"] = False
    if args.connect_to_node:
        arguments["connect_to_node"] = args.connect_to_node
    if args.connect_to_pin:
        arguments["connect_to_pin"] = args.connect_to_pin
    if args.properties:
        arguments["properties"] = parse_json_arg(args.properties, "--properties")
    print_json(run_tool("add-graph-node", arguments))


@register(
    "remove-graph-node",
    "Remove a node from a Blueprint graph by ID.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "node_id": ParamSpec(type="string", required=True, positional=True,
                             description="Node GUID or name"),
    },
    category="graph",
)
def cmd_remove_graph_node(args: argparse.Namespace) -> None:
    print_json(run_tool("remove-graph-node", {
        "asset_path": args.asset_path,
        "node_id": args.node_id,
    }))


@register(
    "connect-graph-pins",
    "Connect two pins between nodes in a Blueprint graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "source_node": ParamSpec(type="string", required=True, positional=True,
                                 description="Source node GUID or name"),
        "source_pin": ParamSpec(type="string", required=True, positional=True,
                                description="Source pin name"),
        "target_node": ParamSpec(type="string", required=True, positional=True,
                                 description="Target node GUID or name"),
        "target_pin": ParamSpec(type="string", required=True, positional=True,
                                description="Target pin name"),
    },
    category="graph",
)
def cmd_connect_graph_pins(args: argparse.Namespace) -> None:
    print_json(run_tool("connect-graph-pins", {
        "asset_path": args.asset_path,
        "source_node": args.source_node,
        "source_pin": args.source_pin,
        "target_node": args.target_node,
        "target_pin": args.target_pin,
    }))


@register(
    "disconnect-graph-pin",
    "Disconnect a pin from a node in a Blueprint graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "node_id": ParamSpec(type="string", required=True, positional=True,
                             description="Node GUID or name"),
        "pin_name": ParamSpec(type="string", required=True, positional=True,
                              description="Pin name to disconnect"),
        "target_node": ParamSpec(type="string", description="Target node to disconnect from"),
        "target_pin": ParamSpec(type="string", description="Target pin to disconnect from"),
    },
    category="graph",
)
def cmd_disconnect_graph_pin(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_id": args.node_id,
        "pin_name": args.pin_name,
    }
    if args.target_node:
        arguments["target_node"] = args.target_node
    if args.target_pin:
        arguments["target_pin"] = args.target_pin
    print_json(run_tool("disconnect-graph-pin", arguments))


@register(
    "set-node-position",
    "Set positions for nodes in a Blueprint graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "positions": ParamSpec(type="array", required=True,
                               description="Array of {guid, x, y} position specs"),
        "graph_name": ParamSpec(type="string", description="Target graph name"),
    },
    category="graph",
)
def cmd_set_node_position(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "positions": parse_json_arg(args.positions, "--positions"),
    }
    if args.graph_name:
        arguments["graph_name"] = args.graph_name
    print_json(run_tool("set-node-position", arguments))


@register(
    "set-node-property",
    "Set properties on a Blueprint graph node.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "node_guid": ParamSpec(type="string", required=True, positional=True,
                               description="Node GUID"),
        "properties": ParamSpec(type="object", required=True,
                                description="JSON object of node properties to set"),
    },
    category="graph",
)
def cmd_set_node_property(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_guid": args.node_guid,
        "properties": parse_json_arg(args.properties, "--properties"),
    }
    print_json(run_tool("set-node-property", arguments))


@register(
    "insert-graph-node",
    "Insert a node between two connected pins in a Blueprint graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Blueprint asset path"),
        "node_class": ParamSpec(type="string", required=True, positional=True,
                                description="UE node class to insert"),
        "source_node": ParamSpec(type="string", required=True, positional=True,
                                 description="Upstream node GUID"),
        "source_pin": ParamSpec(type="string", required=True, positional=True,
                                description="Upstream pin name"),
        "target_node": ParamSpec(type="string", required=True, positional=True,
                                 description="Downstream node GUID"),
        "target_pin": ParamSpec(type="string", required=True, positional=True,
                                description="Downstream pin name"),
        "graph_name": ParamSpec(type="string", description="Target graph name"),
        "new_input_pin": ParamSpec(type="string", description="Input pin on the new node"),
        "new_output_pin": ParamSpec(type="string", description="Output pin on the new node"),
        "properties": ParamSpec(type="object", description="JSON object of node properties"),
    },
    category="graph",
)
def cmd_insert_graph_node(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_class": args.node_class,
        "source_node": args.source_node,
        "source_pin": args.source_pin,
        "target_node": args.target_node,
        "target_pin": args.target_pin,
    }
    if args.graph_name:
        arguments["graph_name"] = args.graph_name
    if args.new_input_pin:
        arguments["new_input_pin"] = args.new_input_pin
    if args.new_output_pin:
        arguments["new_output_pin"] = args.new_output_pin
    if args.properties:
        arguments["properties"] = parse_json_arg(args.properties, "--properties")
    print_json(run_tool("insert-graph-node", arguments))
