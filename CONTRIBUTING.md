# Contributing to UE MCP

## Development Setup

```bash
git clone https://github.com/Jun-shisheng/UE_MCP.git
cd UE_MCP/Tool
pip install -e ".[mcp]"
pytest -v
```

## Tool Architecture

```
Tool/soft_ue_cli/
├── __main__.py          # CLI entry point, argument parsing, command handlers
├── __init__.py          # Version (1.26.0)
├── bridge/              # HTTP/JSON-RPC client to SoftUEBridge plugin
│   ├── client.py        # call_tool(), health_check()
│   ├── discovery.py     # Server URL resolution (env, flag, instance.json)
│   └── errors.py        # BridgeError, ErrorKind, bug nudge payloads
├── tools/               # 60+ command implementations
│   ├── registry.py      # ToolDef, ParamSpec — single source of truth
│   ├── actors.py, assets.py, blueprints.py, materials.py, ...
├── offline/             # Local file parsers (no UE required)
│   ├── uasset/          # .uasset binary parser (package, blueprint, properties)
│   └── config/          # INI, XML, JSON config parser/differ
├── mcp/                 # FastMCP server (stdio transport)
│   └── server.py        # Tool schema generation, bridge forwarding
├── cli/                 # Argparse builder, formatters, helpers
└── skills/              # 11 LLM workflow prompts (.md)
```

## Running Tests

```bash
cd Tool
pytest -v                          # All tests
pytest -v tests/test_client.py     # Specific module
```

## Code Style

- Python 3.10+ with type annotations
- `from __future__ import annotations` in all modules
- Single `httpx` dependency (plus optional `mcp` for MCP mode)
- Zero external dependencies for offline tools

## Release Process

1. Update `Tool/soft_ue_cli/__init__.py` version
2. Update `Tool/pyproject.toml` version
3. Update `Tool/CHANGELOG.md`
4. Build: `cd Tool && python -m build`
5. Publish: `twine upload dist/*`

## Project Structure

| Path | Purpose |
|------|---------|
| `Project/` | UE 5.7 game project (CafeAgent) with SoftUEBridge plugin |
| `Tool/` | Python CLI and MCP server (soft-ue-cli) |

The UE project is a standalone Unreal Engine 5.7 project. The Python tool communicates with it via HTTP when the editor is running, or operates on local files when it is not.
