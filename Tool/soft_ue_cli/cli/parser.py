"""CLI argparse builder — generates argparse from ToolRegistry.

Each ToolDef's ParamSpec is converted to argparse add_argument calls.
The parser mirrors the original hand-written argparse interface so existing
cmd_* handlers continue to work with argparse.Namespace.
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

from ..tools.registry import ParamSpec, ToolDef, ToolRegistry

# ---------------------------------------------------------------------------
# Type mapping
# ---------------------------------------------------------------------------


def _to_argparse_kwargs(param: ParamSpec, name: str) -> dict[str, Any]:
    """Convert a ParamSpec to argparse add_argument kwargs."""
    kwargs: dict[str, Any] = {}

    # Help text
    if param.description:
        kwargs["help"] = param.description

    # Type (argparse type for CLI, JSON strings for complex types)
    if param.type == "boolean":
        kwargs["action"] = "store_true"
    elif param.type == "integer":
        kwargs["type"] = int
    elif param.type == "number":
        kwargs["type"] = float
    # array, object, any → string in CLI (handler parses JSON)

    # Choices
    if param.enum:
        kwargs["choices"] = param.enum

    # Default
    if param.default is not None:
        kwargs["default"] = param.default

    # Required non-positional args
    if param.required and not param.positional:
        kwargs["required"] = True

    return kwargs


# ---------------------------------------------------------------------------
# Parser builder
# ---------------------------------------------------------------------------


def build_parser_from_registry(registry: ToolRegistry) -> argparse.ArgumentParser:
    """Build the full CLI ArgumentParser from the tool registry."""

    parser = argparse.ArgumentParser(
        prog="soft-ue-cli",
        description=(
            "Control a running Unreal Engine game or editor via the SoftUEBridge C++ plugin.\n"
            "The plugin must be enabled and UE must be running before using any UE commands."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--server", metavar="URL", help="Bridge server URL override")
    parser.add_argument("--timeout", type=float, metavar="SEC",
                        help="HTTP request timeout in seconds (default: 30)")

    sub = parser.add_subparsers(dest="command", required=True)

    # --- Built-in commands (not in registry — CLI infrastructure) ---

    _add_setup_command(sub)
    _add_check_setup_command(sub)
    _add_status_command(sub)
    _add_skills_command(sub)
    _add_mcp_serve_command(sub)
    _add_inspect_uasset_command(sub)
    _add_diff_uasset_command(sub)
    _add_config_command(sub)

    # --- Tool registry commands ---

    for tool in registry.list_all():
        if tool.name in _BUILTIN_NAMES:
            continue
        _add_tool_subparser(sub, tool)

    return parser


_BUILTIN_NAMES = frozenset({
    "setup", "check-setup", "status", "skills", "mcp-serve",
    "inspect-uasset", "diff-uasset", "config",
})


def _add_tool_subparser(sub: argparse._SubParsersAction, tool: ToolDef) -> None:
    """Add one tool as a subparser."""
    p = sub.add_parser(
        tool.name,
        help=tool.description.split("\n")[0] if tool.description else tool.name,
        description=tool.description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    for name, param in tool.parameters.items():
        if param.cli_only is False and param.mcp_only:
            continue

        kwargs = _to_argparse_kwargs(param, name)

        if param.positional:
            if not param.required:
                kwargs["nargs"] = "?"
            p.add_argument(name, **kwargs)
        else:
            p.add_argument(f"--{name.replace('_', '-')}", dest=name, **kwargs)

    p.set_defaults(func=tool.handler)


# ---------------------------------------------------------------------------
# Built-in commands (infrastructure, not bridge tools)
# ---------------------------------------------------------------------------


def _add_setup_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "setup",
        help="Install SoftUEBridge plugin into a UE project.",
        description="Copies the SoftUEBridge C++ plugin into the project and enables it.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("project_path", nargs="?", default=None,
                   help="Path to UE project root (default: current directory)")
    p.add_argument("--plugin-src", metavar="PATH",
                   help="Path to SoftUEBridge plugin source")
    from ..__main__ import cmd_setup
    p.set_defaults(func=cmd_setup)


def _add_check_setup_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "check-setup",
        help="Verify plugin files, .uproject settings, and bridge reachability.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("project_path", nargs="?", default=None,
                   help="Path to UE project root (default: current directory)")
    from ..__main__ import cmd_check_setup
    p.set_defaults(func=cmd_check_setup)


def _add_status_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("status", help="Quick health check of the bridge server.")
    from ..__main__ import cmd_status
    p.set_defaults(func=cmd_status)


def _add_skills_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("skills", help="List or show LLM workflow skill prompts.")
    p.add_argument("skills_action", nargs="?", choices=["list"], default="list",
                   help="Action: list (default) to show all skills")
    p.add_argument("skill_name", nargs="?", help="Skill name to display")
    from ..__main__ import cmd_skills
    p.set_defaults(func=cmd_skills)


def _add_mcp_serve_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("mcp-serve", help="Start MCP server over stdio.")
    from ..__main__ import cmd_mcp_serve
    p.set_defaults(func=cmd_mcp_serve)


def _add_inspect_uasset_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "inspect-uasset",
        help="Parse a local .uasset file offline and display structured metadata.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("file_path", help="Path to the .uasset file")
    p.add_argument("--sections", default="summary",
                   help="Comma-separated sections: summary, properties, variables, functions, components, events, all")
    p.add_argument("--format", choices=["json", "table"], default="json",
                   help="Output format (default: json)")
    from ..__main__ import cmd_inspect_uasset
    p.set_defaults(func=cmd_inspect_uasset)


def _add_diff_uasset_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "diff-uasset",
        help="Diff two local .uasset files via offline inspection.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("left_file", help="Path to the first .uasset file")
    p.add_argument("right_file", help="Path to the second .uasset file")
    p.add_argument("--sections", default="summary",
                   help="Comma-separated sections to compare")
    p.add_argument("--format", choices=["json", "table"], default="json",
                   help="Output format (default: json)")
    from ..__main__ import cmd_diff_uasset
    p.set_defaults(func=cmd_diff_uasset)


def _add_config_command(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "config",
        help="Read, write, diff, and audit UE config files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--project", metavar="PATH",
                   help="Path to UE project root (auto-detected if omitted)")
    p.add_argument("--engine", metavar="PATH",
                   help="Path to UE engine root (optional, for layered config)")

    cfg_sub = p.add_subparsers(dest="config_action", required=True)

    # tree
    tree_p = cfg_sub.add_parser("tree", help="List config layers in hierarchical order")
    tree_p.add_argument("--format", dest="config_format",
                        choices=["ini", "xml", "project"],
                        help="Restrict to one format")
    tree_p.add_argument("--config-type", dest="config_type", default="Engine",
                        help="Config type: Engine, Game, Input, etc.")
    tree_p.add_argument("--exists-only", action="store_true",
                        help="Only show layers that exist on disk")
    tree_p.add_argument("--platform", help="Platform name for layered config")
    tree_p.set_defaults(func=_config_handler("cmd_config_tree"))

    # get
    get_p = cfg_sub.add_parser("get", help="Resolve a config key through the layer hierarchy")
    get_p.add_argument("key", nargs="?", help="Config key in [Section]Key format")
    get_p.add_argument("--source", choices=["ini", "xml", "project"],
                       help="Restrict to one source")
    get_p.add_argument("--layer", help="Read from a specific layer by name")
    get_p.add_argument("--trace", action="store_true",
                       help="Show every layer's contribution to the key")
    get_p.add_argument("--search", metavar="TEXT",
                       help="Search section headers and key names")
    get_p.add_argument("--config-type", dest="config_type", default="Engine",
                       help="Config type for INI lookups")
    get_p.add_argument("--platform", help="Platform name for layered config")
    get_p.set_defaults(func=_config_handler("cmd_config_get"))

    # set
    set_p = cfg_sub.add_parser("set", help="Write a config key to the project layer")
    set_p.add_argument("key", nargs="?", help="Config key in [Section]Key format")
    set_p.add_argument("value", nargs="?", help="New value")
    set_p.add_argument("--config-type", dest="config_type", default="Engine",
                       help="Config type for INI writes")
    set_p.add_argument("--platform", help="Platform name for layered config")
    set_p.set_defaults(func=_config_handler("cmd_config_set"))

    # diff
    diff_p = cfg_sub.add_parser("diff", help="Diff two config files or file sets")
    diff_p.add_argument("left", nargs="?", help="Left file or directory")
    diff_p.add_argument("right", nargs="?", help="Right file or directory")
    diff_p.add_argument("--format", choices=["ini", "xml"],
                        help="File format to compare")
    diff_p.add_argument("--config-type", dest="config_type", default="Engine",
                        help="Config type for layered diff")
    diff_p.add_argument("--platform", help="Platform name for layered config")
    diff_p.set_defaults(func=_config_handler("cmd_config_diff"))

    # audit
    audit_p = cfg_sub.add_parser("audit", help="Audit config for common issues")
    audit_p.add_argument("--config-type", dest="config_type", default="Engine",
                         help="Config type")
    audit_p.add_argument("--platform", help="Platform name")
    audit_p.set_defaults(func=_config_handler("cmd_config_audit"))

    from ..__main__ import cmd_config
    p.set_defaults(func=cmd_config)


def _config_handler(name: str):
    """Create a config handler that delegates to the main cmd_config with subcommand set."""
    from ..__main__ import cmd_config

    def handler(args: argparse.Namespace) -> None:
        args.config_action = name.replace("cmd_config_", "")
        cmd_config(args)

    return handler
