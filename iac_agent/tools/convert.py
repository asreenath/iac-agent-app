# pyright: reportMissingImports=false
from __future__ import annotations

import json
from pathlib import Path

import yaml

from google.adk.tools import ToolContext

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "infra_spec.json"
_SCHEMA: dict | None = None


def _load_schema() -> dict:
    global _SCHEMA
    if _SCHEMA is None:
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            _SCHEMA = json.load(f)
    return _SCHEMA


async def validate_yaml(yaml_content: str, tool_context: ToolContext) -> str:
    """Validate YAML content against the InfraSpec JSON Schema.

    Returns a success message if valid, or a detailed error message describing
    which field failed validation and why.
    """
    del tool_context

    try:
        import jsonschema
    except ImportError:
        return "Error: jsonschema package not installed. Run: uv add jsonschema"

    try:
        data = yaml.safe_load(yaml_content)
    except yaml.YAMLError as e:
        return f"YAML parse error: {e}"

    if not isinstance(data, dict):
        return "Validation FAILED: top-level YAML must be a mapping/object."

    schema = _load_schema()

    try:
        jsonschema.validate(instance=data, schema=schema)
        return "Validation PASSED: YAML conforms to the InfraSpec schema."
    except jsonschema.ValidationError as e:
        path_str = " → ".join(str(p) for p in e.absolute_path) if e.absolute_path else "(root)"
        return (
            f"Validation FAILED at [{path_str}]: {e.message}\n"
            f"Schema path: {' → '.join(str(p) for p in e.absolute_schema_path)}\n"
            f"Failing value: {json.dumps(e.instance, default=str)[:200]}"
        )
    except jsonschema.SchemaError as e:
        return f"Schema error (internal): {e.message}"
