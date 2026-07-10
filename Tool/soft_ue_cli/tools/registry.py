"""Tool registry — single source of truth for CLI and MCP tool definitions.

Each tool is defined once via ToolDef. The CLI layer generates argparse from it;
the MCP layer generates FastMCP tool signatures from it. No more argparse-introspection
hacks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal

# ---------------------------------------------------------------------------
# Parameter specification
# ---------------------------------------------------------------------------

ParamType = Literal["string", "integer", "number", "boolean", "array", "object", "any"]


@dataclass
class ParamSpec:
    """Describes a single tool parameter.

    Maps cleanly to JSON Schema (for MCP) and argparse add_argument (for CLI).
    """

    type: ParamType = "string"
    required: bool = False
    description: str = ""
    default: Any = None
    enum: list[str] | None = None
    # Positional in CLI (no --flag), keyword in MCP
    positional: bool = False
    # Only exposed in one interface
    mcp_only: bool = False
    cli_only: bool = False


# ---------------------------------------------------------------------------
# Tool definition
# ---------------------------------------------------------------------------

RunMode = Literal["bridge", "local", "hybrid"]


@dataclass
class ToolDef:
    """Complete definition of one tool.

    ``run_mode`` controls how the tool executes:
    - ``"bridge"`` — forwarded to the UE bridge via JSON-RPC (most tools)
    - ``"local"`` — runs client-side (offline parsing, setup, etc.)
    - ``"hybrid"`` — may use bridge if available, falls back to local (config)
    """

    name: str
    description: str
    parameters: dict[str, ParamSpec] = field(default_factory=dict)
    handler: Callable[..., Any] | None = None
    # Bridge tool name (defaults to ``name`` when run_mode is "bridge")
    bridge_tool: str | None = None
    run_mode: RunMode = "bridge"
    category: str = "general"


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


class ToolRegistry:
    """Collects and indexes all ToolDefs."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDef] = {}
        self._by_category: dict[str, list[ToolDef]] = {}

    def register(self, tool: ToolDef) -> ToolDef:
        self._tools[tool.name] = tool
        self._by_category.setdefault(tool.category, []).append(tool)
        return tool

    def get(self, name: str) -> ToolDef | None:
        return self._tools.get(name)

    def list_all(self) -> list[ToolDef]:
        return list(self._tools.values())

    def list_bridge(self) -> list[ToolDef]:
        return [t for t in self._tools.values() if t.run_mode == "bridge"]

    def list_local(self) -> list[ToolDef]:
        return [t for t in self._tools.values() if t.run_mode in ("local", "hybrid")]

    def list_category(self, category: str) -> list[ToolDef]:
        return self._by_category.get(category, [])

    @property
    def categories(self) -> list[str]:
        return sorted(self._by_category.keys())

    def __len__(self) -> int:
        return len(self._tools)

    def __iter__(self):
        return iter(self._tools.values())


# Global singleton
tool_registry = ToolRegistry()


def register(
    name: str,
    description: str,
    params: dict[str, ParamSpec] | None = None,
    *,
    bridge_tool: str | None = None,
    run_mode: RunMode = "bridge",
    category: str = "general",
):
    """Decorator to register a handler function as a tool."""

    def decorator(fn: Callable[..., Any]) -> ToolDef:
        tool = ToolDef(
            name=name,
            description=description,
            parameters=params or {},
            handler=fn,
            bridge_tool=bridge_tool,
            run_mode=run_mode,
            category=category,
        )
        tool_registry.register(tool)
        return tool

    return decorator
