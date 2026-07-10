"""soft-ue-cli entry point."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from .bridge.client import call_tool, health_check
from .bridge.discovery import get_server_url
from .cli.helpers import fix_msys_asset_path, print_json, run_tool, emit_structured_error


def _fix_msys_asset_path(path: str) -> str:
    """Reverse MSYS/Git Bash path mangling for UE asset paths.

    Git Bash on Windows converts /Game/Foo to C:/Program Files/Git/Game/Foo.
    Detect and reverse this for common UE mount points.
    """
    if not path or "/" not in path:
        return path
    # Known UE asset mount points that MSYS will mangle
    mount_points = ("/Game/", "/Engine/", "/Script/", "/Temp/", "/Niagara/", "/Paper2D/")
    for mp in mount_points:
        # MSYS converts /Game/ → C:/Program Files/Git/Game/ (or similar Git install path)
        idx = path.find(mp[1:])  # Find "Game/" anywhere in the mangled path
        if idx > 0 and path[0] != "/":
            return mp + path[idx + len(mp) - 1:]
    return path


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _run_tool(tool_name: str, arguments: dict) -> dict:
    """Call a bridge tool, handle errors with nudge hints.

    On error: prints to stderr, appends bug nudge for unexpected errors, exits.
    """
    from .bridge.errors import BridgeError, ErrorKind, format_bug_nudge

    try:
        result = call_tool(tool_name, arguments)
    except BridgeError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        if exc.kind == ErrorKind.UNEXPECTED:
            print(format_bug_nudge(exc.tool_name, exc.message), file=sys.stderr)
        sys.exit(1)

    return result


def _parse_vector(csv: str) -> list[float]:
    """Parse a comma-separated string like '1.0,2.0,3.0' into a list of floats."""
    try:
        return [float(x) for x in csv.split(",")]
    except ValueError:
        print(f"error: expected comma-separated numbers, got '{csv}'", file=sys.stderr)
        sys.exit(1)


def _parse_int_list(csv: str) -> list[int]:
    """Parse a comma-separated string like '0,0,1920,1080' into a list of ints."""
    try:
        return [int(x) for x in csv.split(",")]
    except ValueError:
        print(f"error: expected comma-separated integers, got '{csv}'", file=sys.stderr)
        sys.exit(1)


def _parse_json_arg(value: str, flag: str) -> object:
    """Parse a JSON string, printing an error and exiting on failure."""
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        print(f"error: {flag} must be valid JSON", file=sys.stderr)
        sys.exit(1)


def _parse_json_object_arg(value: object, flag: str) -> dict:
    """Parse a JSON object argument from CLI text or MCP-native dict input."""
    if isinstance(value, dict):
        return value

    parsed = _parse_json_arg(str(value), flag)
    if not isinstance(parsed, dict):
        print(f"error: {flag} must be a JSON object", file=sys.stderr)
        sys.exit(1)
    return parsed


def _parse_optional_int_list(value: object | None) -> list[int] | None:
    """Parse an optional integer list from CLI CSV text or MCP-native list input."""
    if value is None:
        return None
    if isinstance(value, list):
        try:
            return [int(item) for item in value]
        except (TypeError, ValueError):
            print(f"error: expected integer list, got '{value}'", file=sys.stderr)
            sys.exit(1)
    return _parse_int_list(str(value))


def _emit_structured_error(code: str, message: str, **extra: object) -> None:
    payload = {"success": False, "code": code, "error": message}
    payload.update(extra)
    _print_json(payload)
    sys.exit(1)


def _query_pie_state() -> dict | None:
    from .bridge.errors import BridgeError

    try:
        return call_tool("pie-session", {"action": "get-state"})
    except BridgeError:
        return None


def _ensure_pie_running(
    *,
    auto_start: bool,
    map_path: str | None = None,
    timeout: float | None = None,
    command_name: str,
) -> None:
    state = _query_pie_state()
    if state and state.get("state") in {"running", "starting"}:
        return

    if not auto_start:
        _emit_structured_error(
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


# -- Command handlers ----------------------------------------------------------


def cmd_status(args: argparse.Namespace) -> None:
    _print_json(health_check())


def cmd_spawn_actor(args: argparse.Namespace) -> None:
    arguments: dict = {"actor_class": args.actor_class}
    if args.location:
        arguments["location"] = _parse_vector(args.location)
    if args.rotation:
        arguments["rotation"] = _parse_vector(args.rotation)
    if args.label:
        arguments["label"] = args.label
    if args.world:
        arguments["world"] = args.world
    _print_json(_run_tool("spawn-actor", arguments))


def cmd_set_viewport_camera(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.preset:
        arguments["preset"] = args.preset
    if args.location:
        arguments["location"] = _parse_vector(args.location)
    if args.rotation:
        arguments["rotation"] = _parse_vector(args.rotation)
    if args.ortho_width is not None:
        arguments["ortho_width"] = args.ortho_width
    _print_json(_run_tool("set-viewport-camera", arguments))


def cmd_batch_spawn_actors(args: argparse.Namespace) -> None:
    arguments: dict = {"actors": _parse_json_arg(args.actors, "--actors")}
    _print_json(_run_tool("batch-spawn-actors", arguments))


def cmd_batch_modify_actors(args: argparse.Namespace) -> None:
    arguments: dict = {"modifications": _parse_json_arg(args.modifications, "--modifications")}
    _print_json(_run_tool("batch-modify-actors", arguments))


def cmd_batch_delete_actors(args: argparse.Namespace) -> None:
    arguments: dict = {"actors": _parse_json_arg(args.actors, "--actors")}
    _print_json(_run_tool("batch-delete-actors", arguments))


def cmd_batch_call(args: argparse.Namespace) -> None:
    if args.calls_file:
        try:
            with open(args.calls_file, "r", encoding="utf-8") as handle:
                calls = json.load(handle)
        except FileNotFoundError:
            print(f"error: file not found: {args.calls_file}", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError:
            print("error: --calls-file must contain valid JSON", file=sys.stderr)
            sys.exit(1)
    elif args.calls:
        calls = _parse_json_arg(args.calls, "--calls")
    else:
        print("error: --calls or --calls-file required", file=sys.stderr)
        sys.exit(1)

    if not isinstance(calls, list):
        print("error: calls must be a JSON array", file=sys.stderr)
        sys.exit(1)

    arguments: dict = {"calls": calls}
    if args.continue_on_error:
        arguments["continue_on_error"] = True
    _print_json(_run_tool("batch-call", arguments))


def cmd_query_level(args: argparse.Namespace) -> None:
    arguments: dict = {"limit": args.limit}
    if args.actor_name:
        arguments["actor_name"] = args.actor_name
    if args.class_filter:
        arguments["class_filter"] = args.class_filter
    if args.search:
        arguments["search"] = args.search
    if args.tag:
        arguments["tag_filter"] = args.tag
    if args.components:
        arguments["include_components"] = True
    if args.include_properties or args.property_filter:
        arguments["include_properties"] = True
    if args.property_filter:
        arguments["property_filter"] = args.property_filter
    if args.include_foliage:
        arguments["include_foliage"] = True
    if args.include_grass:
        arguments["include_grass"] = True
    _print_json(_run_tool("query-level", arguments))


def cmd_call_function(args: argparse.Namespace) -> None:
    if not args.function_name:
        print("error: function name is required", file=sys.stderr)
        sys.exit(1)
    if not args.actor_name and not args.class_path:
        print("error: provide an actor target or --class-path", file=sys.stderr)
        sys.exit(1)

    arguments: dict = {"function_name": args.function_name}
    if args.actor_name:
        arguments["actor_name"] = args.actor_name
    if args.class_path:
        arguments["class_path"] = args.class_path
    if args.args:
        arguments["args"] = _parse_json_arg(args.args, "--args")
    if args.spawn_transient:
        arguments["spawn_transient"] = True
    if args.use_cdo:
        arguments["use_cdo"] = True
    if args.seed is not None:
        arguments["seed"] = args.seed
    if args.world:
        arguments["world"] = args.world
    if args.batch_json:
        try:
            with open(args.batch_json, "r", encoding="utf-8") as handle:
                arguments["batch"] = json.load(handle)
        except FileNotFoundError:
            print(f"error: file not found: {args.batch_json}", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError:
            print("error: --batch-json must contain valid JSON", file=sys.stderr)
            sys.exit(1)

    result = _run_tool("call-function", arguments)
    if args.output:
        Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    _print_json(result)


def cmd_set_property(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "set-property",
            {
                "actor_name": args.actor_name,
                "property_name": args.property_name,
                "value": args.value,
            },
        )
    )


def cmd_get_property(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "get-property",
            {
                "actor_name": args.actor_name,
                "property_name": args.property_name,
            },
        )
    )


def cmd_get_logs(args: argparse.Namespace) -> None:
    arguments: dict = {"lines": args.lines}
    filter_text = args.contains or args.filter
    if filter_text:
        arguments["filter"] = filter_text
    if args.category:
        arguments["category"] = args.category
    if args.since:
        arguments["since"] = args.since

    if not args.tail_follow:
        result = _run_tool("get-logs", arguments)
        if args.raw:
            for line in result.get("lines", []):
                print(line)
        else:
            _print_json(result)
        return

    # tail-follow starts from "now" if no cursor/timestamp is provided explicitly
    if not args.since:
        snapshot = _run_tool("get-logs", {"lines": 0})
        arguments["since"] = snapshot.get("next_cursor") or snapshot.get("last_timestamp") or ""

    try:
        while True:
            result = _run_tool("get-logs", arguments)
            if args.raw:
                for line in result.get("lines", []):
                    print(line)
            else:
                _print_json(result)
            next_cursor = result.get("next_cursor")
            if next_cursor:
                arguments["since"] = str(next_cursor)
            time.sleep(args.poll_interval)
    except KeyboardInterrupt:
        return


def cmd_get_console_var(args: argparse.Namespace) -> None:
    _print_json(_run_tool("get-console-var", {"name": args.name}))


def cmd_set_console_var(args: argparse.Namespace) -> None:
    _print_json(_run_tool("set-console-var", {"name": args.name, "value": args.value}))


# -- Editor tool handlers ------------------------------------------------------


def cmd_class_hierarchy(args: argparse.Namespace) -> None:
    arguments: dict = {"class_name": args.class_name}
    if args.direction:
        arguments["direction"] = args.direction
    if args.depth is not None:
        arguments["depth"] = args.depth
    if args.no_blueprints:
        arguments["include_blueprints"] = False
    _print_json(_run_tool("get-class-hierarchy", arguments))


def cmd_validate_class_path(args: argparse.Namespace) -> None:
    arguments: dict = {"class_path": args.class_path}
    if args.parent_depth is not None:
        arguments["parent_depth"] = args.parent_depth
    _print_json(_run_tool("validate-class-path", arguments))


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
    _print_json(_run_tool("query-asset", arguments))


def cmd_query_enum(args: argparse.Namespace) -> None:
    _print_json(_run_tool("query-enum", {"asset_path": args.asset_path}))


def cmd_query_struct(args: argparse.Namespace) -> None:
    _print_json(_run_tool("query-struct", {"asset_path": args.asset_path}))


def cmd_delete_asset(args: argparse.Namespace) -> None:
    _print_json(_run_tool("delete-asset", {"asset_path": args.asset_path}))


def cmd_release_asset_lock(args: argparse.Namespace) -> None:
    _print_json(_run_tool("release-asset-lock", {"asset_path": args.asset_path}))


def cmd_inspect_customizable_object_graph(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include_node_properties:
        arguments["include_node_properties"] = True
    _print_json(_run_tool("inspect-customizable-object-graph", arguments))


def cmd_inspect_mutable_parameters(args: argparse.Namespace) -> None:
    _print_json(_run_tool("inspect-mutable-parameters", {"asset_path": args.asset_path}))


def cmd_inspect_mutable_diagnostics(args: argparse.Namespace) -> None:
    _print_json(_run_tool("inspect-mutable-diagnostics", {"asset_path": args.asset_path}))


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


def _co_add_node_arguments(args: argparse.Namespace, node_class: str, properties: dict | None = None) -> dict:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_class": node_class,
    }
    if getattr(args, "graph_name", None):
        arguments["graph_name"] = args.graph_name
    position = _parse_optional_int_list(getattr(args, "position", None))
    if position is not None:
        arguments["position"] = position
    if properties:
        arguments["properties"] = properties
    return arguments


def cmd_add_co_node(args: argparse.Namespace) -> None:
    properties = None
    raw_properties = getattr(args, "properties", None)
    if raw_properties:
        properties = _parse_json_object_arg(raw_properties, "--properties")
    _print_json(_run_tool("add-customizable-object-node", _co_add_node_arguments(args, args.node_class, properties)))


def cmd_add_co_parameter(args: argparse.Namespace) -> None:
    properties: dict = {"ParameterName": args.name}
    raw_properties = getattr(args, "properties", None)
    if raw_properties:
        properties.update(_parse_json_object_arg(raw_properties, "--properties"))
    parameter_type = getattr(args, "parameter_type", "float")
    node_class = getattr(args, "node_class", None) or _CO_PARAMETER_NODE_CLASSES[parameter_type]
    _print_json(_run_tool("add-customizable-object-node", _co_add_node_arguments(args, node_class, properties)))


def cmd_add_co_mesh_option(args: argparse.Namespace) -> None:
    mesh_property = getattr(args, "mesh_property", "SkeletalMesh")
    properties: dict = {mesh_property: args.mesh}
    raw_properties = getattr(args, "properties", None)
    if raw_properties:
        properties.update(_parse_json_object_arg(raw_properties, "--properties"))
    node_class = getattr(args, "node_class", "CustomizableObjectNodeSkeletalMesh")
    _print_json(_run_tool("add-customizable-object-node", _co_add_node_arguments(args, node_class, properties)))


def cmd_set_co_base_mesh(args: argparse.Namespace) -> None:
    mesh_property = getattr(args, "mesh_property", "SkeletalMesh")
    _print_json(
        _run_tool(
            "set-customizable-object-node-property",
            {
                "asset_path": args.asset_path,
                "node": args.node,
                "properties": {mesh_property: args.mesh},
            },
        )
    )


def cmd_add_co_group_child(args: argparse.Namespace) -> None:
    group_pin = getattr(args, "group_pin", "Objects")
    child_pin = getattr(args, "child_pin", "Object")
    _print_json(
        _run_tool(
            "connect-customizable-object-pins",
            {
                "asset_path": args.asset_path,
                "source_node": args.child_node,
                "source_pin": child_pin,
                "target_node": args.group_node,
                "target_pin": group_pin,
            },
        )
    )


def cmd_set_co_node_property(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "set-customizable-object-node-property",
            {
                "asset_path": args.asset_path,
                "node": args.node,
                "properties": _parse_json_object_arg(args.properties, "--properties"),
            },
        )
    )


def cmd_connect_co_pins(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "connect-customizable-object-pins",
            {
                "asset_path": args.asset_path,
                "source_node": args.source_node,
                "source_pin": args.source_pin,
                "target_node": args.target_node,
                "target_pin": args.target_pin,
            },
        )
    )


def cmd_compile_co(args: argparse.Namespace) -> None:
    _print_json(_run_tool("compile-customizable-object", {"asset_path": args.asset_path}))


def cmd_get_asset_diff(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.scm_type:
        arguments["scm_type"] = args.scm_type
    if args.base_revision:
        arguments["base_revision"] = args.base_revision
    _print_json(_run_tool("get-asset-diff", arguments))


def cmd_get_asset_preview(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.resolution is not None:
        arguments["resolution"] = args.resolution
    if args.format:
        arguments["format"] = args.format
    if args.output:
        arguments["output"] = args.output
    _print_json(_run_tool("get-asset-preview", arguments))


def cmd_open_asset(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.asset_path:
        arguments["asset_path"] = args.asset_path
    if args.window_name:
        arguments["window_name"] = args.window_name
    if args.no_focus:
        arguments["bring_to_front"] = False
    _print_json(_run_tool("open-asset", arguments))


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
    _print_json(_run_tool("query-blueprint", arguments))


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
    if args.include_anim_props:
        arguments["include_anim_node_properties"] = True
    _print_json(_run_tool("query-blueprint-graph", arguments))


def cmd_inspect_uasset(args: argparse.Namespace) -> None:
    from .offline.uasset import UAssetError, inspect_uasset

    sections_arg = getattr(args, "sections", "summary")
    sections = [part.strip() for part in sections_arg.split(",") if part.strip()]

    try:
        result = inspect_uasset(args.file_path, sections=sections)
    except (FileNotFoundError, UAssetError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.format == "table":
        _print_inspect_table(result)
        return

    _print_json(result)


def cmd_diff_uasset(args: argparse.Namespace) -> None:
    from .offline.uasset import UAssetError, diff_uasset

    sections_arg = getattr(args, "sections", "summary")
    sections = [part.strip() for part in sections_arg.split(",") if part.strip()]

    try:
        result = diff_uasset(args.left_file, args.right_file, sections=sections)
    except (FileNotFoundError, UAssetError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.format == "table":
        _print_uasset_diff_table(result)
        return

    _print_json(result)


def _print_inspect_table(data: dict) -> None:
    print(f"Asset: {data.get('name', 'Unknown')}")
    print(f"  File:      {data.get('file', '')}")
    print(f"  UE:        {data.get('ue_version', '?')}")
    print(f"  Class:     {data.get('asset_class', '?')}")
    print(f"  Parent:    {data.get('parent_class', '?')}")
    print(f"  Type:      {data.get('blueprint_type', '?')}")
    if data.get("is_external_actor"):
        print(f"  Label:     {data.get('actor_label', '') or data.get('name', 'Unknown')}")
        print(f"  GUID:      {data.get('actor_guid', '')}")
        print(f"  ClassPath: {data.get('actor_class_path', '')}")
        print(f"  Outer:     {data.get('actor_outer_path', '')}")
        print(f"  Folder:    {data.get('actor_folder_path', '')}")
        print(f"  Grid:      {data.get('actor_runtime_grid', '')}")
        print(f"  Spatial:   {data.get('actor_spatially_loaded', '')}")
        if data.get("actor_tags"):
            print(f"  Tags:      {', '.join(data.get('actor_tags', []))}")
        if data.get("actor_data_layers"):
            print(f"  Layers:    {', '.join(data.get('actor_data_layers', []))}")

    for section in ("properties", "variables", "functions", "components"):
        if section not in data:
            continue
        payload = data[section]
        print(f"\n  {section.title()} ({payload.get('count', 0)}) [fidelity: {payload.get('fidelity', '?')}]")
        for item in payload.get("items", []):
            extra = item.get("type", item.get("class", ""))
            line = f"    - {item.get('name', '?')}"
            if extra:
                line += f" ({extra})"
            if section == "properties" and "value" in item:
                line += f": {item.get('value')}"
            print(line)

    if "events" in data:
        payload = data["events"]
        total = payload.get("event_count", 0) + payload.get("custom_event_count", 0)
        print(f"\n  Events ({total}) [fidelity: {payload.get('fidelity', '?')}]")
        for item in payload.get("events", []):
            print(f"    - {item.get('name', '?')}")
        for item in payload.get("custom_events", []):
            print(f"    - {item.get('name', '?')} (custom)")


def _print_uasset_diff_table(data: dict) -> None:
    print(f"Left:  {data.get('left_file', '')}")
    print(f"Right: {data.get('right_file', '')}")
    print(f"Has changes: {data.get('has_changes', False)}")
    print(f"Total changes: {data.get('total_changes', 0)}")

    changes = data.get("changes", {})
    if "summary" in changes:
        summary = changes["summary"]
        print(f"\n  Summary ({summary.get('change_count', 0)})")
        for field, payload in summary.get("modified", {}).items():
            print(f"    - {field}: {payload.get('old')} -> {payload.get('new')}")

    for section in ("properties", "variables", "functions", "components"):
        if section not in changes:
            continue
        payload = changes[section]
        print(f"\n  {section.title()} ({payload.get('change_count', 0)})")
        for item in payload.get("added", []):
            print(f"    + {item.get('name', '?')}")
        for item in payload.get("removed", []):
            print(f"    - {item.get('name', '?')}")
        for item in payload.get("modified", []):
            print(f"    ~ {item.get('name', '?')}")

    if "events" in changes:
        payload = changes["events"]
        print(f"\n  Events ({payload.get('change_count', 0)})")
        for item in payload.get("added", []):
            print(f"    + {item.get('name', '?')}")
        for item in payload.get("removed", []):
            print(f"    - {item.get('name', '?')}")
        for item in payload.get("added_custom", []):
            print(f"    + {item.get('name', '?')} (custom)")
        for item in payload.get("removed_custom", []):
            print(f"    - {item.get('name', '?')} (custom)")


def cmd_build_and_relaunch(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.config:
        arguments["build_config"] = args.config
    if args.skip_relaunch:
        arguments["skip_relaunch"] = True
    result = _run_tool("build-and-relaunch", arguments)

    if not args.wait:
        _print_json(result)
        return

    _wait_for_build_and_relaunch(result, skip_relaunch=args.skip_relaunch)


def _wait_for_build_and_relaunch(
    initiation_result: dict,
    *,
    skip_relaunch: bool,
    poll_interval: float = 3.0,
    build_timeout: float = 600.0,
    relaunch_timeout: float = 120.0,
) -> None:
    """Poll for build completion and (optionally) editor relaunch."""
    import json as _json
    import time
    from pathlib import Path

    from .bridge.client import health_check

    status_path = Path(initiation_result.get("build_status_path", ""))
    log_path = Path(initiation_result.get("build_log_path", ""))

    if not status_path.name:
        # Fallback: old plugin without status file support
        _print_json(initiation_result)
        return

    project = initiation_result.get("project", "")
    print(f"Build initiated for {project}. Waiting for completion...", file=sys.stderr)

    # --- Phase 1: wait for build to finish (status file appears) ---
    start = time.monotonic()
    build_status: dict = {}
    while time.monotonic() - start < build_timeout:
        time.sleep(poll_interval)
        if status_path.exists():
            try:
                build_status = _json.loads(status_path.read_text().strip())
            except (_json.JSONDecodeError, OSError):
                continue
            break
    else:
        print(
            f"error: build did not finish within {build_timeout:.0f}s",
            file=sys.stderr,
        )
        sys.exit(1)

    build_elapsed = time.monotonic() - start
    build_success = build_status.get("success", False)

    if not build_success:
        # Read compiler output from log
        errors = ""
        if log_path.exists():
            try:
                errors = log_path.read_text(errors="replace")
            except OSError:
                pass
        result: dict = {
            "success": False,
            "status": "build_failed",
            "exit_code": build_status.get("exit_code", 1),
            "build_time_seconds": round(build_elapsed, 1),
            "message": "Build failed. See build_output for compiler errors.",
        }
        if errors:
            result["build_output"] = errors
        _print_json(result)
        sys.exit(1)

    print(
        f"Build succeeded in {build_elapsed:.0f}s.",
        file=sys.stderr,
    )

    if skip_relaunch:
        _print_json({
            "success": True,
            "status": "build_succeeded",
            "build_time_seconds": round(build_elapsed, 1),
            "message": "Build completed successfully (editor not relaunched).",
        })
        return

    # --- Phase 2: wait for editor to come back (bridge health) ---
    print("Waiting for editor to relaunch...", file=sys.stderr)
    relaunch_start = time.monotonic()
    while time.monotonic() - relaunch_start < relaunch_timeout:
        time.sleep(poll_interval)
        hc = health_check()
        if "error" not in hc and hc.get("running"):
            total = time.monotonic() - start
            _print_json({
                "success": True,
                "status": "ready",
                "build_time_seconds": round(build_elapsed, 1),
                "total_time_seconds": round(total, 1),
                "message": f"Build succeeded and editor is ready ({total:.0f}s total).",
            })
            return

    total = time.monotonic() - start
    _print_json({
        "success": True,
        "status": "build_succeeded_relaunch_pending",
        "build_time_seconds": round(build_elapsed, 1),
        "total_time_seconds": round(total, 1),
        "message": f"Build succeeded but editor did not respond within {relaunch_timeout:.0f}s. It may still be loading.",
    })


def cmd_trigger_live_coding(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if not args.no_wait:
        arguments["wait_for_completion"] = True
    if args.allow_header_changes:
        arguments["allow_header_changes"] = True
    _print_json(_run_tool("trigger-live-coding", arguments))


def cmd_capture_screenshot(args: argparse.Namespace) -> None:
    arguments: dict = {"mode": args.mode}
    if args.window_name:
        arguments["window_name"] = args.window_name
    if args.region:
        arguments["region"] = _parse_int_list(args.region)
    if args.format:
        arguments["format"] = args.format
    if args.output:
        arguments["output"] = args.output
    _print_json(_run_tool("capture-screenshot", arguments))


def cmd_capture_viewport(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.source:
        arguments["source"] = args.source
    if args.format:
        arguments["format"] = args.format
    if args.output:
        arguments["output"] = args.output
    _print_json(_run_tool("capture-viewport", arguments))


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
    _print_json(_run_tool("query-material", arguments))


def cmd_query_mpc(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.action:
        arguments["action"] = args.action
    if args.parameter_name:
        arguments["parameter_name"] = args.parameter_name
    if args.value is not None:
        val = args.value.strip()
        if val.startswith("["):
            arguments["value"] = _parse_json_arg(val, "--value")
        else:
            try:
                arguments["value"] = float(val)
            except ValueError:
                print(f"error: expected a number or JSON array, got '{val}'", file=sys.stderr)
                sys.exit(1)
    if args.world:
        arguments["world"] = args.world
    _print_json(_run_tool("query-mpc", arguments))


def cmd_exec_console_command(args: argparse.Namespace) -> None:
    if args.world == "pie":
        _ensure_pie_running(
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
    _print_json(_run_tool("exec-console-command", arguments))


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
        arguments["expected"] = _parse_json_arg(args.expected, "--expected")
    if args.wait_timeout is not None:
        arguments["wait_timeout"] = args.wait_timeout
    _print_json(_run_tool("pie-session", arguments))


def cmd_inspect_pawn_possession(args: argparse.Namespace) -> None:
    if args.world == "pie":
        _ensure_pie_running(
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
    _print_json(_run_tool("inspect-pawn-possession", arguments))


def cmd_pie_tick(args: argparse.Namespace) -> None:
    arguments: dict = {"frames": args.frames}
    if args.delta is not None:
        arguments["delta"] = args.delta
    if args.no_auto_start:
        arguments["auto_start"] = False
    if args.map:
        arguments["map"] = args.map
    _print_json(_run_tool("pie-tick", arguments))


def cmd_inspect_anim_instance(args: argparse.Namespace) -> None:
    arguments: dict = {"actor_tag": args.actor_tag}
    if args.mesh_component:
        arguments["mesh_component"] = args.mesh_component
    if args.include:
        arguments["include"] = [part for part in args.include.split(",") if part]
    if args.blend_weights:
        arguments["blend_weights"] = [part for part in args.blend_weights.split(",") if part]
    _print_json(_run_tool("inspect-anim-instance", arguments))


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
        arguments["target"] = _parse_vector(args.target)
    if args.target_actor:
        arguments["target_actor"] = args.target_actor
    _print_json(_run_tool("trigger-input", arguments))


def cmd_insights_capture(args: argparse.Namespace) -> None:
    arguments: dict = {"action": args.action}
    if args.channels:
        arguments["channels"] = args.channels.split(",")
    if args.output_file:
        arguments["output_file"] = args.output_file
    _print_json(_run_tool("insights-capture", arguments))


def cmd_insights_list_traces(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.directory:
        arguments["directory"] = args.directory
    _print_json(_run_tool("insights-list-traces", arguments))


def cmd_insights_analyze(args: argparse.Namespace) -> None:
    arguments: dict = {"trace_file": args.trace_file}
    if args.analysis_type:
        arguments["analysis_type"] = args.analysis_type
    _print_json(_run_tool("insights-analyze", arguments))


def cmd_project_info(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.section:
        arguments["section"] = args.section
    _print_json(_run_tool("get-project-info", arguments))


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
    _print_json(_run_tool("find-references", arguments))


_SCRIPTS_DIR = Path.home() / ".soft-ue-bridge" / "scripts"

_VALID_SCRIPT_NAME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


def _ensure_scripts_dir() -> Path:
    """Return the scripts directory, creating it if needed."""
    _SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    return _SCRIPTS_DIR


def _validate_script_name(name: str) -> None:
    """Exit with error if name is empty or contains characters that could cause path traversal."""
    if not name or not all(c in _VALID_SCRIPT_NAME_CHARS for c in name):
        print(
            "error: script name must contain only letters, digits, hyphens, and underscores",
            file=sys.stderr,
        )
        sys.exit(1)


def cmd_run_python_script(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.name:
        _validate_script_name(args.name)
        dest = _ensure_scripts_dir() / f"{args.name}.py"
        if not dest.exists():
            print(f"error: script '{args.name}' not found", file=sys.stderr)
            sys.exit(1)
        arguments["script_path"] = str(dest.resolve())
    else:
        if args.script:
            arguments["script"] = args.script
        if args.script_path:
            script_path = Path(args.script_path).expanduser().resolve()
            if not script_path.exists():
                print(f"error: file not found: {args.script_path}", file=sys.stderr)
                sys.exit(1)
            arguments["script_path"] = str(script_path)
        if not arguments:
            print("error: provide --name, --script, or --script-path", file=sys.stderr)
            sys.exit(1)
    if args.python_paths:
        arguments["python_paths"] = args.python_paths
    if args.world:
        if args.world == "pie":
            _ensure_pie_running(
                auto_start=args.auto_start_pie,
                map_path=args.map,
                timeout=args.pie_timeout,
                command_name="run-python-script",
            )
        arguments["world"] = args.world
    if args.arguments:
        arguments["arguments"] = _parse_json_arg(args.arguments, "--arguments")
    _print_json(_run_tool("run-python-script", arguments))


def cmd_request_gameplay_tag(args: argparse.Namespace) -> None:
    _print_json(_run_tool("request-gameplay-tag", {"tag_name": args.tag_name}))


def cmd_reload_gameplay_tags(args: argparse.Namespace) -> None:
    _print_json(_run_tool("reload-gameplay-tags", {}))


def cmd_save_script(args: argparse.Namespace) -> None:
    if not args.script and not args.script_path:
        print("error: provide --script or --script-path", file=sys.stderr)
        sys.exit(1)
    if args.script and args.script_path:
        print("error: use --script or --script-path, not both", file=sys.stderr)
        sys.exit(1)
    _validate_script_name(args.name)
    if args.script:
        content = args.script
    else:
        src = Path(args.script_path)
        if not src.exists():
            print(f"error: file not found: {args.script_path}", file=sys.stderr)
            sys.exit(1)
        content = src.read_text(encoding="utf-8")
    dest = _ensure_scripts_dir() / f"{args.name}.py"
    dest.write_text(content, encoding="utf-8")
    _print_json({"status": "ok", "name": args.name, "path": str(dest)})


def cmd_list_scripts(args: argparse.Namespace) -> None:
    scripts = []
    if _SCRIPTS_DIR.exists():
        for f in sorted(_SCRIPTS_DIR.glob("*.py")):
            stat = f.stat()
            scripts.append(
                {
                    "name": f.stem,
                    "path": str(f),
                    "size": stat.st_size,
                    "modified": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime)),
                }
            )
    _print_json({"scripts": scripts, "count": len(scripts)})


def cmd_delete_script(args: argparse.Namespace) -> None:
    _validate_script_name(args.name)
    dest = _SCRIPTS_DIR / f"{args.name}.py"
    if not dest.exists():
        print(f"error: script '{args.name}' not found", file=sys.stderr)
        sys.exit(1)
    dest.unlink()
    _print_json({"status": "ok", "name": args.name})


def cmd_query_statetree(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include:
        arguments["include"] = args.include
    if args.no_detail:
        arguments["detailed"] = False
    _print_json(_run_tool("query-statetree", arguments))


def cmd_add_statetree_state(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "state_name": args.state_name,
    }
    if args.state_type:
        arguments["state_type"] = args.state_type
    if args.parent_state:
        arguments["parent_state"] = args.parent_state
    if args.selection_behavior:
        arguments["selection_behavior"] = args.selection_behavior
    _print_json(_run_tool("add-statetree-state", arguments))


def cmd_add_statetree_task(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "state_name": args.state_name,
        "task_class": args.task_class,
    }
    if args.task_name:
        arguments["task_name"] = args.task_name
    _print_json(_run_tool("add-statetree-task", arguments))


def cmd_add_statetree_transition(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "source_state": args.source_state,
        "target_state": args.target_state,
    }
    if args.trigger:
        arguments["trigger"] = args.trigger
    if args.priority is not None:
        arguments["priority"] = args.priority
    _print_json(_run_tool("add-statetree-transition", arguments))


def cmd_remove_statetree_state(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "remove-statetree-state",
            {
                "asset_path": args.asset_path,
                "state_name": args.state_name,
            },
        )
    )


def cmd_inspect_widget_blueprint(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include_defaults:
        arguments["include_defaults"] = True
    if args.depth_limit is not None:
        arguments["depth_limit"] = args.depth_limit
    if args.no_bindings:
        arguments["include_bindings"] = False
    _print_json(_run_tool("inspect-widget-blueprint", arguments))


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
    _print_json(_run_tool("inspect-runtime-widgets", arguments))


def cmd_set_asset_property(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "property_path": args.property_path,
    }
    if args.value is not None:
        arguments["value"] = _parse_json_arg(args.value, "value")
    if args.component_name:
        arguments["component_name"] = args.component_name
    if args.clear_override:
        arguments["clear_override"] = True
    _print_json(_run_tool("set-asset-property", arguments))


def cmd_add_component(args: argparse.Namespace) -> None:
    arguments: dict = {
        "actor_name": args.actor_name,
        "component_class": args.component_class,
    }
    if args.component_name:
        arguments["component_name"] = args.component_name
    if args.attach_to:
        arguments["attach_to"] = args.attach_to
    _print_json(_run_tool("add-component", arguments))


def cmd_add_widget(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "widget_class": args.widget_class,
        "widget_name": args.widget_name,
    }
    if args.parent_widget:
        arguments["parent_widget"] = args.parent_widget
    _print_json(_run_tool("add-widget", arguments))


def cmd_add_datatable_row(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "row_name": args.row_name,
    }
    if args.row_data:
        arguments["row_data"] = _parse_json_arg(args.row_data, "--row-data")
    _print_json(_run_tool("add-datatable-row", arguments))


def cmd_add_graph_node(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_class": args.node_class,
    }
    if args.graph_name:
        arguments["graph_name"] = args.graph_name
    if args.position:
        arguments["position"] = _parse_int_list(args.position)
    if args.no_auto_position:
        arguments["auto_position"] = False
    if args.connect_to_node:
        arguments["connect_to_node"] = args.connect_to_node
    if args.connect_to_pin:
        arguments["connect_to_pin"] = args.connect_to_pin
    if args.properties:
        arguments["properties"] = _parse_json_arg(args.properties, "--properties")
    _print_json(_run_tool("add-graph-node", arguments))


def cmd_modify_interface(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "action": args.action,
        "interface_class": args.interface_class,
    }
    _print_json(_run_tool("modify-interface", arguments))


def cmd_remove_graph_node(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "remove-graph-node",
            {
                "asset_path": args.asset_path,
                "node_id": args.node_id,
            },
        )
    )


def cmd_connect_graph_pins(args: argparse.Namespace) -> None:
    _print_json(
        _run_tool(
            "connect-graph-pins",
            {
                "asset_path": args.asset_path,
                "source_node": args.source_node,
                "source_pin": args.source_pin,
                "target_node": args.target_node,
                "target_pin": args.target_pin,
            },
        )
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
    _print_json(_run_tool("disconnect-graph-pin", arguments))


def cmd_set_node_position(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "positions": _parse_json_arg(args.positions, "--positions"),
    }
    if args.graph_name:
        arguments["graph_name"] = args.graph_name
    _print_json(_run_tool("set-node-position", arguments))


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
    _print_json(_run_tool("create-asset", arguments))


def cmd_save_asset(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.checkout:
        arguments["checkout"] = True
    _print_json(_run_tool("save-asset", arguments))


def cmd_compile_blueprint(args: argparse.Namespace) -> None:
    _print_json(_run_tool("compile-blueprint", {"asset_path": args.asset_path}))


def cmd_compile_material(args: argparse.Namespace) -> None:
    _print_json(_run_tool("compile-material", {"asset_path": args.asset_path}))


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
        arguments["properties"] = _parse_json_arg(args.properties, "--properties")
    _print_json(_run_tool("insert-graph-node", arguments))


def cmd_set_node_property(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "node_guid": args.node_guid,
        "properties": _parse_json_arg(args.properties, "--properties"),
    }
    _print_json(_run_tool("set-node-property", arguments))


def _claude_md_section(cli_cmd: str) -> str:
    return (
        "## Unreal Engine control\n\n"
        f"`{cli_cmd}` controls this UE project via the SoftUEBridge plugin.\n"
        f"Run `{cli_cmd} --help` to see all available commands.\n"
        "The game or editor must be running with SoftUEBridge enabled before using UE commands.\n"
    )


def cmd_setup(args: argparse.Namespace) -> None:
    """Print an LLM-ready prompt to install SoftUEBridge into a UE project."""
    project_path = Path(args.project_path).expanduser().resolve() if args.project_path else Path.cwd()

    plugin_src = (
        Path(args.plugin_src).expanduser().resolve()
        if args.plugin_src
        else Path(__file__).parent / "plugin_data" / "SoftUEBridge"
    )

    uproject_files = list(project_path.glob("*.uproject"))
    uproject_hint = str(uproject_files[0]) if uproject_files else str(project_path / "<YourGame>.uproject")

    plugin_dest = project_path / "Plugins" / "SoftUEBridge"
    claude_md = project_path / "CLAUDE.md"
    cli_cmd = f"{sys.executable} -m soft_ue_cli"

    print(
        f"Install the SoftUEBridge UE plugin into the project at {project_path}:\n\n"
        f"1. Copy the directory\n"
        f"     {plugin_src}\n"
        f"   to\n"
        f"     {plugin_dest}\n\n"
        f'2. Edit {uproject_hint} - add to the "Plugins" array:\n'
        f'     {{"Name": "SoftUEBridge", "Enabled": true}}\n\n'
        f"3. Create or append to {claude_md}:\n\n"
        f"{_claude_md_section(cli_cmd)}\n"
        f"After the user rebuilds and launches UE, verify with:\n"
        f"  {cli_cmd} check-setup"
    )


def cmd_check_setup(args: argparse.Namespace) -> None:
    """Verify plugin files, project settings, and bridge server reachability."""
    project_path = Path(args.project_path).expanduser().resolve() if args.project_path else Path.cwd()

    ok = "[OK]  "
    fail = "[FAIL]"
    issues: list[str] = []

    # 1. Plugin files
    uplugin = project_path / "Plugins" / "SoftUEBridge" / "SoftUEBridge.uplugin"
    if uplugin.exists():
        print(f"{ok} Plugin files found: {uplugin.parent}.")
    else:
        print(f"{fail} Plugin not found at {uplugin.parent}.")
        issues.append("plugin files missing")

    # 2. .uproject plugin entry
    uproject_files = list(project_path.glob("*.uproject"))
    if not uproject_files:
        print(f"{fail} No .uproject file found in {project_path}.")
        issues.append("no .uproject found")
    else:
        if len(uproject_files) > 1:
            print(f"[WARN] Multiple .uproject files found; using {uproject_files[0].name}.")
        uproject_path = uproject_files[0]
        try:
            data = json.loads(uproject_path.read_text(encoding="utf-8"))
            plugins = data.get("Plugins", [])
            enabled = any(p.get("Name") == "SoftUEBridge" and p.get("Enabled", False) for p in plugins)
            if enabled:
                print(f"{ok} SoftUEBridge enabled in {uproject_path.name}.")
            else:
                print(f"{fail} SoftUEBridge not enabled in {uproject_path.name}.")
                issues.append("plugin not enabled in .uproject")
        except (json.JSONDecodeError, OSError) as exc:
            print(f"{fail} Could not read {uproject_path.name}: {exc}")
            issues.append("could not read .uproject")

    # 3. Bridge server
    info = health_check()
    if "error" in info:
        url = get_server_url()
        print(f"{fail} Bridge server unreachable at {url}: {info['error']}")
        issues.append("bridge server unreachable")
    else:
        print(f"{ok} Bridge server reachable.")
        print()
        _print_json(info)

    if issues:
        print(f"\nSetup incomplete: {', '.join(issues)}", file=sys.stderr)
        sys.exit(1)


def cmd_skills(args: argparse.Namespace) -> None:
    from .skills import get_skill, list_skills

    if args.skills_action == "list":
        for skill in list_skills():
            print(f"{skill['name']:<24}{skill['description']}")
        return

    content = get_skill(args.skill_name)
    if content is None:
        print(f"error: skill '{args.skill_name}' not found", file=sys.stderr)
        sys.exit(1)
    print(content)


def cmd_mcp_serve(args: argparse.Namespace) -> None:
    try:
        from .mcp import run_server
    except ImportError:
        print(
            "error: MCP support requires the 'mcp' extra.\n"
            "Install with: pip install soft-ue-cli[mcp]",
            file=sys.stderr,
        )
        sys.exit(1)
    run_server()


def cmd_config(args: argparse.Namespace) -> None:
    action = args.config_action

    if action == "tree":
        _cmd_config_tree(args)
    elif action == "get":
        _cmd_config_get(args)
    elif action == "set":
        _cmd_config_set(args)
    elif action == "diff":
        _cmd_config_diff(args)
    elif action == "audit":
        _cmd_config_audit(args)


def _cmd_config_tree(args: argparse.Namespace) -> None:
    disc = _make_config_discovery(args)
    fmt = getattr(args, "config_format", None)
    cfg_type = getattr(args, "config_type", "Engine")
    exists_only = getattr(args, "exists_only", False)
    platform_name = getattr(args, "platform", None)

    result: dict = {"layers": []}

    if fmt in (None, "ini"):
        for layer in disc.ini_layers(config_type=cfg_type, platform=platform_name):
            if exists_only and not layer.exists:
                continue
            result["layers"].append(
                {
                    "format": "ini",
                    "name": layer.name,
                    "path": str(layer.path),
                    "exists": layer.exists,
                    "size": layer.size,
                    "mtime": layer.mtime,
                },
            )

    if fmt in (None, "xml"):
        for layer in disc.xml_layers():
            if exists_only and not layer.exists:
                continue
            result["layers"].append(
                {
                    "format": "xml",
                    "name": layer.name,
                    "path": str(layer.path),
                    "exists": layer.exists,
                    "size": layer.size,
                    "mtime": layer.mtime,
                },
            )

    if fmt in (None, "project"):
        for project_file in disc.project_json_files():
            stat = project_file.path.stat()
            result["layers"].append(
                {
                    "format": "project",
                    "name": project_file.file_type,
                    "path": str(project_file.path),
                    "exists": True,
                    "size": stat.st_size,
                    "mtime": stat.st_mtime,
                },
            )

    _print_json(result)


def _cmd_config_get(args: argparse.Namespace) -> None:
    from .offline.config import BuildConfigXml, ProjectJson, UeIniFile, merge_ini_layers, parse_ini_key, trace_key

    disc = _make_config_discovery(args)
    source = getattr(args, "source", None)
    layer_name = getattr(args, "layer", None)
    do_trace = getattr(args, "trace", False)
    search = getattr(args, "search", None)
    key_str = getattr(args, "key", None)
    cfg_type = getattr(args, "config_type", "Engine")
    platform_name = getattr(args, "platform", None)

    if search:
        _print_json({"matches": _search_config(disc, search, cfg_type, platform_name)})
        return

    if not key_str:
        print("error: key is required (or use --search)", file=sys.stderr)
        sys.exit(1)

    if source == "project":
        for project_file in _ordered_project_json_files(disc):
            project_json = ProjectJson.from_file(project_file.path)
            value = project_json.get(key_str)
            if value is not None:
                _print_json({"key": key_str, "value": value, "source": str(project_file.path)})
                return
        _print_json({"key": key_str, "value": None, "error": "not found"})
        return

    if source == "xml":
        section, key = _split_xml_key(key_str)
        for xml_layer in disc.xml_layers():
            if not xml_layer.exists:
                continue
            xml = BuildConfigXml.from_file(xml_layer.path)
            value = xml.get(section, key)
            if value is not None:
                _print_json({"key": key_str, "value": value, "source": str(xml_layer.path)})
                return
        _print_json({"key": key_str, "value": None, "error": "not found"})
        return

    section, key = parse_ini_key(key_str)
    ini_layers = disc.ini_layers(config_type=cfg_type, platform=platform_name)
    loaded: list[UeIniFile] = []
    for layer in ini_layers:
        if not layer.exists:
            continue
        ini = UeIniFile.from_file(layer.path)
        ini.path = layer.path
        loaded.append(ini)

    if do_trace:
        if not key:
            print("error: --trace requires [Section]Key with a key name", file=sys.stderr)
            sys.exit(1)
        _print_json({"key": key_str, "trace": trace_key(loaded, section, key)})
        return

    if layer_name:
        for layer in ini_layers:
            if layer.name != layer_name:
                continue
            if not layer.exists:
                print(f"error: layer '{layer_name}' exists in hierarchy but has no file on disk", file=sys.stderr)
                sys.exit(1)
            ini = UeIniFile.from_file(layer.path)
            if key:
                _print_json({"key": key_str, "value": ini.get(section, key), "layer": layer.name, "path": str(layer.path)})
            else:
                _print_json({"section": section, "keys": ini.items(section), "layer": layer.name, "path": str(layer.path)})
            return
        print(f"error: layer '{layer_name}' not found", file=sys.stderr)
        sys.exit(1)

    bridge_result = _try_bridge_config_get(section, key, cfg_type)
    if bridge_result is not None:
        _print_json(bridge_result)
        return

    merged = merge_ini_layers(loaded)
    if key:
        _print_json({"key": key_str, "value": merged.get(section, key), "source": "offline-merge"})
    else:
        _print_json({"section": section, "keys": merged.items(section), "source": "offline-merge"})


def _cmd_config_set(args: argparse.Namespace) -> None:
    from .offline.config import BuildConfigXml, ProjectJson, UeIniFile, parse_ini_key

    disc = _make_config_discovery(args)
    source = getattr(args, "source", None)
    layer_name = getattr(args, "layer", None)
    key_str = args.key
    value = args.value
    cfg_type = getattr(args, "config_type", "Engine")
    platform_name = getattr(args, "platform", None)

    if source == "project":
        project_files = _ordered_project_json_files(disc)
        if not project_files:
            print("error: no .uproject or .uplugin file found", file=sys.stderr)
            sys.exit(1)
        project_json = ProjectJson.from_file(project_files[0].path)
        project_json.set(key_str, value)
        project_json.write()
        _print_json({"status": "ok", "key": key_str, "value": value, "path": str(project_files[0].path)})
        return

    if source == "xml":
        if not layer_name:
            print("error: --layer is required for XML writes", file=sys.stderr)
            sys.exit(1)
        section, key = _split_xml_key(key_str)
        for xml_layer in disc.xml_layers():
            if xml_layer.name != layer_name:
                continue
            if xml_layer.exists:
                xml = BuildConfigXml.from_file(xml_layer.path)
            else:
                import xml.etree.ElementTree as ET

                root = ET.Element("{https://www.unrealengine.com/BuildConfiguration}Configuration")
                xml = BuildConfigXml(root, path=xml_layer.path)
            xml.set(section, key, value)
            xml.write()
            _print_json({"status": "ok", "key": key_str, "value": value, "path": str(xml_layer.path)})
            return
        print(f"error: XML layer '{layer_name}' not found", file=sys.stderr)
        sys.exit(1)

    if not layer_name:
        print("error: --layer is required for INI writes", file=sys.stderr)
        sys.exit(1)

    section, key = parse_ini_key(key_str)
    if not key:
        print("error: key is required for set (got section only)", file=sys.stderr)
        sys.exit(1)

    _try_bridge_validate(section, key, cfg_type)

    for layer in disc.ini_layers(config_type=cfg_type, platform=platform_name):
        if layer.name != layer_name:
            continue
        ini = UeIniFile.from_file(layer.path) if layer.exists else UeIniFile(path=layer.path)
        ini.set(section, key, value)
        try:
            ini.write(layer.path)
        except PermissionError:
            print(f"error: permission denied writing '{layer.path}' (file may be read-only or locked by source control)", file=sys.stderr)
            sys.exit(1)
        _print_json({"status": "ok", "key": key_str, "value": value, "layer": layer_name, "path": str(layer.path)})
        return

    print(f"error: layer '{layer_name}' not found", file=sys.stderr)
    sys.exit(1)


def _cmd_config_diff(args: argparse.Namespace) -> None:
    from .offline.config import BuildConfigXml, UeIniFile, diff_ini_files, diff_xml_files, merge_ini_layers

    disc = _make_config_discovery(args)
    cfg_type = getattr(args, "config_type", "Engine")
    platform_name = getattr(args, "platform", None)
    layers_arg = getattr(args, "layers", None)
    platforms_arg = getattr(args, "platforms", None)
    snapshot_arg = getattr(args, "snapshot", None)
    files_arg = getattr(args, "files", None)

    if getattr(args, "audit", False):
        _cmd_config_audit(args)
        return

    if layers_arg and len(layers_arg) == 2:
        left_ini = right_ini = None
        for layer in disc.ini_layers(config_type=cfg_type, platform=platform_name):
            if not layer.exists:
                continue
            if layer.name == layers_arg[0]:
                left_ini = UeIniFile.from_file(layer.path)
            elif layer.name == layers_arg[1]:
                right_ini = UeIniFile.from_file(layer.path)
        if left_ini is None or right_ini is None:
            missing = layers_arg[0] if left_ini is None else layers_arg[1]
            print(f"error: layer '{missing}' not found or empty", file=sys.stderr)
            sys.exit(1)
        result = diff_ini_files(left_ini, right_ini)
        result["left"] = layers_arg[0]
        result["right"] = layers_arg[1]
        _print_json(result)
        return

    if platforms_arg and len(platforms_arg) == 2:
        left_layers = disc.ini_layers(config_type=cfg_type, platform=platforms_arg[0])
        right_layers = disc.ini_layers(config_type=cfg_type, platform=platforms_arg[1])
        left_merged = merge_ini_layers([UeIniFile.from_file(layer.path) for layer in left_layers if layer.exists])
        right_merged = merge_ini_layers([UeIniFile.from_file(layer.path) for layer in right_layers if layer.exists])
        result = diff_ini_files(left_merged, right_merged)
        result["left"] = platforms_arg[0]
        result["right"] = platforms_arg[1]
        _print_json(result)
        return

    if snapshot_arg:
        import subprocess

        result_data: dict = {"snapshot": snapshot_arg, "changes": []}
        for layer in disc.ini_layers(config_type=cfg_type, platform=platform_name):
            if not layer.exists:
                continue
            try:
                old_text = subprocess.check_output(
                    ["git", "show", f"{snapshot_arg}:{layer.path}"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    cwd=str(Path.cwd()),
                )
            except subprocess.CalledProcessError:
                continue
            diff = diff_ini_files(UeIniFile.from_string(old_text), UeIniFile.from_file(layer.path))
            if diff["total_changes"] > 0:
                diff["file"] = str(layer.path)
                result_data["changes"].append(diff)
        _print_json(result_data)
        return

    if files_arg and len(files_arg) == 2:
        left_path = _resolve_config_file_arg(disc, files_arg[0], cfg_type, platform_name)
        right_path = _resolve_config_file_arg(disc, files_arg[1], cfg_type, platform_name)
        if left_path.suffix.lower() == ".xml" and right_path.suffix.lower() == ".xml":
            result = diff_xml_files(BuildConfigXml.from_file(left_path), BuildConfigXml.from_file(right_path))
        else:
            result = diff_ini_files(UeIniFile.from_file(left_path), UeIniFile.from_file(right_path))
        result["left"] = str(left_path)
        result["right"] = str(right_path)
        _print_json(result)
        return

    print("error: specify --layers, --platforms, --snapshot, --files, or --audit", file=sys.stderr)
    sys.exit(1)


def _cmd_config_audit(args: argparse.Namespace) -> None:
    from .offline.config import BuildConfigXml, UeIniFile, diff_ini_files, diff_xml_files, merge_ini_layers

    disc = _make_config_discovery(args)
    fmt = getattr(args, "config_format", None)
    cfg_type = getattr(args, "config_type", "Engine")
    platform_name = getattr(args, "platform", None)

    result: dict = {"overrides": []}

    if fmt in (None, "ini"):
        ini_layers = disc.ini_layers(config_type=cfg_type, platform=platform_name)
        engine_layers = [layer for layer in ini_layers if layer.name in ("AbsoluteBase", "Base", "BasePlatform") and layer.exists]
        project_layers = [
            layer
            for layer in ini_layers
            if layer.exists and (layer.name.startswith("Project") or layer.name in ("CustomConfig", "CustomConfigPlatform", "Saved"))
        ]
        if engine_layers and project_layers:
            engine_merged = merge_ini_layers([UeIniFile.from_file(layer.path) for layer in engine_layers])
            project_merged = merge_ini_layers(
                [UeIniFile.from_file(layer.path) for layer in engine_layers + project_layers],
            )
            diff = diff_ini_files(engine_merged, project_merged)
            diff["format"] = "ini"
            diff["config_type"] = cfg_type
            result["overrides"].append(diff)

    if fmt in (None, "xml"):
        existing_layers = [layer for layer in disc.xml_layers() if layer.exists]
        if len(existing_layers) >= 2:
            diff = diff_xml_files(
                BuildConfigXml.from_file(existing_layers[0].path),
                BuildConfigXml.from_file(existing_layers[-1].path),
            )
            diff["format"] = "xml"
            result["overrides"].append(diff)

    _print_json(result)


def _make_config_discovery(args: argparse.Namespace):
    from .offline.config import ConfigDiscovery

    engine_path = getattr(args, "engine_path", None)
    project_path = getattr(args, "project_path", None)

    if not project_path:
        cwd = Path.cwd()
        for candidate in [cwd, *cwd.parents]:
            if list(candidate.glob("*.uproject")):
                project_path = str(candidate)
                break

    return ConfigDiscovery(engine_path=engine_path, project_path=project_path)


def _try_bridge_config_get(section: str, key: str | None, config_type: str) -> dict | None:
    if not key:
        return None
    try:
        result = call_tool("get-config-value", {"section": section, "key": key, "config_type": config_type})
    except Exception:
        return None
    return {"key": f"[{section}]{key}", "value": result.get("value"), "source": "bridge"}


def _try_bridge_validate(section: str, key: str, config_type: str) -> None:
    try:
        result = call_tool("validate-config-key", {"section": section, "key": key, "config_type": config_type})
    except Exception:
        return
    if not result.get("valid", True):
        print(f"warning: bridge says key '{key}' in section '{section}' is not recognized", file=sys.stderr)


def _search_config(disc, pattern: str, cfg_type: str, platform_name: str | None) -> list[dict]:
    import fnmatch

    from .offline.config import UeIniFile

    results: list[dict] = []
    for layer in disc.ini_layers(config_type=cfg_type, platform=platform_name):
        if not layer.exists:
            continue
        ini = UeIniFile.from_file(layer.path)
        for section in ini.sections():
            for key in ini.keys(section):
                if not fnmatch.fnmatch(key.lower(), f"*{pattern.lower()}*"):
                    continue
                results.append(
                    {
                        "section": section,
                        "key": key,
                        "value": ini.get(section, key),
                        "layer": layer.name,
                        "path": str(layer.path),
                    },
                )
    return results


def _ordered_project_json_files(disc) -> list:
    files = disc.project_json_files()
    return sorted(files, key=lambda item: (item.file_type != "uproject", str(item.path)))


def _split_xml_key(key_str: str) -> tuple[str, str]:
    parts = key_str.split(".", 1)
    if len(parts) == 1:
        return "BuildConfiguration", parts[0]
    return parts[0], parts[1]


def _resolve_config_file_arg(disc, file_arg: str, cfg_type: str, platform_name: str | None) -> Path:
    candidate = Path(file_arg)
    if candidate.exists():
        return candidate

    search_pool = [layer.path for layer in disc.ini_layers(config_type=cfg_type, platform=platform_name)]
    search_pool.extend(layer.path for layer in disc.xml_layers())
    search_pool.extend(item.path for item in disc.project_json_files())
    for path in search_pool:
        if str(path) == file_arg or path.name == file_arg:
            return path

    print(f"error: config file '{file_arg}' not found", file=sys.stderr)
    sys.exit(1)


# ── Rewind Debugger ──────────────────────────────────────────────

def cmd_rewind_start(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.channels:
        arguments["channels"] = [c for c in args.channels.split(",") if c]
    if args.actors:
        arguments["actors"] = [a for a in args.actors.split(",") if a]
    if args.file:
        arguments["file"] = args.file
    if args.load:
        arguments["load"] = args.load
    _print_json(_run_tool("rewind-start", arguments))


def cmd_rewind_stop(args: argparse.Namespace) -> None:
    _print_json(_run_tool("rewind-stop", {}))


def cmd_rewind_status(args: argparse.Namespace) -> None:
    _print_json(_run_tool("rewind-status", {}))


def cmd_rewind_list_tracks(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.actor_tag:
        arguments["actor_tag"] = args.actor_tag
    _print_json(_run_tool("rewind-list-tracks", arguments))


def cmd_rewind_overview(args: argparse.Namespace) -> None:
    arguments: dict = {"actor_tag": args.actor_tag}
    if args.tracks:
        arguments["tracks"] = [t for t in args.tracks.split(",") if t]
    _print_json(_run_tool("rewind-overview", arguments))


def cmd_rewind_snapshot(args: argparse.Namespace) -> None:
    arguments: dict = {"actor_tag": args.actor_tag}
    if args.time is not None:
        arguments["time"] = args.time
    if args.frame is not None:
        arguments["frame"] = args.frame
    if args.include:
        arguments["include"] = [s for s in args.include.split(",") if s]
    _print_json(_run_tool("rewind-snapshot", arguments))


def cmd_rewind_save(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.file:
        arguments["file"] = args.file
    _print_json(_run_tool("rewind-save", arguments))


# -- Argument parser -----------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser from the tool registry (single source of truth)."""
    from .cli.parser import build_parser_from_registry
    from .tools import tool_registry
    return build_parser_from_registry(tool_registry)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser from the tool registry (single source of truth)."""
    from .cli.parser import build_parser_from_registry
    from .tools import tool_registry
    return build_parser_from_registry(tool_registry)


def main() -> None:
    import io, os, sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    parser = build_parser()
    args = parser.parse_args()
    if args.server:
        os.environ["SOFT_UE_BRIDGE_URL"] = args.server
    if args.timeout:
        os.environ["SOFT_UE_BRIDGE_TIMEOUT"] = str(args.timeout)
    if hasattr(args, "asset_path") and args.asset_path:
        args.asset_path = _fix_msys_asset_path(args.asset_path)
    args.func(args)


if __name__ == "__main__":
    main()
