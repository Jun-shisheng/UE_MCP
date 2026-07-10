"""Widget tools — inspect Widget Blueprints and runtime UMG widgets."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "inspect-widget-blueprint",
    "Inspect a Widget Blueprint asset: widget tree hierarchy and bindings.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Widget Blueprint asset path"),
        "include_defaults": ParamSpec(type="boolean", description="Include default values"),
        "depth_limit": ParamSpec(type="integer", description="Max widget tree depth"),
        "no_bindings": ParamSpec(type="boolean", description="Exclude property bindings"),
    },
    category="widgets",
)
def cmd_inspect_widget_blueprint(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include_defaults:
        arguments["include_defaults"] = True
    if args.depth_limit is not None:
        arguments["depth_limit"] = args.depth_limit
    if args.no_bindings:
        arguments["include_bindings"] = False
    print_json(run_tool("inspect-widget-blueprint", arguments))


@register(
    "inspect-runtime-widgets",
    "Inspect the runtime UMG widget tree in PIE or game.",
    params={
        "filter": ParamSpec(type="string", description="Filter widgets by name"),
        "class_filter": ParamSpec(type="string", description="Filter by widget class"),
        "depth_limit": ParamSpec(type="integer", description="Max tree depth"),
        "include_slate": ParamSpec(type="boolean",
                                   description="Include underlying Slate widgets"),
        "pie_index": ParamSpec(type="integer", description="PIE instance index"),
        "no_geometry": ParamSpec(type="boolean", description="Exclude geometry data"),
        "no_properties": ParamSpec(type="boolean", description="Exclude property values"),
        "root_widget": ParamSpec(type="string", description="Root widget to start from"),
    },
    category="widgets",
)
def cmd_inspect_runtime_widgets(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.filter:
        arguments["filter"] = args.filter
    if args.class_filter:
        arguments["class_filter"] = args.class_filter
    if args.depth_limit is not None:
        arguments["depth_limit"] = args.depth_limit
    if args.include_slate:
        arguments["include_slate"] = True
    if args.pie_index is not None:
        arguments["pie_index"] = args.pie_index
    if args.no_geometry:
        arguments["include_geometry"] = False
    if args.no_properties:
        arguments["include_properties"] = False
    if args.root_widget:
        arguments["root_widget"] = args.root_widget
    print_json(run_tool("inspect-runtime-widgets", arguments))


@register(
    "add-widget",
    "Add a widget to a Widget Blueprint's widget tree.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Widget Blueprint asset path"),
        "widget_class": ParamSpec(type="string", required=True, positional=True,
                                  description="Widget class to add"),
        "widget_name": ParamSpec(type="string", required=True, positional=True,
                                 description="Name for the new widget"),
        "parent_widget": ParamSpec(type="string", description="Parent widget name"),
    },
    category="widgets",
)
def cmd_add_widget(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "widget_class": args.widget_class,
        "widget_name": args.widget_name,
    }
    if args.parent_widget:
        arguments["parent_widget"] = args.parent_widget
    print_json(run_tool("add-widget", arguments))
