"""Actor tools — spawn, modify, delete, query, batch-dispatch."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..cli.helpers import (
    emit_structured_error,
    parse_int_list,
    parse_json_arg,
    parse_json_object_arg,
    print_json,
    run_tool,
)
from .registry import ParamSpec, register

# ---------------------------------------------------------------------------
# spawn-actor
# ---------------------------------------------------------------------------


@register(
    "spawn-actor",
    "Spawn an actor in the game world or editor level.",
    params={
        "actor_class": ParamSpec(type="string", required=True, positional=True,
                                 description="Native class name or Blueprint asset path"),
        "location": ParamSpec(type="array", description="[X, Y, Z] location in world space"),
        "rotation": ParamSpec(type="array", description="[Pitch, Yaw, Roll] rotation in degrees"),
        "label": ParamSpec(type="string", description="Actor label in the World Outliner"),
        "world": ParamSpec(type="string", enum=["editor", "pie"],
                           description="Target world: editor (default) or pie"),
    },
    category="actors",
)
def cmd_spawn_actor(args: argparse.Namespace) -> None:
    arguments: dict = {"actor_class": args.actor_class}
    if hasattr(args, "location") and args.location:
        if isinstance(args.location, list):
            arguments["location"] = args.location
        else:
            arguments["location"] = parse_json_arg(args.location, "--location")
    if hasattr(args, "rotation") and args.rotation:
        if isinstance(args.rotation, list):
            arguments["rotation"] = args.rotation
        else:
            arguments["rotation"] = parse_json_arg(args.rotation, "--rotation")
    if args.label:
        arguments["label"] = args.label
    if hasattr(args, "world") and args.world:
        arguments["world"] = args.world
    print_json(run_tool("spawn-actor", arguments))


# ---------------------------------------------------------------------------
# batch-spawn-actors
# ---------------------------------------------------------------------------


@register(
    "batch-spawn-actors",
    "Batch-spawn multiple actors in a single undo transaction.",
    params={
        "actors": ParamSpec(type="array", required=True,
                            description="Array of actor spawn specs"),
    },
    category="actors",
)
def cmd_batch_spawn_actors(args: argparse.Namespace) -> None:
    arguments: dict = {"actors": parse_json_arg(args.actors, "--actors")}
    print_json(run_tool("batch-spawn-actors", arguments))


# ---------------------------------------------------------------------------
# batch-modify-actors
# ---------------------------------------------------------------------------


@register(
    "batch-modify-actors",
    "Batch-modify transforms of existing actors in a single undo transaction.",
    params={
        "modifications": ParamSpec(type="array", required=True,
                                   description="Array of actor modification specs"),
    },
    category="actors",
)
def cmd_batch_modify_actors(args: argparse.Namespace) -> None:
    arguments: dict = {"modifications": parse_json_arg(args.modifications, "--modifications")}
    print_json(run_tool("batch-modify-actors", arguments))


# ---------------------------------------------------------------------------
# batch-delete-actors
# ---------------------------------------------------------------------------


@register(
    "batch-delete-actors",
    "Batch-delete multiple actors in a single undo transaction.",
    params={
        "actors": ParamSpec(type="array", required=True,
                            description="Array of actor names or labels to delete"),
    },
    category="actors",
)
def cmd_batch_delete_actors(args: argparse.Namespace) -> None:
    arguments: dict = {"actors": parse_json_arg(args.actors, "--actors")}
    print_json(run_tool("batch-delete-actors", arguments))


# ---------------------------------------------------------------------------
# batch-call
# ---------------------------------------------------------------------------


@register(
    "batch-call",
    "Dispatch multiple bridge tool calls in-process, in order.",
    params={
        "calls": ParamSpec(type="array", description="JSON array of {tool, args} entries"),
        "calls_file": ParamSpec(type="string", description="Path to a JSON file containing the calls array"),
        "continue_on_error": ParamSpec(type="boolean", description="Keep dispatching after a failed entry"),
    },
    run_mode="hybrid",
    category="actors",
)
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
        calls = parse_json_arg(args.calls, "--calls")
    else:
        print("error: --calls or --calls-file required", file=sys.stderr)
        sys.exit(1)

    if not isinstance(calls, list):
        print("error: calls must be a JSON array", file=sys.stderr)
        sys.exit(1)

    arguments: dict = {"calls": calls}
    if args.continue_on_error:
        arguments["continue_on_error"] = True
    print_json(run_tool("batch-call", arguments))


# ---------------------------------------------------------------------------
# query-level
# ---------------------------------------------------------------------------


@register(
    "query-level",
    "List actors in the running level with their transforms, tags, and components.",
    params={
        "actor_name": ParamSpec(type="string", description="Match actor by exact name or label (supports * wildcard)"),
        "class_filter": ParamSpec(type="string", description="Only return actors of this class or subclasses"),
        "search": ParamSpec(type="string", description="Search actor names/labels (supports * wildcard)"),
        "tag": ParamSpec(type="string", description="Only return actors with this gameplay tag"),
        "components": ParamSpec(type="boolean", description="Include component list for each actor"),
        "include_properties": ParamSpec(type="boolean", description="Include actor and component properties"),
        "property_filter": ParamSpec(type="string", description="Filter properties by name (wildcards supported)"),
        "limit": ParamSpec(type="integer", default=100, description="Max actors to return (default: 100)"),
        "include_foliage": ParamSpec(type="boolean", description="Include FoliageType instance counts"),
        "include_grass": ParamSpec(type="boolean", description="Include LandscapeProxy grass/material info"),
    },
    category="actors",
)
def cmd_query_level(args: argparse.Namespace) -> None:
    arguments: dict = {"limit": args.limit}
    if args.actor_name:
        arguments["actor_name"] = args.actor_name
    if args.class_filter:
        arguments["class_filter"] = args.class_filter
    if args.search:
        arguments["search"] = args.search
    if getattr(args, "tag", None):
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
    print_json(run_tool("query-level", arguments))


# ---------------------------------------------------------------------------
# add-component
# ---------------------------------------------------------------------------


@register(
    "add-component",
    "Add a component to an existing actor in the editor level.",
    params={
        "actor_name": ParamSpec(type="string", required=True, positional=True,
                                description="Actor name or label"),
        "component_class": ParamSpec(type="string", required=True, positional=True,
                                     description="Component class to add"),
        "component_name": ParamSpec(type="string", description="Name for the new component"),
        "attach_to": ParamSpec(type="string", description="Parent component to attach to"),
    },
    category="actors",
)
def cmd_add_component(args: argparse.Namespace) -> None:
    arguments: dict = {
        "actor_name": args.actor_name,
        "component_class": args.component_class,
    }
    if args.component_name:
        arguments["component_name"] = args.component_name
    if args.attach_to:
        arguments["attach_to"] = args.attach_to
    print_json(run_tool("add-component", arguments))
