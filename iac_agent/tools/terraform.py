# pyright: reportMissingImports=false
from __future__ import annotations

import asyncio
import json

from google.adk.tools import ToolContext


async def _run_terraform_command(
    args: list[str], working_dir: str
) -> tuple[int, str, str]:
    """Run a Terraform command asynchronously and capture stdout/stderr."""
    try:
        process = await asyncio.create_subprocess_exec(
            "terraform",
            *args,
            cwd=working_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
    except FileNotFoundError:
        return 127, "", "terraform CLI not found. Ensure Terraform or OpenTofu is installed and on PATH."
    except Exception as exc:
        return 1, "", f"Failed to run terraform command: {exc}"

    returncode = process.returncode if process.returncode is not None else 1
    return returncode, stdout.decode("utf-8", errors="replace"), stderr.decode(
        "utf-8", errors="replace"
    )


async def terraform_init(working_dir: str, tool_context: ToolContext) -> str:
    """Initialize a Terraform working directory. Downloads providers and modules."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(["init", "-no-color"], working_dir)
    if returncode == 0:
        return stdout.strip() or "Terraform initialization completed successfully."
    return f"Error running terraform init in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"


async def terraform_plan(working_dir: str, tool_context: ToolContext) -> str:
    """Run terraform plan and return the execution plan. Shows what changes will be made without applying them."""
    returncode, stdout, stderr = await _run_terraform_command(
        ["plan", "-no-color", "-detailed-exitcode"], working_dir
    )
    plan_output = (stdout or stderr).strip()
    tool_context.state["last_plan_output"] = plan_output

    if returncode == 0:
        return plan_output or "Terraform plan completed. No changes required."
    if returncode == 2:
        return plan_output or "Terraform plan completed. Changes are pending."
    return f"Error running terraform plan in {working_dir}: {plan_output or 'Unknown error.'}"


async def terraform_apply(
    working_dir: str, auto_approve: bool, tool_context: ToolContext
) -> str:
    """Apply Terraform changes. Set auto_approve=True to skip confirmation (DANGEROUS)."""
    del tool_context
    args = ["apply", "-no-color"]
    if auto_approve:
        args.append("-auto-approve")

    returncode, stdout, stderr = await _run_terraform_command(args, working_dir)
    if returncode == 0:
        return stdout.strip() or "Terraform apply completed successfully."
    return f"Error running terraform apply in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"


async def terraform_show(working_dir: str, tool_context: ToolContext) -> str:
    """Show the current Terraform state or a saved plan in human-readable format."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(["show", "-no-color", "-json"], working_dir)
    if returncode != 0:
        return f"Error running terraform show in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"

    try:
        parsed = json.loads(stdout or "{}")
    except json.JSONDecodeError as exc:
        return f"Error parsing terraform show output: {exc}"
    return json.dumps(parsed, indent=2, sort_keys=True)


async def terraform_validate(working_dir: str, tool_context: ToolContext) -> str:
    """Validate Terraform configuration files for syntax and internal consistency."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(
        ["validate", "-no-color", "-json"], working_dir
    )
    raw_output = stdout or stderr
    if not raw_output.strip():
        if returncode == 0:
            return "Terraform validation succeeded."
        return f"Error running terraform validate in {working_dir}: Unknown error."

    try:
        parsed = json.loads(raw_output)
        return json.dumps(parsed, indent=2, sort_keys=True)
    except json.JSONDecodeError:
        if returncode == 0:
            return raw_output.strip()
        return f"Error running terraform validate in {working_dir}: {raw_output.strip()}"


async def terraform_fmt(working_dir: str, tool_context: ToolContext) -> str:
    """Format Terraform files to canonical format."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(["fmt", "-no-color", "-diff"], working_dir)
    if returncode == 0:
        return stdout.strip() or "Terraform files are already properly formatted."
    return f"Error running terraform fmt in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"


async def terraform_state_list(working_dir: str, tool_context: ToolContext) -> str:
    """List all resources in the Terraform state."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(["state", "list", "-no-color"], working_dir)
    if returncode == 0:
        return stdout.strip() or "No resources found in Terraform state."
    return f"Error running terraform state list in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"


async def terraform_state_show(
    working_dir: str, resource_address: str, tool_context: ToolContext
) -> str:
    """Show detailed state for a specific resource."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(
        ["state", "show", "-no-color", resource_address], working_dir
    )
    if returncode == 0:
        return stdout.strip() or f"No state details returned for {resource_address}."
    return (
        f"Error running terraform state show for {resource_address} in {working_dir}: "
        f"{(stderr or stdout).strip() or 'Unknown error.'}"
    )


async def terraform_refresh(working_dir: str, tool_context: ToolContext) -> str:
    """Refresh Terraform state to match real infrastructure."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(
        ["apply", "-no-color", "-refresh-only", "-auto-approve"], working_dir
    )
    if returncode == 0:
        return stdout.strip() or "Terraform refresh-only apply completed successfully."
    return f"Error refreshing Terraform state in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"


async def terraform_output(working_dir: str, tool_context: ToolContext) -> str:
    """Get Terraform outputs as JSON."""
    del tool_context
    returncode, stdout, stderr = await _run_terraform_command(["output", "-no-color", "-json"], working_dir)
    if returncode != 0:
        return f"Error running terraform output in {working_dir}: {(stderr or stdout).strip() or 'Unknown error.'}"

    try:
        parsed = json.loads(stdout or "{}")
    except json.JSONDecodeError as exc:
        return f"Error parsing terraform output JSON: {exc}"
    return json.dumps(parsed, indent=2, sort_keys=True)


async def terraform_workspace(
    working_dir: str, action: str, workspace_name: str, tool_context: ToolContext
) -> str:
    """Manage Terraform workspaces. Action: 'list', 'select', 'new', 'delete'."""
    del tool_context
    valid_actions = {"list", "select", "new", "delete"}
    if action not in valid_actions:
        return (
            "Error: unsupported workspace action. "
            f"Expected one of {sorted(valid_actions)}, received '{action}'."
        )

    args = ["workspace", action, "-no-color"]
    if action != "list":
        if not workspace_name:
            return f"Error: workspace_name is required for terraform workspace {action}."
        args.append(workspace_name)

    returncode, stdout, stderr = await _run_terraform_command(args, working_dir)
    if returncode == 0:
        return stdout.strip() or f"Terraform workspace {action} completed successfully."
    return (
        f"Error running terraform workspace {action} in {working_dir}: "
        f"{(stderr or stdout).strip() or 'Unknown error.'}"
    )
