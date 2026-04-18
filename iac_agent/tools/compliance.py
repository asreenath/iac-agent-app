# pyright: reportMissingImports=false
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from google.adk.tools import ToolContext


async def _run_command(
    executable: str, args: list[str], cwd: str | None = None
) -> tuple[int, str, str]:
    """Run a compliance command asynchronously and capture stdout/stderr."""
    try:
        process = await asyncio.create_subprocess_exec(
            executable,
            *args,
            cwd=cwd,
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


async def run_tfsec(working_dir: str, tool_context: ToolContext) -> str:
    """Run tfsec security scanner on Terraform files. Returns security issues with severity ratings."""
    returncode, stdout, stderr = await _run_command(
        "tfsec", [working_dir, "--format", "json", "--no-color"]
    )
    raw_output = stdout or stderr
    tool_context.state["tfsec_report"] = raw_output.strip()

    if returncode not in {0, 1}:
        return f"Error running tfsec for {working_dir}: {raw_output.strip() or 'Unknown error.'}"

    try:
        parsed = json.loads(stdout or "{}")
        return json.dumps(parsed, indent=2, sort_keys=True)
    except json.JSONDecodeError:
        return raw_output.strip() or "tfsec completed with no output."


async def run_checkov(working_dir: str, tool_context: ToolContext) -> str:
    """Run Checkov policy-as-code scanner. Checks against CIS benchmarks and best practices."""
    returncode, stdout, stderr = await _run_command(
        "checkov", ["-d", working_dir, "--output", "json", "--quiet"]
    )
    raw_output = stdout or stderr
    tool_context.state["checkov_report"] = raw_output.strip()

    if returncode not in {0, 1}:
        return f"Error running checkov for {working_dir}: {raw_output.strip() or 'Unknown error.'}"

    try:
        parsed = json.loads(stdout or "{}")
        return json.dumps(parsed, indent=2, sort_keys=True)
    except json.JSONDecodeError:
        return raw_output.strip() or "Checkov completed with no output."


async def check_policy(policy_file: str, terraform_dir: str, tool_context: ToolContext) -> str:
    """Check Terraform configuration against a custom OPA/Rego policy file."""
    plan_path = Path(terraform_dir) / "plan.json"
    if not plan_path.exists():
        return f"Error: expected Terraform plan JSON at {plan_path}, but it was not found."

    returncode, stdout, stderr = await _run_command(
        "opa",
        ["eval", "-d", policy_file, "-i", str(plan_path), "data.terraform.deny"],
    )
    raw_output = stdout or stderr
    tool_context.state["policy_check_result"] = raw_output.strip()

    if returncode != 0:
        return (
            f"Error evaluating policy {policy_file} against {plan_path}: "
            f"{raw_output.strip() or 'Unknown error.'}"
        )

    try:
        parsed = json.loads(stdout or "{}")
        return json.dumps(parsed, indent=2, sort_keys=True)
    except json.JSONDecodeError:
        return raw_output.strip() or "Policy evaluation completed with no output."
