"""StateTree tools — query and edit StateTree assets."""

from __future__ import annotations

import argparse

from ..cli.helpers import print_json, run_tool
from .registry import ParamSpec, register


@register(
    "query-statetree",
    "Inspect a StateTree asset: states, tasks, transitions.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="StateTree asset path"),
        "include": ParamSpec(type="string", description="Comma-separated sections to include"),
        "no_detail": ParamSpec(type="boolean", description="Omit detailed per-item info"),
    },
    category="statetree",
)
def cmd_query_statetree(args: argparse.Namespace) -> None:
    arguments: dict = {"asset_path": args.asset_path}
    if args.include:
        arguments["include"] = args.include
    if args.no_detail:
        arguments["detailed"] = False
    print_json(run_tool("query-statetree", arguments))


@register(
    "add-statetree-state",
    "Add a state to a StateTree asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="StateTree asset path"),
        "state_name": ParamSpec(type="string", required=True, positional=True,
                                description="Name for the new state"),
        "state_type": ParamSpec(type="string", description="State type override"),
        "parent_state": ParamSpec(type="string", description="Parent state name"),
        "selection_behavior": ParamSpec(type="string",
                                        description="Selection behavior for compound states"),
    },
    category="statetree",
)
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
    print_json(run_tool("add-statetree-state", arguments))


@register(
    "add-statetree-task",
    "Add a task to a StateTree state.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="StateTree asset path"),
        "state_name": ParamSpec(type="string", required=True, positional=True,
                                description="Target state name"),
        "task_class": ParamSpec(type="string", required=True, positional=True,
                                description="Task class to add"),
        "task_name": ParamSpec(type="string", description="Name for the task"),
    },
    category="statetree",
)
def cmd_add_statetree_task(args: argparse.Namespace) -> None:
    arguments: dict = {
        "asset_path": args.asset_path,
        "state_name": args.state_name,
        "task_class": args.task_class,
    }
    if args.task_name:
        arguments["task_name"] = args.task_name
    print_json(run_tool("add-statetree-task", arguments))


@register(
    "add-statetree-transition",
    "Add a transition between two StateTree states.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="StateTree asset path"),
        "source_state": ParamSpec(type="string", required=True, positional=True,
                                  description="Source state name"),
        "target_state": ParamSpec(type="string", required=True, positional=True,
                                  description="Target state name"),
        "trigger": ParamSpec(type="string", description="Trigger type"),
        "priority": ParamSpec(type="integer", description="Transition priority"),
    },
    category="statetree",
)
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
    print_json(run_tool("add-statetree-transition", arguments))


@register(
    "remove-statetree-state",
    "Remove a state from a StateTree asset.",
    params={
        "asset_path": ParamSpec(type="string", required=True, positional=True,
                                description="StateTree asset path"),
        "state_name": ParamSpec(type="string", required=True, positional=True,
                                description="State name to remove"),
    },
    category="statetree",
)
def cmd_remove_statetree_state(args: argparse.Namespace) -> None:
    print_json(run_tool("remove-statetree-state", {
        "asset_path": args.asset_path,
        "state_name": args.state_name,
    }))
