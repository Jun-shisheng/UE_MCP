"""Console tools — get/set console variables, retrieve logs."""

from __future__ import annotations

import argparse
import sys
import time

from ..cli.helpers import print_json, run_tool
from .registry import ParamSpec, register


@register(
    "get-console-var",
    "Get the current value of a console variable.",
    params={
        "name": ParamSpec(type="string", required=True, positional=True,
                          description="Console variable name"),
    },
    category="console",
)
def cmd_get_console_var(args: argparse.Namespace) -> None:
    print_json(run_tool("get-console-var", {"name": args.name}))


@register(
    "set-console-var",
    "Set the value of a console variable.",
    params={
        "name": ParamSpec(type="string", required=True, positional=True,
                          description="Console variable name"),
        "value": ParamSpec(type="any", required=True, positional=True,
                           description="New value (string, int, or float)"),
    },
    category="console",
)
def cmd_set_console_var(args: argparse.Namespace) -> None:
    print_json(run_tool("set-console-var", {"name": args.name, "value": args.value}))


@register(
    "get-logs",
    "Retrieve UE log entries with optional filtering and tail-follow mode.",
    params={
        "lines": ParamSpec(type="integer", default=100,
                           description="Number of log lines to return"),
        "filter": ParamSpec(type="string", description="Text filter for log entries"),
        "contains": ParamSpec(type="string", description="Alias for --filter"),
        "category": ParamSpec(type="string", description="Log category filter"),
        "since": ParamSpec(type="string", description="Cursor/timestamp to start from"),
        "tail_follow": ParamSpec(type="boolean", description="Poll for new log entries"),
        "poll_interval": ParamSpec(type="number", default=1.0,
                                   description="Poll interval in seconds"),
        "raw": ParamSpec(type="boolean", description="Output plain text lines"),
    },
    category="console",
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
        result = run_tool("get-logs", arguments)
        if args.raw:
            for line in result.get("lines", []):
                print(line)
        else:
            print_json(result)
        return

    # tail-follow: start from "now" unless explicit cursor provided
    if not args.since:
        snapshot = run_tool("get-logs", {"lines": 0})
        arguments["since"] = (
            snapshot.get("next_cursor")
            or snapshot.get("last_timestamp")
            or ""
        )

    try:
        while True:
            result = run_tool("get-logs", arguments)
            if args.raw:
                for line in result.get("lines", []):
                    print(line)
            else:
                print_json(result)
            next_cursor = result.get("next_cursor")
            if next_cursor:
                arguments["since"] = str(next_cursor)
            time.sleep(args.poll_interval)
    except KeyboardInterrupt:
        return
