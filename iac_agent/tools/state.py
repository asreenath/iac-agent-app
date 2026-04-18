# pyright: reportMissingImports=false
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from google.adk.tools import ToolContext


async def compare_state_snapshots(
    snapshot_a: str, snapshot_b: str, tool_context: ToolContext
) -> str:
    """Compare two Terraform state snapshots to identify drift. Paths to JSON state files."""
    try:
        with open(snapshot_a, "r", encoding="utf-8") as file_a:
            state_a = json.load(file_a)
        with open(snapshot_b, "r", encoding="utf-8") as file_b:
            state_b = json.load(file_b)
    except FileNotFoundError as exc:
        return f"Error reading state snapshot: file not found - {exc.filename}"
    except json.JSONDecodeError as exc:
        return f"Error parsing state snapshot JSON: {exc}"
    except Exception as exc:
        return f"Error comparing state snapshots: {exc}"

    def normalize_resources(state: dict) -> dict[str, dict]:
        resources: dict[str, dict] = {}
        for resource in state.get("resources", []):
            address = resource.get("address") or resource.get("name") or "unknown"
            resources[address] = resource
        return resources

    resources_a = normalize_resources(state_a)
    resources_b = normalize_resources(state_b)

    added = sorted(set(resources_b) - set(resources_a))
    removed = sorted(set(resources_a) - set(resources_b))
    changed: list[dict[str, object]] = []

    for address in sorted(set(resources_a) & set(resources_b)):
        if resources_a[address] != resources_b[address]:
            changed.append(
                {
                    "resource": address,
                    "before": resources_a[address],
                    "after": resources_b[address],
                }
            )

    diff = {
        "snapshot_a": snapshot_a,
        "snapshot_b": snapshot_b,
        "added_resources": added,
        "removed_resources": removed,
        "changed_resources": changed,
    }
    tool_context.state["drift_report"] = diff
    return json.dumps(diff, indent=2, sort_keys=True)


async def save_state_snapshot(
    working_dir: str, snapshot_name: str, tool_context: ToolContext
) -> str:
    """Save current Terraform state as a named snapshot for future comparison."""
    source_state = Path(working_dir) / "terraform.tfstate"
    if not source_state.exists():
        return f"Error: Terraform state file not found at {source_state}."

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshots_dir = Path(working_dir) / "snapshots"
    snapshot_file = snapshots_dir / f"{snapshot_name}_{timestamp}.json"

    try:
        snapshots_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_state, snapshot_file)
    except Exception as exc:
        return f"Error saving Terraform state snapshot: {exc}"

    tool_context.state["last_state_snapshot"] = str(snapshot_file)
    return f"Saved Terraform state snapshot to {snapshot_file}."
