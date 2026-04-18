# pyright: reportMissingImports=false
from __future__ import annotations

import asyncio
import shlex

from google.adk.tools import ToolContext


async def _run_command(executable: str, args: list[str]) -> tuple[int, str, str]:
    """Run a cloud CLI command asynchronously and capture stdout/stderr."""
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


async def _execute_shell_style_command(executable: str, command: str, suffix: list[str]) -> str:
    """Parse a shell-style command string, append required output flags, and execute it."""
    try:
        parts = shlex.split(command)
    except ValueError as exc:
        return f"Error parsing command '{command}': {exc}"

    returncode, stdout, stderr = await _run_command(executable, [*parts, *suffix])
    if returncode != 0:
        return f"Error running {executable} command '{command}': {(stderr or stdout).strip() or 'Unknown error.'}"
    return stdout.strip() or "Command completed successfully with no output."


async def aws_cli(command: str, tool_context: ToolContext) -> str:
    """Execute an AWS CLI command. Example: 'ec2 describe-instances --region us-east-1'"""
    result = await _execute_shell_style_command("aws", command, ["--output", "json"])
    tool_context.state["last_aws_cli_result"] = result
    return result


async def gcloud_cli(command: str, tool_context: ToolContext) -> str:
    """Execute a Google Cloud CLI command. Example: 'compute instances list --format=json'"""
    result = await _execute_shell_style_command("gcloud", command, ["--format=json"])
    tool_context.state["last_gcloud_cli_result"] = result
    return result


async def az_cli(command: str, tool_context: ToolContext) -> str:
    """Execute an Azure CLI command. Example: 'vm list --output json'"""
    result = await _execute_shell_style_command("az", command, ["--output", "json"])
    tool_context.state["last_az_cli_result"] = result
    return result


async def get_cloud_status(
    provider: str, resource_type: str, resource_id: str, tool_context: ToolContext
) -> str:
    """Get the current status of a cloud resource. Provider: 'aws', 'gcp', 'azure'."""
    provider_key = provider.lower()
    if provider_key == "aws":
        command = f"{resource_type} describe --resource-ids {resource_id}"
        return await aws_cli(command, tool_context)
    if provider_key in {"gcp", "google", "gcloud"}:
        command = f"{resource_type} describe {resource_id}"
        return await gcloud_cli(command, tool_context)
    if provider_key in {"azure", "az"}:
        command = f"{resource_type} show --ids {resource_id}"
        return await az_cli(command, tool_context)
    return f"Error: unsupported cloud provider '{provider}'. Expected aws, gcp, or azure."


async def get_cloud_logs(
    provider: str, resource_id: str, minutes: int, tool_context: ToolContext
) -> str:
    """Retrieve recent cloud logs for a resource. Used for debugging failed deployments."""
    provider_key = provider.lower()
    safe_minutes = max(minutes, 1)

    if provider_key == "aws":
        command = (
            f"logs filter-log-events --log-group-name {resource_id} "
            f"--start-time {safe_minutes}"
        )
        return await aws_cli(command, tool_context)
    if provider_key in {"gcp", "google", "gcloud"}:
        command = (
            f"logging read 'resource.labels.resource_id=\"{resource_id}\"' "
            f"--freshness={safe_minutes}m"
        )
        return await gcloud_cli(command, tool_context)
    if provider_key in {"azure", "az"}:
        command = f"monitor activity-log list --resource-id {resource_id} --offset {safe_minutes}m"
        return await az_cli(command, tool_context)
    return f"Error: unsupported cloud provider '{provider}'. Expected aws, gcp, or azure."
