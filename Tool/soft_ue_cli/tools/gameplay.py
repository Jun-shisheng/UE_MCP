"""Gameplay tools — gameplay tags, scripting."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from ..cli.helpers import ensure_pie_running, parse_json_arg, print_json, run_tool
from .registry import ParamSpec, register

# ---------------------------------------------------------------------------
# Gameplay tags
# ---------------------------------------------------------------------------


@register(
    "request-gameplay-tag",
    "Request or create a gameplay tag in the project's tag registry.",
    params={
        "tag_name": ParamSpec(type="string", required=True, positional=True,
                              description="Gameplay tag name"),
    },
    category="gameplay",
)
def cmd_request_gameplay_tag(args: argparse.Namespace) -> None:
    print_json(run_tool("request-gameplay-tag", {"tag_name": args.tag_name}))


@register(
    "reload-gameplay-tags",
    "Reload the gameplay tag registry from disk.",
    params={},
    category="gameplay",
)
def cmd_reload_gameplay_tags(args: argparse.Namespace) -> None:
    print_json(run_tool("reload-gameplay-tags", {}))


# ---------------------------------------------------------------------------
# Python scripting
# ---------------------------------------------------------------------------

_SCRIPTS_DIR = Path.home() / ".soft-ue-bridge" / "scripts"
_VALID_SCRIPT_NAME_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
)


def _ensure_scripts_dir() -> Path:
    _SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    return _SCRIPTS_DIR


def _validate_script_name(name: str) -> None:
    if not name or not all(c in _VALID_SCRIPT_NAME_CHARS for c in name):
        print("error: script name must contain only letters, digits, hyphens, and underscores",
              file=sys.stderr)
        sys.exit(1)


@register(
    "run-python-script",
    "Run a Python script in the UE editor's Python environment.",
    params={
        "name": ParamSpec(type="string", description="Saved script name"),
        "script": ParamSpec(type="string", description="Inline Python source"),
        "script_path": ParamSpec(type="string", description="Path to a local .py file"),
        "python_paths": ParamSpec(type="string",
                                  description="Additional Python path entries"),
        "world": ParamSpec(type="string", enum=["editor", "pie"],
                           description="Target world"),
        "arguments": ParamSpec(type="object",
                               description="JSON arguments passed to the script"),
        "auto_start_pie": ParamSpec(type="boolean", description="Auto-start PIE"),
        "map": ParamSpec(type="string", description="Map path for auto-start"),
        "pie_timeout": ParamSpec(type="number", description="PIE start timeout"),
    },
    category="gameplay",
)
def cmd_run_python_script(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.name:
        _validate_script_name(args.name)
        dest = _ensure_scripts_dir() / f"{args.name}.py"
        if not dest.exists():
            print(f"error: script '{args.name}' not found", file=sys.stderr)
            sys.exit(1)
        arguments["script_path"] = str(dest.resolve())
    else:
        if args.script:
            arguments["script"] = args.script
        if args.script_path:
            script_path = Path(args.script_path).expanduser().resolve()
            if not script_path.exists():
                print(f"error: file not found: {args.script_path}", file=sys.stderr)
                sys.exit(1)
            arguments["script_path"] = str(script_path)
        if not arguments:
            print("error: provide --name, --script, or --script-path", file=sys.stderr)
            sys.exit(1)
    if args.python_paths:
        arguments["python_paths"] = args.python_paths
    if args.world:
        if args.world == "pie":
            ensure_pie_running(
                auto_start=args.auto_start_pie,
                map_path=args.map,
                timeout=args.pie_timeout,
                command_name="run-python-script",
            )
        arguments["world"] = args.world
    if args.arguments:
        arguments["arguments"] = parse_json_arg(args.arguments, "--arguments")
    print_json(run_tool("run-python-script", arguments))


@register(
    "save-script",
    "Save a Python script to the local script store for reuse.",
    params={
        "name": ParamSpec(type="string", required=True, positional=True,
                          description="Script name (letters, digits, hyphens, underscores)"),
        "script": ParamSpec(type="string", description="Inline Python source"),
        "script_path": ParamSpec(type="string", description="Path to a local .py file"),
    },
    category="gameplay",
)
def cmd_save_script(args: argparse.Namespace) -> None:
    if not args.script and not args.script_path:
        print("error: provide --script or --script-path", file=sys.stderr)
        sys.exit(1)
    if args.script and args.script_path:
        print("error: use --script or --script-path, not both", file=sys.stderr)
        sys.exit(1)
    _validate_script_name(args.name)
    if args.script:
        content = args.script
    else:
        src = Path(args.script_path)
        if not src.exists():
            print(f"error: file not found: {args.script_path}", file=sys.stderr)
            sys.exit(1)
        content = src.read_text(encoding="utf-8")
    dest = _ensure_scripts_dir() / f"{args.name}.py"
    dest.write_text(content, encoding="utf-8")
    print_json({"status": "ok", "name": args.name, "path": str(dest)})


@register(
    "list-scripts",
    "List saved Python scripts in the local script store.",
    params={},
    category="gameplay",
)
def cmd_list_scripts(args: argparse.Namespace) -> None:
    scripts = []
    if _SCRIPTS_DIR.exists():
        for f in sorted(_SCRIPTS_DIR.glob("*.py")):
            stat = f.stat()
            scripts.append({
                "name": f.stem,
                "path": str(f),
                "size": stat.st_size,
                "modified": time.strftime(
                    "%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime)
                ),
            })
    print_json({"scripts": scripts, "count": len(scripts)})


@register(
    "delete-script",
    "Delete a saved Python script from the local script store.",
    params={
        "name": ParamSpec(type="string", required=True, positional=True,
                          description="Script name to delete"),
    },
    category="gameplay",
)
def cmd_delete_script(args: argparse.Namespace) -> None:
    _validate_script_name(args.name)
    dest = _SCRIPTS_DIR / f"{args.name}.py"
    if not dest.exists():
        print(f"error: script '{args.name}' not found", file=sys.stderr)
        sys.exit(1)
    dest.unlink()
    print_json({"status": "ok", "name": args.name})
