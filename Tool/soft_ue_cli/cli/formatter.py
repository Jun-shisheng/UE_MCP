"""Output formatting — JSON and table rendering for CLI results."""

from __future__ import annotations

import json
import sys
from typing import Any


def print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def print_inspect_table(data: dict) -> None:
    """Render ``inspect-uasset`` output as a readable table."""
    print(f"Asset: {data.get('name', 'Unknown')}")
    print(f"  File:      {data.get('file', '')}")
    print(f"  UE:        {data.get('ue_version', '?')}")
    print(f"  Class:     {data.get('asset_class', '?')}")
    print(f"  Parent:    {data.get('parent_class', '?')}")
    print(f"  Type:      {data.get('blueprint_type', '?')}")
    if data.get("is_external_actor"):
        print(f"  Label:     {data.get('actor_label', '') or data.get('name', 'Unknown')}")
        print(f"  GUID:      {data.get('actor_guid', '')}")
        print(f"  ClassPath: {data.get('actor_class_path', '')}")
        print(f"  Outer:     {data.get('actor_outer_path', '')}")
        print(f"  Folder:    {data.get('actor_folder_path', '')}")
        print(f"  Grid:      {data.get('actor_runtime_grid', '')}")
        print(f"  Spatial:   {data.get('actor_spatially_loaded', '')}")
        if data.get("actor_tags"):
            print(f"  Tags:      {', '.join(data.get('actor_tags', []))}")
        if data.get("actor_data_layers"):
            print(f"  Layers:    {', '.join(data.get('actor_data_layers', []))}")

    for section in ("properties", "variables", "functions", "components"):
        if section not in data:
            continue
        payload = data[section]
        fidelity = payload.get("fidelity", "?")
        print(f"\n  {section.title()} ({payload.get('count', 0)}) [fidelity: {fidelity}]")
        for item in payload.get("items", []):
            extra = item.get("type", item.get("class", ""))
            line = f"    - {item.get('name', '?')}"
            if extra:
                line += f" ({extra})"
            if section == "properties" and "value" in item:
                line += f": {item.get('value')}"
            print(line)

    if "events" in data:
        payload = data["events"]
        total = payload.get("event_count", 0) + payload.get("custom_event_count", 0)
        print(f"\n  Events ({total}) [fidelity: {payload.get('fidelity', '?')}]")
        for item in payload.get("events", []):
            print(f"    - {item.get('name', '?')}")
        for item in payload.get("custom_events", []):
            print(f"    - {item.get('name', '?')} (custom)")


def print_uasset_diff_table(data: dict) -> None:
    """Render ``diff-uasset`` output as a readable table."""
    print(f"Left:  {data.get('left_file', '')}")
    print(f"Right: {data.get('right_file', '')}")
    print(f"Has changes: {data.get('has_changes', False)}")
    print(f"Total changes: {data.get('total_changes', 0)}")

    changes = data.get("changes", {})
    if "summary" in changes:
        summary = changes["summary"]
        print(f"\n  Summary ({summary.get('change_count', 0)})")
        for field, payload in summary.get("modified", {}).items():
            print(f"    - {field}: {payload.get('old')} -> {payload.get('new')}")

    for section in ("properties", "variables", "functions", "components"):
        if section not in changes:
            continue
        payload = changes[section]
        print(f"\n  {section.title()} ({payload.get('change_count', 0)})")
        for item in payload.get("added", []):
            print(f"    + {item.get('name', '?')}")
        for item in payload.get("removed", []):
            print(f"    - {item.get('name', '?')}")
        for item in payload.get("modified", []):
            print(f"    ~ {item.get('name', '?')}")

    if "events" in changes:
        payload = changes["events"]
        print(f"\n  Events ({payload.get('change_count', 0)})")
        for item in payload.get("added", []):
            print(f"    + {item.get('name', '?')}")
        for item in payload.get("removed", []):
            print(f"    - {item.get('name', '?')}")
        for item in payload.get("added_custom", []):
            print(f"    + {item.get('name', '?')} (custom)")
        for item in payload.get("removed_custom", []):
            print(f"    - {item.get('name', '?')} (custom)")


def emit_structured_error(code: str, message: str, **extra: object) -> None:
    payload = {"success": False, "code": code, "error": message}
    payload.update(extra)
    print_json(payload)
    sys.exit(1)
