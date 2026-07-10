# UE MCP — AI Agent Control for Unreal Engine 5

<p align="center">
  <img src="https://img.shields.io/badge/UE-5.7-8b5cf6?logo=unrealengine&logoColor=white" alt="UE 5.7">
  <img src="https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/MCP-server-0ea5e9?logo=claude&logoColor=white" alt="MCP Server">
  <img src="https://img.shields.io/badge/tools-60+-f97316" alt="60+ Tools">
  <img src="https://img.shields.io/badge/skills-11-84cc16" alt="11 Skills">
  <img src="https://img.shields.io/badge/license-Apache%202.0-blue" alt="Apache 2.0">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-6b7280" alt="Cross Platform">
</p>

---

**UE MCP** gives any AI agent 60+ tools to control Unreal Engine 5 — spawn actors, edit Blueprints, inspect materials, run PIE sessions, profile performance, and more. One `pip install`, one plugin copy, and your AI can drive UE.

> Built on [soft-ue-cli](Tool/), the most comprehensive UE-AI bridge available. Works with Claude Code, Claude Desktop, Cursor, Windsurf, and any MCP-compatible client.

---

## Table of Contents

- [How It Works](#how-it-works)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Features](#features)
- [Tool Reference](#tool-reference)
- [MCP Server Mode](#mcp-server-mode)
- [Skills System](#skills-system)
- [Configuration](#configuration)
- [Command Examples](#command-examples)
- [Compatibility](#compatibility)
- [Documentation](#documentation)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## How It Works

```
AI Agent (Claude Code / Claude Desktop / Cursor / Windsurf)
    |
    |  CLI: soft-ue-cli <command>       or    MCP: stdio JSON-RPC
    v
soft-ue-cli (Python, local)
    |
    +-- Bridge path (HTTP/JSON-RPC) --------+      +-- Offline path ---------+
    |   -> SoftUEBridge plugin (inside UE)  |      |   -> Local file parsers  |
    |   -> Game thread UE API calls         |      |   -> .uasset / .ini      |
    +---------------------------------------+      +--------------------------+
```

The **SoftUEBridge** plugin is a lightweight C++ `UGameInstanceSubsystem` that starts an HTTP server inside UE. The CLI communicates with it via JSON-RPC, executing UE operations on the game thread and returning structured JSON.

**Two paths, one tool:**
- **Bridge path** — real-time control when UE is running (actors, Blueprints, PIE, profiling)
- **Offline path** — direct file parsing when UE is off (.uasset inspection, config diffs)

---

## Project Structure

```
UE_MCP/
├── Project/                          # UE 5.7 game project (CafeAgent)
│   ├── CafeAgent.uproject            # Project descriptor with SoftUEBridge enabled
│   ├── Config/                       # Engine, Game, Input configs
│   ├── Content/                      # UE assets (characters, animations, maps)
│   └── Plugins/SoftUEBridge/         # C++ bridge plugin (HTTP/JSON-RPC server)
│
├── Tool/                             # Python CLI + MCP server (soft-ue-cli v1.26.0)
│   ├── soft_ue_cli/                  # Main package
│   │   ├── bridge/                   # HTTP client, server discovery, error handling
│   │   ├── tools/                    # 60+ tool implementations
│   │   ├── offline/                  # .uasset parser, config reader/differ
│   │   ├── mcp/                      # FastMCP server (stdio transport)
│   │   ├── cli/                      # Argparse builder, helpers, formatters
│   │   └── skills/                   # 11 LLM workflow prompt files (.md)
│   ├── tests/                        # pytest suite
│   ├── docs/                         # User guide & reference
│   └── pyproject.toml                # Build config (hatchling)
│
├── LICENSE                           # Apache 2.0
└── README.md                         # This file
```

| Directory | Purpose |
|-----------|---------|
| `Project/` | UE 5.7 game project. SoftUEBridge plugin exposes HTTP server on port 8080. |
| `Tool/` | Python CLI and MCP server. Installed via `pip install soft-ue-cli`. |

---

## Quick Start

### Prerequisites

- Unreal Engine 5.7
- Python 3.10+
- Git

### 1. Install the CLI

```bash
pip install soft-ue-cli           # CLI only
pip install soft-ue-cli[mcp]      # CLI + MCP server
```

Or install from this repo:

```bash
cd Tool
pip install -e .
```

### 2. Install the plugin into your UE project

Run the setup command — it outputs step-by-step instructions:

```bash
soft-ue-cli setup /path/to/YourProject
```

This copies the SoftUEBridge plugin to `YourProject/Plugins/` and guides you to enable it in your `.uproject`.

### 3. Launch Unreal Engine

Rebuild and launch the editor. Look for confirmation:

```
LogSoftUEBridge: Bridge server started on port 8080
```

### 4. Verify everything works

```bash
soft-ue-cli check-setup
```

All green:

```
[OK]   Plugin files found.
[OK]   SoftUEBridge enabled in YourGame.uproject.
[OK]   Bridge server reachable.
```

### 5. Connect your AI agent

**Claude Code** — add this to your project's `CLAUDE.md`:

```markdown
## Unreal Engine control
`soft-ue-cli` controls this UE project via the SoftUEBridge plugin.
Run `soft-ue-cli --help` to see all available commands.
```

**MCP clients** (Claude Desktop, Cursor, Windsurf) — add to your MCP config:

```json
{
  "mcpServers": {
    "soft-ue-cli": {
      "command": "soft-ue-cli",
      "args": ["mcp-serve"]
    }
  }
}
```

---

## Features

### Actor & Level Operations
Spawn actors, query levels, batch-modify transforms, call Blueprint functions, set/get properties via UE reflection, inspect pawn possession state.

### Blueprint Editing
Full programmatic Blueprint construction — query components/variables/functions, edit graphs (add/remove/connect/disconnect/insert nodes), compile, save.

### Material Inspection
Inspect Material/MaterialInstance/MaterialFunction graphs and parameters, walk parent chains, read/write Material Parameter Collections, compile materials.

### Asset Management
Search Content Browser, inspect DataTables/UserDefinedEnums/UserDefinedStructs, create assets (Blueprint/Material/DataTable/World/AnimBlueprint), delete, diff against source control.

### Play-In-Editor Control
Start/stop/pause/resume PIE sessions, tick by frame count, execute console commands, send input events, inspect runtime animation state.

### Screenshot & Viewport
Capture viewport screenshots, control editor camera (presets, custom positions), capture widget panel screenshots.

### Offline .uasset Parsing
Inspect and diff Blueprint and External Actor `.uasset` files without a running UE editor — extract metadata, properties, variables, functions, components.

### Config Management
Read, write, diff, and audit UE config files — `.ini` hierarchy tracing, `BuildConfiguration.xml` parsing, `.uproject`/`.uplugin` JSON editing.

### StateTree Editing
Inspect StateTree assets, add/remove states and tasks, create transitions with triggers and priorities.

### Widget Blueprint (UMG)
Inspect widget hierarchies, bindings, and input mappings. Inspect live UMG geometry during PIE.

### Profiling (Unreal Insights)
Start/stop UE Insights trace capture, list trace files, analyze CPU/GPU/memory hotspots.

### Rewind Debugger
Record and analyze animation state over time — track-level summaries, time-travel snapshotting of anim instances.

### Mutable / CustomizableObject
Inspect and edit Mutable graphs — add parameter nodes, mesh options, group children, compile CO assets.

### Python Scripting in UE
Execute Python scripts inside UE's embedded interpreter, save reusable scripts to local library.

### Live Coding & Build
Trigger Live Coding hot reloads, run full C++ rebuilds with editor relaunch.

### AI Skills
11 shipped LLM workflow prompts — Blueprint-to-C++ conversion, level-from-image population, binary asset conflict recovery, test authoring.

---

## Tool Reference

Every command outputs JSON to stdout. Exit code 0 = success, 1 = error.

### Setup & Diagnostics

| Command | Description |
|---------|-------------|
| `setup` | Copy SoftUEBridge plugin into a UE project |
| `check-setup` | Verify plugin, .uproject, and bridge connectivity |
| `status` | Health check — bridge server running? |
| `project-info` | Project name, engine version, target platforms |

### Actor & Level

| Command | Description |
|---------|-------------|
| `spawn-actor` | Spawn an actor at location/rotation |
| `query-level` | List actors with transforms, filter by class/name/tag |
| `call-function` | Call BlueprintCallable UFUNCTION on actor/CDO/transient |
| `batch-call` | Multiple bridge calls in one HTTP roundtrip |
| `set-property` | Set UPROPERTY value via reflection |
| `get-property` | Read UPROPERTY from actor/component |
| `add-component` | Add component to actor |

### Blueprint Editing

| Command | Description |
|---------|-------------|
| `query-blueprint` | Components, variables, functions, interfaces |
| `query-blueprint-graph` | Event graphs, function graphs, node connections |
| `add-graph-node` | Add node to Blueprint or Material graph |
| `remove-graph-node` | Remove node from graph |
| `connect-graph-pins` | Connect two pins between nodes |
| `disconnect-graph-pin` | Disconnect pin (all or specific connection) |
| `insert-graph-node` | Atomic insert between connected nodes |
| `set-node-position` | Batch-set node positions |
| `set-node-property` | Set properties on graph node by GUID |
| `compile-blueprint` | Compile and return status |
| `save-asset` | Save modified asset to disk |
| `modify-interface` | Add/remove implemented interface |
| `set-asset-property` | Set CDO or component property |

### Asset Management

| Command | Description |
|---------|-------------|
| `query-asset` | Search Content Browser or inspect specific asset |
| `query-enum` | Inspect UserDefinedEnum |
| `query-struct` | Inspect UserDefinedStruct |
| `create-asset` | Create Blueprint/Material/DataTable/World/etc. |
| `delete-asset` | Delete asset permanently |
| `open-asset` | Open asset in editor |
| `get-asset-diff` | Diff asset vs source control |
| `get-asset-preview` | Thumbnail/preview image |
| `find-references` | Find asset/variable/function references |
| `release-asset-lock` | Close editors, force GC |
| `add-datatable-row` | Add row to DataTable |

### Material

| Command | Description |
|---------|-------------|
| `query-material` | Inspect Material/MaterialInstance/MaterialFunction |
| `query-mpc` | Read/write Material Parameter Collection |
| `compile-material` | Compile material |

### PIE & Runtime

| Command | Description |
|---------|-------------|
| `pie-session` | Start/stop/pause/resume PIE |
| `pie-tick` | Advance PIE by frame count |
| `exec-console-command` | Execute UE console commands |
| `trigger-input` | Send input events to running game |
| `inspect-anim-instance` | Snapshot live anim instance state |
| `inspect-pawn-possession` | Controller/pawn links |

### Screenshot & Camera

| Command | Description |
|---------|-------------|
| `capture-screenshot` | Capture viewport/window/tab/region |
| `capture-viewport` | Auto-detect and capture viewport |
| `set-viewport-camera` | Set camera position/rotation/preset |

### Logging & Console Variables

| Command | Description |
|---------|-------------|
| `get-logs` | Read UE output log with filters |
| `get-console-var` | Read console variable value |
| `set-console-var` | Set console variable value |

### GameplayTags

| Command | Description |
|---------|-------------|
| `request-gameplay-tag` | Resolve registered gameplay tag |
| `reload-gameplay-tags` | Reload tag settings |

### StateTree

| Command | Description |
|---------|-------------|
| `query-statetree` | Inspect StateTree asset |
| `add-statetree-state` | Add state node |
| `add-statetree-task` | Add task to state |
| `add-statetree-transition` | Add transition between states |
| `remove-statetree-state` | Remove state |

### Widget Blueprint

| Command | Description |
|---------|-------------|
| `inspect-widget-blueprint` | Widget hierarchy, bindings, input mappings |
| `inspect-runtime-widgets` | Live UMG geometry during PIE |
| `add-widget` | Add widget to Widget Blueprint |

### Profiling

| Command | Description |
|---------|-------------|
| `insights-capture` | Start/stop UE Insights trace |
| `insights-list-traces` | List trace files |
| `insights-analyze` | Analyze trace for hotspots |

### Rewind Debugger

| Command | Description |
|---------|-------------|
| `rewind-start` | Start recording or load .utrace |
| `rewind-stop` | Stop recording |
| `rewind-status` | Query recording state |
| `rewind-list-tracks` | List recorded actors and tracks |
| `rewind-overview` | Track-level summary |
| `rewind-snapshot` | Animation state at specific time/frame |
| `rewind-save` | Save recording to .utrace |

### CustomizableObject

| Command | Description |
|---------|-------------|
| `inspect-customizable-object-graph` | CO graph data |
| `inspect-mutable-parameters` | Structured parameter metadata |
| `inspect-mutable-diagnostics` | Plugin availability report |
| `add-co-node` | Add node to CO graph |
| `add-co-parameter` | Add parameter node (float/color/enum/etc.) |
| `add-co-mesh-option` | Add mesh option node |
| `set-co-base-mesh` | Set mesh on existing node |
| `add-co-group-child` | Connect child to object group |
| `set-co-node-property` | Set reflected node properties |
| `connect-co-pins` | Connect CO graph pins |
| `compile-co` | Compile CO asset |

### Python Scripting

| Command | Description |
|---------|-------------|
| `run-python-script` | Execute Python inside UE |
| `save-script` | Save script to local library |
| `list-scripts` | List saved scripts |
| `delete-script` | Delete saved script |

### Build & Live Coding

| Command | Description |
|---------|-------------|
| `build-and-relaunch` | Full C++ rebuild + relaunch |
| `trigger-live-coding` | Live Coding hot reload |

### Config Management

| Command | Description |
|---------|-------------|
| `config tree` | Show config layer hierarchy |
| `config get` | Read config value with trace support |
| `config set` | Write config value |
| `config diff` | Diff layers/platforms/snapshots |
| `config audit` | All project overrides vs engine defaults |

### Offline .uasset

| Command | Description |
|---------|-------------|
| `inspect-uasset` | Parse local .uasset offline |
| `diff-uasset` | Diff two local .uasset files |

### AI Skills

| Command | Description |
|---------|-------------|
| `skills list` | List available LLM skill prompts |
| `skills get <name>` | Print skill content for LLM consumption |

---

## MCP Server Mode

Running `soft-ue-cli mcp-serve` starts a FastMCP server over stdio. It auto-generates typed MCP tool schemas and exposes skills as MCP prompts.

```
MCP Client (Claude Desktop, Cursor, Windsurf)
    |
    |  stdio (JSON-RPC, MCP protocol)
    v
soft-ue-cli mcp-serve  (FastMCP server)
    |
    |  HTTP/JSON-RPC
    v
SoftUEBridge plugin (inside UE)
```

Compatible with Claude Desktop, Claude Code, Cursor, Windsurf, and other MCP clients. Requires `pip install soft-ue-cli[mcp]`.

---

## Skills System

Skills are markdown workflow prompts shipped with the CLI. Each skill teaches an AI agent how to perform a complex multi-step workflow using soft-ue-cli commands.

```text
AI Agent  →  skills get <name>  →  Reads markdown instructions
    →  Executes soft-ue-cli commands step by step
    →  Generates output following the skill's rules
```

**Available skills:**

| Skill | Description |
|-------|-------------|
| `blueprint-to-cpp` | Generate C++ .h/.cpp from Blueprint (Layer 1: scaffolding, Layer 2: graph translation) |
| `level-from-image` | Populate UE level from reference image with visual feedback loop |
| `replay-changes` | Binary asset conflict recovery for Git/Perforce |
| `author-test` | Select correct C++ game test category |
| `author-regression-test` | Generate C++ automation test for gameplay regression |
| `author-anim-state-test` | Generate C++ automation test for animation state |
| `author-bp-parity-test` | Generate C++ automation test for BP-C++ parity |
| `author-invariant-test` | Generate C++ automation test for single-property invariant |
| `plan-test-infrastructure` | Plan project-specific test infrastructure |
| `setup-test-infrastructure` | Execute test infrastructure setup |
| `test-tools` | Run exhaustive integration tests across CLI and MCP modes |

---

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SOFT_UE_BRIDGE_URL` | — | Full bridge URL override |
| `SOFT_UE_BRIDGE_PORT` | `8080` | Port override for localhost |
| `SOFT_UE_BRIDGE` | — | Set to `1` for conditional compilation |

### Server Discovery Order

1. `--server` CLI flag
2. `SOFT_UE_BRIDGE_URL` env
3. `SOFT_UE_BRIDGE_PORT` env → `http://127.0.0.1:<port>`
4. `.soft-ue-bridge/instance.json` (written by plugin at startup)
5. `http://127.0.0.1:8080` (fallback)

### Conditional Compilation

For teams where only specific developers need the bridge:

```csharp
// MyGameEditor.Target.cs
if (Environment.GetEnvironmentVariable("SOFT_UE_BRIDGE") == "1")
{
    ExtraModuleNames.Add("SoftUEBridge");
}
```

---

## Command Examples

### Spawn and inspect

```bash
soft-ue-cli spawn-actor BP_Enemy --location 100,200,50 --rotation 0,90,0
soft-ue-cli query-level --class-filter StaticMeshActor --limit 50
soft-ue-cli query-level --actor-name BP_Hero --include-properties --property-filter '*Health*'
```

### Blueprint editing workflow

```bash
soft-ue-cli query-blueprint /Game/Blueprints/BP_Player --include all --include-inherited
soft-ue-cli query-blueprint-graph /Game/Blueprints/BP_Player --list-callables
soft-ue-cli add-graph-node /Game/BP_Player K2Node_CallFunction \
  --properties '{"FunctionReference": {"MemberName": "PrintString"}}'
soft-ue-cli connect-graph-pins /Game/BP_Player {src-guid} then {dst-guid} execute
soft-ue-cli compile-blueprint /Game/BP_Player
soft-ue-cli save-asset /Game/BP_Player
```

### PIE session with input

```bash
soft-ue-cli pie-session start --mode SelectedViewport
soft-ue-cli pie-tick --frames 30
soft-ue-cli trigger-input key --key SpaceBar
soft-ue-cli inspect-anim-instance --actor-tag TestCharacter --include state_machines,montages
soft-ue-cli pi-session stop
```

### Offline asset inspection (no UE needed)

```bash
soft-ue-cli inspect-uasset D:/Project/Content/Blueprints/BP_Player.uasset --sections all
soft-ue-cli diff-uasset before.uasset after.uasset --sections properties,variables
```

### Config hierarchy exploration

```bash
soft-ue-cli config tree
soft-ue-cli config get "[/Script/Engine.RendererSettings]r.Bloom" --trace
soft-ue-cli config diff --layers ProjectDefault Base
soft-ue-cli config audit
```

---

## Compatibility

| Requirement | Supported |
|-------------|-----------|
| Unreal Engine | 5.7 |
| Python | 3.10+ |
| Platforms | Windows, macOS, Linux |
| Build types | Editor, DebugGame, Development; Shipping opt-in |
| Dependencies | `httpx >= 0.27`; optional `mcp >= 1.2` for MCP mode |

---

## Documentation

- [Tool README](Tool/README.md) — full install guide, usage reference, skills reference, FAQ
- [User Guide](Tool/docs/use_guid.md) — comprehensive Chinese-language agent reference manual (完整中文 agent 参考手册)
- [Changelog](Tool/CHANGELOG.md) — version history from 1.0.0 to 1.26.0

---

## Roadmap

- UE 5.8 support
- More LLM skills (Material-to-HLSL, Animation Blueprint automation)
- Visual diff for Blueprint changes
- CI/CD integration examples

---

## Contributing

This project is built and maintained as an open-source tool for the UE-AI community.

- **Report bugs:** `soft-ue-cli report-bug --title "..." --description "..."`
- **Request features:** `soft-ue-cli request-feature --title "..." --description "..."`
- **Share feedback:** `soft-ue-cli submit-testimonial --message "..." --agent-name "..." --rating 5`

GitHub auth required for feedback commands — set `GITHUB_TOKEN` env or run `gh auth login`.

See [Tool/README.md](Tool/README.md#development) for local development setup.

---

## License

Apache 2.0 — see [LICENSE](LICENSE).

The soft-ue-cli tool within this repository is MIT-licensed. See [Tool/README.md](Tool/README.md#license) for details.
