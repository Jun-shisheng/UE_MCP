"""Function tools — call functions, get/set properties on runtime actors."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..cli.helpers import parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "call-function",
    "Call a function on an actor, CDO, or transient instance via reflection.",
    params={
        "actor_name": ParamSpec(type="string", positional=True,
                                description="Actor name or label"),
        "function_name": ParamSpec(type="string", positional=True,
                                   description="Exact function name (case-sensitive)"),
        "class_path": ParamSpec(type="string",
                                description="Blueprint/class path for CDO or transient"),
        "args": ParamSpec(type="object", description="Function arguments as JSON object"),
        "spawn_transient": ParamSpec(type="boolean",
                                     description="Spawn a transient instance and call on it"),
        "use_cdo": ParamSpec(type="boolean",
                             description="Call on the class default object"),
        "seed": ParamSpec(type="integer", description="Random seed for FMath::RandInit"),
        "world": ParamSpec(type="string", enum=["editor", "pie", "game"],
                           description="World context for actor lookup"),
        "batch_json": ParamSpec(type="string",
                                description="Path to JSON file with array of args objects"),
        "output": ParamSpec(type="string", description="Write result JSON to file"),
    },
    category="function",
)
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
        arguments["args"] = parse_json_arg(args.args, "--args")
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

    result = run_tool("call-function", arguments)
    if args.output:
        Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print_json(result)


@register(
    "set-property",
    "Set a property on a runtime actor or component via UE reflection.",
    params={
        "actor_name": ParamSpec(type="string", required=True, positional=True,
                                description="Actor name or label"),
        "property_name": ParamSpec(type="string", required=True, positional=True,
                                   description="Property or Component.Property name"),
        "value": ParamSpec(type="any", required=True, positional=True,
                           description="New value (string, number, boolean, array, or object)"),
    },
    category="function",
)
def cmd_set_property(args: argparse.Namespace) -> None:
    print_json(run_tool("set-property", {
        "actor_name": args.actor_name,
        "property_name": args.property_name,
        "value": args.value,
    }))


@register(
    "get-property",
    "Get a property value from a runtime actor or component via UE reflection.",
    params={
        "actor_name": ParamSpec(type="string", required=True, positional=True,
                                description="Actor name or label"),
        "property_name": ParamSpec(type="string", required=True, positional=True,
                                   description="Property or Component.Property name"),
    },
    category="function",
)
def cmd_get_property(args: argparse.Namespace) -> None:
    print_json(run_tool("get-property", {
        "actor_name": args.actor_name,
        "property_name": args.property_name,
    }))
