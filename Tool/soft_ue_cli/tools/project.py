"""Project tools — info, build, live coding."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from ..cli.helpers import print_json, run_tool
from .registry import ParamSpec, register


@register(
    "get-project-info",
    "Get information about the current UE project.",
    params={
        "section": ParamSpec(type="string",
                             description="Specific section to return"),
    },
    bridge_tool="get-project-info",
    category="project",
)
def cmd_project_info(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.section:
        arguments["section"] = args.section
    print_json(run_tool("get-project-info", arguments))


@register(
    "build-and-relaunch",
    "Build the project and relaunch the editor.",
    params={
        "config": ParamSpec(type="string", description="Build configuration"),
        "skip_relaunch": ParamSpec(type="boolean",
                                   description="Build only, don't relaunch"),
        "wait": ParamSpec(type="boolean",
                          description="Wait for build and relaunch to complete"),
    },
    category="project",
)
def cmd_build_and_relaunch(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if args.config:
        arguments["build_config"] = args.config
    if args.skip_relaunch:
        arguments["skip_relaunch"] = True
    result = run_tool("build-and-relaunch", arguments)

    if not args.wait:
        print_json(result)
        return

    _wait_for_build_and_relaunch(result, skip_relaunch=args.skip_relaunch)


def _wait_for_build_and_relaunch(
    initiation_result: dict,
    *,
    skip_relaunch: bool,
    poll_interval: float = 3.0,
    build_timeout: float = 600.0,
    relaunch_timeout: float = 120.0,
) -> None:
    from ..bridge.client import health_check

    status_path = Path(initiation_result.get("build_status_path", ""))
    log_path = Path(initiation_result.get("build_log_path", ""))

    if not status_path.name:
        print_json(initiation_result)
        return

    project = initiation_result.get("project", "")
    print(f"Build initiated for {project}. Waiting for completion...", file=sys.stderr)

    # Phase 1: wait for build
    start = time.monotonic()
    build_status: dict = {}
    while time.monotonic() - start < build_timeout:
        time.sleep(poll_interval)
        if status_path.exists():
            try:
                build_status = json.loads(status_path.read_text().strip())
            except (json.JSONDecodeError, OSError):
                continue
            break
    else:
        print(f"error: build did not finish within {build_timeout:.0f}s", file=sys.stderr)
        sys.exit(1)

    build_elapsed = time.monotonic() - start
    build_success = build_status.get("success", False)

    if not build_success:
        errors = ""
        if log_path.exists():
            try:
                errors = log_path.read_text(errors="replace")
            except OSError:
                pass
        result: dict = {
            "success": False,
            "status": "build_failed",
            "exit_code": build_status.get("exit_code", 1),
            "build_time_seconds": round(build_elapsed, 1),
            "message": "Build failed. See build_output for compiler errors.",
        }
        if errors:
            result["build_output"] = errors
        print_json(result)
        sys.exit(1)

    print(f"Build succeeded in {build_elapsed:.0f}s.", file=sys.stderr)

    if skip_relaunch:
        print_json({
            "success": True,
            "status": "build_succeeded",
            "build_time_seconds": round(build_elapsed, 1),
            "message": "Build completed successfully (editor not relaunched).",
        })
        return

    # Phase 2: wait for editor relaunch
    print("Waiting for editor to relaunch...", file=sys.stderr)
    relaunch_start = time.monotonic()
    while time.monotonic() - relaunch_start < relaunch_timeout:
        time.sleep(poll_interval)
        hc = health_check()
        if "error" not in hc and hc.get("running"):
            total = time.monotonic() - start
            print_json({
                "success": True,
                "status": "ready",
                "build_time_seconds": round(build_elapsed, 1),
                "total_time_seconds": round(total, 1),
                "message": f"Build succeeded and editor is ready ({total:.0f}s total).",
            })
            return

    total = time.monotonic() - start
    print_json({
        "success": True,
        "status": "build_succeeded_relaunch_pending",
        "build_time_seconds": round(build_elapsed, 1),
        "total_time_seconds": round(total, 1),
        "message": (
            f"Build succeeded but editor did not respond within {relaunch_timeout:.0f}s."
            " It may still be loading."
        ),
    })


@register(
    "trigger-live-coding",
    "Trigger Live Coding compilation for in-editor C++ changes.",
    params={
        "no_wait": ParamSpec(type="boolean",
                             description="Don't wait for compilation to complete"),
        "allow_header_changes": ParamSpec(type="boolean",
                                          description="Allow header file changes"),
    },
    category="project",
)
def cmd_trigger_live_coding(args: argparse.Namespace) -> None:
    arguments: dict = {}
    if not args.no_wait:
        arguments["wait_for_completion"] = True
    if args.allow_header_changes:
        arguments["allow_header_changes"] = True
    print_json(run_tool("trigger-live-coding", arguments))
