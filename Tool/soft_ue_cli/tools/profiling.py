"""Profiling tools — Unreal Insights capture and analysis."""

from __future__ import annotations

import argparse

from ..cli.helpers import print_json, run_tool
from .registry import ParamSpec, register


@register(
    "insights-capture",
    "Start or stop an Unreal Insights trace capture.",
    params={
        "action": ParamSpec(type="string", required=True, positional=True,
                            enum=["start", "stop"],
                            description="start or stop capture"),
        "channels": ParamSpec(type="string",
                              description="Comma-separated trace channel names"),
        "output_file": ParamSpec(type="string", description="Output .utrace file path"),
    },
    category="profiling",
)
def cmd_insights_capture(args: argparse.Namespace) -> None:
    arguments: dict = {"action": args.action}
    if args.channels:
        arguments["channels"] = args.channels.split(",")
    if args.output_file:
        arguments["output_file"] = args.output_file
    print_json(run_tool("insights-capture", arguments))


@register(
    "insights-list-traces",
    "List available Unreal Insights trace files.",
    params={
        "directory": ParamSpec(type="string",
                               description="Directory to search for trace files"),
    },
    category="profiling",
)
def cmd_insights_list_traces(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.directory:
        arguments["directory"] = args.directory
    print_json(run_tool("insights-list-traces", arguments))


@register(
    "insights-analyze",
    "Analyze an Unreal Insights trace file.",
    params={
        "trace_file": ParamSpec(type="string", required=True, positional=True,
                                description="Path to .utrace file"),
        "analysis_type": ParamSpec(type="string", description="Type of analysis to run"),
    },
    category="profiling",
)
def cmd_insights_analyze(args: argparse.Namespace) -> None:
    arguments: dict = {"trace_file": args.trace_file}
    if args.analysis_type:
        arguments["analysis_type"] = args.analysis_type
    print_json(run_tool("insights-analyze", arguments))
