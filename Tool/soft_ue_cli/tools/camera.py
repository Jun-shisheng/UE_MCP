"""Camera and screenshot tools."""

from __future__ import annotations

import argparse

from ..cli.helpers import parse_int_list, parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register


@register(
    "set-viewport-camera",
    "Set the editor viewport camera position, rotation, or view preset.",
    params={
        "preset": ParamSpec(type="string",
                            enum=["top", "bottom", "front", "back", "left", "right",
                                  "perspective"],
                            description="Camera preset view"),
        "location": ParamSpec(type="array", description="Camera position in cm [X, Y, Z]"),
        "rotation": ParamSpec(type="array",
                              description="Camera rotation in degrees [Pitch, Yaw, Roll]"),
        "ortho_width": ParamSpec(type="number",
                                 description="Orthographic view width (zoom)"),
    },
    category="camera",
)
def cmd_set_viewport_camera(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.preset:
        arguments["preset"] = args.preset
    if args.location:
        if isinstance(args.location, list):
            arguments["location"] = args.location
        else:
            arguments["location"] = parse_json_arg(args.location, "--location")
    if args.rotation:
        if isinstance(args.rotation, list):
            arguments["rotation"] = args.rotation
        else:
            arguments["rotation"] = parse_json_arg(args.rotation, "--rotation")
    if args.ortho_width is not None:
        arguments["ortho_width"] = args.ortho_width
    print_json(run_tool("set-viewport-camera", arguments))


@register(
    "capture-screenshot",
    "Capture a screenshot of the editor, viewport, or a specific window.",
    params={
        "mode": ParamSpec(type="string", default="viewport",
                          enum=["viewport", "editor", "window"],
                          description="Capture mode (default: viewport)"),
        "window_name": ParamSpec(type="string", description="Window name for window mode"),
        "region": ParamSpec(type="array", description="Capture region [X, Y, W, H]"),
        "format": ParamSpec(type="string", description="Output format (png, jpg)"),
        "output": ParamSpec(type="string", description="Output file path"),
    },
    category="camera",
)
def cmd_capture_screenshot(args: argparse.Namespace) -> None:
    arguments: dict = {"mode": args.mode}
    if args.window_name:
        arguments["window_name"] = args.window_name
    if args.region:
        if isinstance(args.region, list):
            arguments["region"] = args.region
        else:
            arguments["region"] = parse_int_list(args.region)
    if args.format:
        arguments["format"] = args.format
    if args.output:
        arguments["output"] = args.output
    print_json(run_tool("capture-screenshot", arguments))


@register(
    "capture-viewport",
    "Capture the current viewport image.",
    params={
        "source": ParamSpec(type="string", description="Capture source"),
        "format": ParamSpec(type="string", description="Output format"),
        "output": ParamSpec(type="string", description="Output file path"),
    },
    category="camera",
)
def cmd_capture_viewport(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.source:
        arguments["source"] = args.source
    if args.format:
        arguments["format"] = args.format
    if args.output:
        arguments["output"] = args.output
    print_json(run_tool("capture-viewport", arguments))
