# pyright: reportMissingImports=false
from __future__ import annotations

import asyncio
import json

from google.adk.tools import ToolContext


async def _run_command(executable: str, args: list[str]) -> tuple[int, str, str]:
    """Run a cost-analysis command asynchronously and capture stdout/stderr."""
    try:
        process = await asyncio.create_subprocess_exec(
            executable,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
    except FileNotFoundError:
        return 127, "", f"{executable} CLI not found. Ensure it is installed and available on PATH."
    except Exception as exc:
        return 1, "", f"Failed to run {executable}: {exc}"

    returncode = process.returncode if process.returncode is not None else 1
    return returncode, stdout.decode("utf-8", errors="replace"), stderr.decode(
        "utf-8", errors="replace"
    )


async def estimate_cost(working_dir: str, tool_context: ToolContext) -> str:
    """Estimate monthly cloud costs for Terraform configuration using Infracost."""
    returncode, stdout, stderr = await _run_command(
        "infracost", ["breakdown", "--path", working_dir, "--format", "json"]
    )
    raw_output = stdout or stderr
    tool_context.state["cost_estimate"] = raw_output.strip()

    if returncode != 0:
        return f"Error running infracost breakdown for {working_dir}: {raw_output.strip() or 'Unknown error.'}"

    try:
        parsed = json.loads(stdout or "{}")
        return json.dumps(parsed, indent=2, sort_keys=True)
    except json.JSONDecodeError:
        return raw_output.strip() or "Infracost breakdown completed with no output."


async def compare_costs(working_dir: str, baseline_file: str, tool_context: ToolContext) -> str:
    """Compare cost difference between current and proposed infrastructure."""
    returncode, stdout, stderr = await _run_command(
        "infracost",
        ["diff", "--path", working_dir, "--compare-to", baseline_file, "--format", "json"],
    )
    raw_output = stdout or stderr
    tool_context.state["cost_diff"] = raw_output.strip()

    if returncode != 0:
        return (
            f"Error running infracost diff for {working_dir} against {baseline_file}: "
            f"{raw_output.strip() or 'Unknown error.'}"
        )

    try:
        parsed = json.loads(stdout or "{}")
        return json.dumps(parsed, indent=2, sort_keys=True)
    except json.JSONDecodeError:
        return raw_output.strip() or "Infracost diff completed with no output."


async def get_pricing(service: str, region: str, tool_context: ToolContext) -> str:
    """Look up current cloud pricing for a specific service and region."""
    pricing_info = {
        "service": service,
        "region": region,
        "status": "stub",
        "message": "Pricing lookup is not yet connected to a cloud pricing API. Integrate AWS Pricing, GCP Billing Catalog, or Azure Retail Prices API to return live rates.",
    }
    tool_context.state["pricing_lookup"] = pricing_info
    return json.dumps(pricing_info, indent=2, sort_keys=True)
