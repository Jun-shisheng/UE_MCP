"""CustomizableObject (Mutable) tools — graph inspection and editing.

These are all client-side tools: they modify the CO graph via bridge but use
their own argument marshalling (not generic bridge dispatch).
"""

from __future__ import annotations

import argparse

from ..cli.helpers import (
    parse_json_object_arg,
    parse_optional_int_list,
    print_json,
    run_tool,
)
from .registry import ParamSpec, register

# Node class lookup for parameter creation shorthand
_CO_PARAMETER_NODE_CLASSES: dict[str, str] = {
    "float": "CustomizableObjectNodeFloatParameter",
    "color": "CustomizableObjectNodeColorParameter",
    "enum": "CustomizableObjectNodeEnumParameter",
    "projector": "CustomizableObjectNodeProjectorParameter",
    "group-projector": "CustomizableObjectNodeGroupProjectorParameter",
    "texture": "CustomizableObjectNodeTextureParameter",
    "transform": "CustomizableObjectNodeTransformParameter",
    "mesh": "CustomizableObjectNodeMeshParameter",
}


def _co_add_node_arguments(
    args: argparse.Namespace, node_class: str, properties: dict | None = None
) -> dict:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_class": node_class,
    }
    if getattr(args, "graph_name", None):
        arguments["graph_name"] = args.graph_name
    position = parse_optional_int_list(getattr(args, "position", None))
    if position is not None:
        arguments["position"] = position
    if properties:
        arguments["properties"] = properties
    return arguments


# -- Inspection ---------------------------------------------------------------


@register(
    "inspect-customizable-object-graph",
    "Inspect the node graph of a CustomizableObject asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "include_node_properties": ParamSpec(type="boolean",
                                             description="Include per-node properties"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_inspect_customizable_object_graph(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include_node_properties:
        arguments["include_node_properties"] = True
    print_json(run_tool("inspect-customizable-object-graph", arguments))


@register(
    "inspect-mutable-parameters",
    "Inspect mutable parameters of a CustomizableObject.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_inspect_mutable_parameters(args: argparse.Namespace) -> None:
    print_json(run_tool("inspect-mutable-parameters",
                        {"asset_path": args.asset_path}))


@register(
    "inspect-mutable-diagnostics",
    "Run diagnostics on a CustomizableObject asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_inspect_mutable_diagnostics(args: argparse.Namespace) -> None:
    print_json(run_tool("inspect-mutable-diagnostics",
                        {"asset_path": args.asset_path}))


# -- Node editing -------------------------------------------------------------


@register(
    "add-co-node",
    "Add a generic node to a CustomizableObject graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "node_class": ParamSpec(type="string", required=True, positional=True,
                                description="Node class to add"),
        "graph_name": ParamSpec(type="string", description="Target graph name"),
        "position": ParamSpec(type="array", description="[X, Y] node position"),
        "properties": ParamSpec(type="object",
                                description="Reflected node properties"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_add_co_node(args: argparse.Namespace) -> None:
    properties = None
    raw_properties = getattr(args, "properties", None)
    if raw_properties:
        properties = parse_json_object_arg(raw_properties, "--properties")
    print_json(run_tool(
        "add-customizable-object-node",
        _co_add_node_arguments(args, args.node_class, properties),
    ))


@register(
    "add-co-parameter",
    "Add a parameter node to a CustomizableObject graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "name": ParamSpec(type="string", required=True, positional=True,
                          description="Parameter name"),
        "parameter_type": ParamSpec(type="string",
                                    enum=list(_CO_PARAMETER_NODE_CLASSES.keys()),
                                    description="Parameter type"),
        "node_class": ParamSpec(type="string",
                                description="Explicit node class override"),
        "graph_name": ParamSpec(type="string", description="Target graph name"),
        "position": ParamSpec(type="array", description="[X, Y] node position"),
        "properties": ParamSpec(type="object",
                                description="Additional reflected node properties"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_add_co_parameter(args: argparse.Namespace) -> None:
    properties: dict = {"ParameterName": args.name}
    raw_properties = getattr(args, "properties", None)
    if raw_properties:
        properties.update(parse_json_object_arg(raw_properties, "--properties"))
    parameter_type = getattr(args, "parameter_type", "float")
    node_class = (
        getattr(args, "node_class", None)
        or _CO_PARAMETER_NODE_CLASSES[parameter_type]
    )
    print_json(run_tool(
        "add-customizable-object-node",
        _co_add_node_arguments(args, node_class, properties),
    ))


@register(
    "add-co-mesh-option",
    "Add a skeletal mesh node option to a CustomizableObject graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "mesh": ParamSpec(type="string", required=True, positional=True,
                          description="SkeletalMesh asset path"),
        "mesh_property": ParamSpec(type="string", default="SkeletalMesh",
                                   description="Mesh property name on the node"),
        "node_class": ParamSpec(type="string",
                                description="Explicit node class override"),
        "graph_name": ParamSpec(type="string", description="Target graph name"),
        "position": ParamSpec(type="array", description="[X, Y] node position"),
        "properties": ParamSpec(type="object",
                                description="Additional reflected node properties"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_add_co_mesh_option(args: argparse.Namespace) -> None:
    mesh_property = getattr(args, "mesh_property", "SkeletalMesh")
    properties: dict = {mesh_property: args.mesh}
    raw_properties = getattr(args, "properties", None)
    if raw_properties:
        properties.update(parse_json_object_arg(raw_properties, "--properties"))
    node_class = getattr(args, "node_class",
                         "CustomizableObjectNodeSkeletalMesh")
    print_json(run_tool(
        "add-customizable-object-node",
        _co_add_node_arguments(args, node_class, properties),
    ))


@register(
    "set-co-base-mesh",
    "Set the base mesh on a CustomizableObject skeletal mesh node.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "node": ParamSpec(type="string", required=True, positional=True,
                          description="Node name or GUID"),
        "mesh": ParamSpec(type="string", required=True, positional=True,
                          description="SkeletalMesh asset path"),
        "mesh_property": ParamSpec(type="string", default="SkeletalMesh",
                                   description="Mesh property name on the node"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_set_co_base_mesh(args: argparse.Namespace) -> None:
    mesh_property = getattr(args, "mesh_property", "SkeletalMesh")
    print_json(run_tool("set-customizable-object-node-property", {
        "asset_path": args.asset_path,
        "node": args.node,
        "properties": {mesh_property: args.mesh},
    }))


@register(
    "add-co-group-child",
    "Add a child node to a group node in a CustomizableObject graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "child_node": ParamSpec(type="string", required=True, positional=True,
                                description="Child node name or GUID"),
        "group_node": ParamSpec(type="string", required=True, positional=True,
                                description="Group node name or GUID"),
        "group_pin": ParamSpec(type="string", default="Objects",
                               description="Group node pin name"),
        "child_pin": ParamSpec(type="string", default="Object",
                               description="Child node pin name"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_add_co_group_child(args: argparse.Namespace) -> None:
    group_pin = getattr(args, "group_pin", "Objects")
    child_pin = getattr(args, "child_pin", "Object")
    print_json(run_tool("connect-customizable-object-pins", {
        "asset_path": args.asset_path,
        "source_node": args.child_node,
        "source_pin": child_pin,
        "target_node": args.group_node,
        "target_pin": group_pin,
    }))


@register(
    "set-co-node-property",
    "Set reflected properties on a CustomizableObject graph node.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "node": ParamSpec(type="string", required=True, positional=True,
                          description="Node name or GUID"),
        "properties": ParamSpec(type="object", required=True,
                                description="Reflected node properties to set"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_set_co_node_property(args: argparse.Namespace) -> None:
    print_json(run_tool("set-customizable-object-node-property", {
        "asset_path": args.asset_path,
        "node": args.node,
        "properties": parse_json_object_arg(args.properties, "--properties"),
    }))


@register(
    "connect-co-pins",
    "Connect two pins in a CustomizableObject graph.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
        "source_node": ParamSpec(type="string", required=True, positional=True,
                                 description="Source node name or GUID"),
        "source_pin": ParamSpec(type="string", required=True, positional=True,
                                description="Source pin name"),
        "target_node": ParamSpec(type="string", required=True, positional=True,
                                 description="Target node name or GUID"),
        "target_pin": ParamSpec(type="string", required=True, positional=True,
                                description="Target pin name"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_connect_co_pins(args: argparse.Namespace) -> None:
    print_json(run_tool("connect-customizable-object-pins", {
        "asset_path": args.asset_path,
        "source_node": args.source_node,
        "source_pin": args.source_pin,
        "target_node": args.target_node,
        "target_pin": args.target_pin,
    }))


@register(
    "compile-co",
    "Compile a CustomizableObject asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="CustomizableObject asset path"),
    },
    run_mode="local",
    category="customizable_object",
)
def cmd_compile_co(args: argparse.Namespace) -> None:
    print_json(run_tool("compile-customizable-object",
                        {"asset_path": args.asset_path}))
