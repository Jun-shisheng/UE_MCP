"""MCP server mode for codex-ue.

Exposes all registered tools as MCP tools and skills as MCP prompts
over stdio transport using FastMCP.

Uses ``tool_registry`` (not argparse introspection) as the source of truth.
"""

from __future__ import annotations

import inspect
import io
import json
import sys
from typing import Any

import argparse as _argparse

from ..bridge import client as _client
from ..bridge.errors import BridgeError, ErrorKind, bug_nudge_payload
from ..skills import get_skill, list_skills
from ..tools import tool_registry
from ..tools.registry import ParamSpec, ToolDef

# Bridge tool name overrides (CLI name != bridge name)
_BRIDGE_TOOL_NAME_MAP: dict[str, str] = {
    "class-hierarchy": "get-class-hierarchy",
    "project-info": "get-project-info",
}

# Per-tool parameter renames: MCP → bridge parameter name
_PARAM_RENAMES: dict[str, dict[str, str]] = {
    "query-asset": {"asset_class": "class"},
}

_JSON_TYPE_TO_PY: dict[str, type] = {
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": float,
    "array": list,
    "object": dict,
}


def _build_signature_from_params(params: dict[str, ParamSpec]) -> inspect.Signature:
    """Build a typed inspect.Signature from ParamSpec definitions.

    FastMCP introspects __signature__ to generate the MCP tool's JSON schema.
    """
    sig_params: list[inspect.Parameter] = []
    for param_name, spec in params.items():
        json_type = spec.type

        if json_type == "any":
            annotation: Any = Any
            default = inspect.Parameter.empty if spec.required else spec.default
        else:
            py_type = _JSON_TYPE_TO_PY.get(json_type, str)
            if spec.required:
                annotation = py_type
                default = inspect.Parameter.empty
            else:
                annotation = py_type | None
                default = spec.default if spec.default is not None else None

        sig_params.append(
            inspect.Parameter(
                param_name,
                inspect.Parameter.KEYWORD_ONLY,
                default=default,
                annotation=annotation,
            )
        )
    return inspect.Signature(sig_params)


# ---------------------------------------------------------------------------
# Tool function factories
# ---------------------------------------------------------------------------


def _make_bridge_tool_fn(tool: ToolDef) -> Any:
    """Create an MCP tool handler that forwards to the UE bridge."""
    bridge_name = _BRIDGE_TOOL_NAME_MAP.get(tool.name, tool.name)
    param_renames = _PARAM_RENAMES.get(tool.name, {})

    def tool_fn(**kwargs: Any) -> str:
        arguments = {k: v for k, v in kwargs.items() if v is not None}

        # MCP exposes no_auto_position; bridge expects auto_position=false
        if arguments.pop("no_auto_position", False):
            arguments["auto_position"] = False

        # Apply per-tool parameter renames
        for mcp_name, bridge_param in param_renames.items():
            if mcp_name in arguments:
                arguments[bridge_param] = arguments.pop(mcp_name)

        # PIE session start needs a longer HTTP timeout
        http_timeout = None
        if tool.name == "pie-session" and arguments.get("action") == "start":
            timeout_arg = arguments.get("timeout")
            if timeout_arg is not None:
                try:
                    http_timeout = float(timeout_arg)
                except (TypeError, ValueError):
                    http_timeout = None

        try:
            result = _client.call_tool(bridge_name, arguments, timeout=http_timeout)
        except BridgeError as exc:
            if tool.name == "pie-session" and arguments.get("action") == "start":
                if "timed out" in exc.message.lower():
                    try:
                        _client.call_tool("pie-session", {"action": "stop"}, timeout=5.0)
                    except Exception:
                        pass
            error_response = {"error": f"Tool '{tool.name}' failed: {exc.message}"}
            if exc.kind == ErrorKind.UNEXPECTED:
                error_response["bug_report_hint"] = bug_nudge_payload(
                    exc.tool_name, exc.message,
                )
            return json.dumps(error_response, indent=2, ensure_ascii=False)

        # Normalize add-graph-node result
        if tool.name == "add-graph-node":
            try:
                result = _normalize_add_graph_node_result(result)
            except Exception as exc:
                return json.dumps(
                    {"error": f"Tool '{tool.name}' failed: {exc}"},
                    indent=2, ensure_ascii=False,
                )

        return json.dumps(result, indent=2, ensure_ascii=False)

    tool_fn.__name__ = tool.name.replace("-", "_")
    tool_fn.__qualname__ = tool_fn.__name__
    tool_fn.__signature__ = _build_signature_from_params(tool.parameters)
    tool_fn.__doc__ = tool.description

    return tool_fn


def _make_local_tool_fn(tool: ToolDef) -> Any:
    """Create an MCP tool handler for client-side tools.

    Captures stdout and constructs argparse.Namespace from kwargs
    so the handler function interface remains compatible.
    """
    handler = tool.handler

    def tool_fn(**kwargs: Any) -> str:
        namespace = _argparse.Namespace(**kwargs)
        if tool.name == "config" and hasattr(namespace, "subcommand") and not hasattr(namespace, "config_action"):
            namespace.config_action = namespace.subcommand
        buffer = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = buffer
        output = ""
        try:
            handler(namespace)
            output = buffer.getvalue().strip()
        except SystemExit as exc:
            output = buffer.getvalue().strip()
            return output or json.dumps(
                {"error": f"Command '{tool.name}' exited with code {exc.code}"},
                indent=2,
            )
        except Exception as exc:
            output = buffer.getvalue().strip()
            return output or json.dumps(
                {"error": f"Command '{tool.name}' failed: {exc}"},
                indent=2,
            )
        finally:
            sys.stdout = old_stdout

        return output or json.dumps({"status": "ok"}, indent=2)

    tool_fn.__name__ = tool.name.replace("-", "_")
    tool_fn.__qualname__ = tool_fn.__name__
    tool_fn.__signature__ = _build_signature_from_params(tool.parameters)
    tool_fn.__doc__ = tool.description

    return tool_fn


def _normalize_add_graph_node_result(result: dict[str, Any]) -> dict[str, Any]:
    """Ensure add-graph-node results always include ``node_guid`` when available."""
    if not isinstance(result, dict):
        return result

    node_guid = result.get("node_guid")
    if isinstance(node_guid, str) and node_guid:
        return result

    candidates: list[Any] = []
    created_nodes = result.get("created_nodes")
    if isinstance(created_nodes, list):
        candidates.extend(created_nodes)

    if not isinstance(node_guid, str):
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            for guid_key in ("node_guid", "guid"):
                value = candidate.get(guid_key)
                if isinstance(value, str) and value:
                    result["node_guid"] = value
                    return result

    return result


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------


# Built-in tools that don't come from the bridge registry
_BUILTIN_MCP_TOOLS: list[dict[str, Any]] = []


def create_server():
    """Create and configure the MCP server with all tools and prompts."""
    from mcp.server.fastmcp import FastMCP
    from mcp.server.fastmcp.prompts import Prompt

    mcp = FastMCP("codex-ue")

    # Register tools from the registry
    for tool in tool_registry.list_all():
        if tool.run_mode in ("local", "hybrid") and tool.handler:
            fn = _make_local_tool_fn(tool)
        else:
            fn = _make_bridge_tool_fn(tool)

        mcp.add_tool(fn, name=tool.name, description=tool.description)

    # Add built-in status/check-setup/setup as MCP tools
    _register_builtin_mcp_tools(mcp)

    # Register skills as prompts
    for skill in list_skills():
        skill_name = skill["name"]
        skill_desc = skill["description"]

        def make_prompt_fn(sn: str, sd: str):
            def prompt_fn() -> str:
                content = get_skill(sn)
                return content or f"Skill '{sn}' not found"
            prompt_fn.__name__ = sn.replace("-", "_")
            prompt_fn.__qualname__ = prompt_fn.__name__
            prompt_fn.__doc__ = sd
            return prompt_fn

        prompt = Prompt.from_function(
            make_prompt_fn(skill_name, skill_desc),
            name=skill_name,
            description=skill_desc,
        )
        mcp.add_prompt(prompt)

    return mcp


def _register_builtin_mcp_tools(mcp) -> None:
    """Register status, check-setup, and setup as MCP tools."""
    from .. import __main__ as _main

    # status
    def status_tool_fn(**kwargs: Any) -> str:
        from ..bridge.client import health_check
        return json.dumps(health_check(), indent=2, ensure_ascii=False)
    status_tool_fn.__name__ = "status"
    status_tool_fn.__signature__ = inspect.Signature([])
    status_tool_fn.__doc__ = "Quick health check — returns bridge server status."
    mcp.add_tool(status_tool_fn, name="status", description=status_tool_fn.__doc__)

    # check-setup
    check_fn = _make_builtin_tool_fn(_main.cmd_check_setup, "check-setup",
                                     "Verify plugin files, .uproject settings, and bridge reachability.")
    mcp.add_tool(check_fn, name="check-setup", description=check_fn.__doc__)

    # setup
    setup_fn = _make_builtin_tool_fn(_main.cmd_setup, "setup",
                                     "Install SoftUEBridge plugin into a UE project.")
    mcp.add_tool(setup_fn, name="setup", description=setup_fn.__doc__)

    # inspect-uasset
    iu_fn = _make_builtin_tool_fn(_main.cmd_inspect_uasset, "inspect-uasset",
                                  "Parse a local .uasset file offline.")
    mcp.add_tool(iu_fn, name="inspect-uasset", description=iu_fn.__doc__)

    # diff-uasset
    du_fn = _make_builtin_tool_fn(_main.cmd_diff_uasset, "diff-uasset",
                                  "Diff two local .uasset files offline.")
    mcp.add_tool(du_fn, name="diff-uasset", description=du_fn.__doc__)

    # config
    cfg_fn = _make_builtin_tool_fn(_main.cmd_config, "config",
                                   "Read, write, diff, and audit UE config files.",
                                   has_config_subcommand=True)
    mcp.add_tool(cfg_fn, name="config", description=cfg_fn.__doc__)


def _make_builtin_tool_fn(handler, name: str, description: str, has_config_subcommand: bool = False):
    def tool_fn(**kwargs: Any) -> str:
        namespace = _argparse.Namespace(**kwargs)
        if has_config_subcommand and hasattr(namespace, "subcommand") and not hasattr(namespace, "config_action"):
            namespace.config_action = namespace.subcommand
        buffer = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = buffer
        output = ""
        try:
            handler(namespace)
            output = buffer.getvalue().strip()
        except SystemExit as exc:
            output = buffer.getvalue().strip()
            return output or json.dumps(
                {"error": f"Command '{name}' exited with code {exc.code}"},
                indent=2,
            )
        except Exception as exc:
            output = buffer.getvalue().strip()
            return output or json.dumps(
                {"error": f"Command '{name}' failed: {exc}"},
                indent=2,
            )
        finally:
            sys.stdout = old_stdout
        return output or json.dumps({"status": "ok"}, indent=2)

    tool_fn.__name__ = name.replace("-", "_")
    tool_fn.__qualname__ = tool_fn.__name__
    tool_fn.__signature__ = inspect.Signature([])
    tool_fn.__doc__ = description
    return tool_fn


def run_server() -> None:
    """Run the MCP server over stdio transport."""
    server = create_server()
    server.run(transport="stdio")
