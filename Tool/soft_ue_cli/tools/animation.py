"""Animation tools — inspect animation instances at runtime."""

from __future__ import annotations

import argparse

from ..cli.helpers import print_json, run_tool
from .registry import ParamSpec, register


@register(
    "inspect-anim-instance",
    "Inspect an Animation Blueprint instance on a character in the game world.",
    params={
        "actor_tag": ParamSpec(type="string", required=True, positional=True,
                               description="Actor name or label to find"),
        "mesh_component": ParamSpec(type="string",
                                    description="Specific skeletal mesh component name"),
        "include": ParamSpec(type="string",
                             description="Comma-separated sections to include"),
        "blend_weights": ParamSpec(type="string",
                                   description="Comma-separated blend weight names to include"),
    },
    category="animation",
)
def cmd_inspect_anim_instance(args: argparse.Namespace) -> None:
    arguments: dict = {"actor_tag": args.actor_tag}
    if args.mesh_component:
        arguments["mesh_component"] = args.mesh_component
    if args.include:
        arguments["include"] = [part for part in args.include.split(",") if part]
    if args.blend_weights:
        arguments["blend_weights"] = [
            part for part in args.blend_weights.split(",") if part
        ]
    print_json(run_tool("inspect-anim-instance", arguments))
