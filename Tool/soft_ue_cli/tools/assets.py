"""Asset tools — create, save, delete, query UE assets."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "create-asset",
    "Create a new asset in the Content Browser.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Package path, e.g. /Game/NewAsset"),
        "asset_class": ParamSpec(type="string", required=True, positional=True,
                                 description="UE asset class, e.g. Blueprint, DataTable"),
        "parent_class": ParamSpec(type="string", description="Parent class for Blueprint assets"),
        "skeleton": ParamSpec(type="string", description="Skeleton asset path (for AnimBlueprint)"),
        "row_struct": ParamSpec(type="string", description="Row struct path (for DataTable)"),
        "template": ParamSpec(type="string", description="Template asset path"),
    },
    category="assets",
)
def cmd_create_asset(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "asset_class": args.asset_class,
    }
    if args.parent_class:
        arguments["parent_class"] = args.parent_class
    if args.skeleton:
        arguments["skeleton"] = args.skeleton
    if args.row_struct:
        arguments["row_struct"] = args.row_struct
    if args.template:
        arguments["template_path"] = args.template
    print_json(run_tool("create-asset", arguments))


@register(
    "save-asset",
    "Save an asset to disk.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Package path"),
        "checkout": ParamSpec(type="boolean", description="Checkout from SCC before saving"),
    },
    category="assets",
)
def cmd_save_asset(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.checkout:
        arguments["checkout"] = True
    print_json(run_tool("save-asset", arguments))


@register(
    "delete-asset",
    "Delete an asset from the Content Browser.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Package path"),
    },
    category="assets",
)
def cmd_delete_asset(args: argparse.Namespace) -> None:
    print_json(run_tool("delete-asset", {"asset_path": args.asset_path}))


@register(
    "release-asset-lock",
    "Release the SCC lock on an asset without checking in.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Package path"),
    },
    category="assets",
)
def cmd_release_asset_lock(args: argparse.Namespace) -> None:
    print_json(run_tool("release-asset-lock", {"asset_path": args.asset_path}))


@register(
    "open-asset",
    "Open an asset in the UE editor.",
    params={
        "asset_path": ParamSpec(type="string", description="Package path to open"),
        "window_name": ParamSpec(type="string", description="Window name to focus"),
        "no_focus": ParamSpec(type="boolean", description="Don't bring editor window to front"),
    },
    category="assets",
)
def cmd_open_asset(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.asset_path:
        arguments["asset_path"] = args.asset_path
    if args.window_name:
        arguments["window_name"] = args.window_name
    if args.no_focus:
        arguments["bring_to_front"] = False
    print_json(run_tool("open-asset", arguments))


@register(
    "query-asset",
    "Query asset registry for assets matching filters.",
    params={
        "query": ParamSpec(type="string", description="Asset registry query string"),
        "asset_class": ParamSpec(type="string", description="Filter by asset class"),
        "path": ParamSpec(type="string", description="Filter by package path prefix"),
        "limit": ParamSpec(type="integer", description="Max results"),
        "asset_path": ParamSpec(type="string", description="Specific package path to inspect"),
        "depth": ParamSpec(type="integer", description="Property inspection depth"),
        "include_defaults": ParamSpec(type="boolean", description="Include default values"),
        "property_filter": ParamSpec(type="string", description="Filter properties by name"),
        "category_filter": ParamSpec(type="string", description="Filter properties by category"),
        "row_filter": ParamSpec(type="string", description="Filter DataTable rows by name"),
        "search": ParamSpec(type="string", description="Search asset names"),
    },
    category="assets",
)
def cmd_query_asset(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.query:
        arguments["query"] = args.query
    if args.asset_class:
        arguments["class"] = args.asset_class
    if args.path:
        arguments["path"] = args.path
    if args.limit is not None:
        arguments["limit"] = args.limit
    if args.asset_path:
        arguments["asset_path"] = args.asset_path
    if args.depth is not None:
        arguments["depth"] = args.depth
    if args.include_defaults:
        arguments["include_defaults"] = True
    if args.property_filter:
        arguments["property_filter"] = args.property_filter
    if args.category_filter:
        arguments["category_filter"] = args.category_filter
    if args.row_filter:
        arguments["row_filter"] = args.row_filter
    if args.search:
        arguments["search"] = args.search
    print_json(run_tool("query-asset", arguments))


@register(
    "query-enum",
    "Query the values of an Enum asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Enum asset path"),
    },
    category="assets",
)
def cmd_query_enum(args: argparse.Namespace) -> None:
    print_json(run_tool("query-enum", {"asset_path": args.asset_path}))


@register(
    "query-struct",
    "Query the fields of a Struct asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Struct asset path"),
    },
    category="assets",
)
def cmd_query_struct(args: argparse.Namespace) -> None:
    print_json(run_tool("query-struct", {"asset_path": args.asset_path}))


@register(
    "get-asset-diff",
    "Get the SCC diff of an asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Package path"),
        "scm_type": ParamSpec(type="string", description="SCM type override"),
        "base_revision": ParamSpec(type="string", description="Base revision to diff against"),
    },
    category="assets",
)
def cmd_get_asset_diff(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.scm_type:
        arguments["scm_type"] = args.scm_type
    if args.base_revision:
        arguments["base_revision"] = args.base_revision
    print_json(run_tool("get-asset-diff", arguments))


@register(
    "get-asset-preview",
    "Get a thumbnail/preview image of an asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="Package path"),
        "resolution": ParamSpec(type="integer", description="Image resolution in pixels"),
        "format": ParamSpec(type="string", description="Output format (png, jpg)"),
        "output": ParamSpec(type="string", description="Output file path"),
    },
    category="assets",
)
def cmd_get_asset_preview(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.resolution is not None:
        arguments["resolution"] = args.resolution
    if args.format:
        arguments["format"] = args.format
    if args.output:
        arguments["output"] = args.output
    print_json(run_tool("get-asset-preview", arguments))


@register(
    "add-datatable-row",
    "Add a row to a DataTable asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="DataTable asset path"),
        "row_name": ParamSpec(type="string", required=True, positional=True,
                              description="Name for the new row"),
        "row_data": ParamSpec(type="object", description="JSON object of row data"),
    },
    category="assets",
)
def cmd_add_datatable_row(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "row_name": args.row_name,
    }
    if args.row_data:
        arguments["row_data"] = parse_json_arg(args.row_data, "--row-data")
    print_json(run_tool("add-datatable-row", arguments))
