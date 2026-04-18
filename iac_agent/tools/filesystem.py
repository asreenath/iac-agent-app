# pyright: reportMissingImports=false
from __future__ import annotations

import os
from pathlib import Path

from google.adk.tools import ToolContext


async def read_file(file_path: str, tool_context: ToolContext) -> str:
    """Read the contents of a file. Returns the file content as a string."""
    del tool_context
    try:
        with open(file_path, "r", encoding="utf-8") as handle:
            return handle.read()
    except FileNotFoundError:
        return f"Error: file not found at {file_path}."
    except IsADirectoryError:
        return f"Error: {file_path} is a directory, not a file."
    except Exception as exc:
        return f"Error reading file {file_path}: {exc}"


async def write_file(file_path: str, content: str, tool_context: ToolContext) -> str:
    """Write content to a file. Creates parent directories if needed."""
    del tool_context
    try:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return f"Wrote {len(content)} characters to {file_path}."
    except Exception as exc:
        return f"Error writing file {file_path}: {exc}"


async def list_directory(directory_path: str, tool_context: ToolContext) -> str:
    """List files and directories at the given path. Returns a formatted directory listing."""
    del tool_context
    try:
        entries = sorted(os.listdir(directory_path))
    except FileNotFoundError:
        return f"Error: directory not found at {directory_path}."
    except NotADirectoryError:
        return f"Error: {directory_path} is not a directory."
    except Exception as exc:
        return f"Error listing directory {directory_path}: {exc}"

    if not entries:
        return f"{directory_path}\n└── <empty>"

    lines = [directory_path]
    for index, entry in enumerate(entries):
        prefix = "└──" if index == len(entries) - 1 else "├──"
        lines.append(f"{prefix} {entry}")
    return "\n".join(lines)
