# pyright: reportMissingImports=false
import pytest
from unittest.mock import MagicMock


@pytest.fixture
def mock_tool_context():
    ctx = MagicMock()
    ctx.state = {}
    return ctx


VALID_MINIMAL_YAML = """\
version: "1.0"
metadata:
  name: test-stack
  region: us-east-1
resources:
  my_bucket:
    type: aws:s3:bucket
    properties:
      bucket_name: test-bucket
"""

VALID_FULL_YAML = """\
version: "1.0"
metadata:
  name: full-stack
  region: us-west-2
  description: A full example
  tags:
    env: test
variables:
  retention:
    type: number
    default: 7
resources:
  queue:
    type: aws:sqs:queue
    properties:
      queue_name: my-queue
  topic:
    type: aws:sns:topic
    properties:
      topic_name: my-topic
connections:
  - from: topic
    to: queue
    type: subscribe
outputs:
  queue_url:
    value: "${resources.queue.url}"
    description: The queue URL
"""


@pytest.mark.asyncio
async def test_validate_yaml_passes_valid_minimal(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    result = await validate_yaml(VALID_MINIMAL_YAML, mock_tool_context)
    assert "PASSED" in result


@pytest.mark.asyncio
async def test_validate_yaml_passes_full_spec(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    result = await validate_yaml(VALID_FULL_YAML, mock_tool_context)
    assert "PASSED" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_missing_metadata(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    invalid = """\
version: "1.0"
resources:
  bucket:
    type: aws:s3:bucket
    properties:
      bucket_name: x
"""
    result = await validate_yaml(invalid, mock_tool_context)
    assert "FAILED" in result
    assert "metadata" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_missing_resources(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    invalid = """\
version: "1.0"
metadata:
  name: test
  region: us-east-1
"""
    result = await validate_yaml(invalid, mock_tool_context)
    assert "FAILED" in result
    assert "resources" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_invalid_resource_type(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    invalid = """\
version: "1.0"
metadata:
  name: test
  region: us-east-1
resources:
  thing:
    type: aws:nonexistent:widget
    properties:
      foo: bar
"""
    result = await validate_yaml(invalid, mock_tool_context)
    assert "FAILED" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_invalid_connection_type(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    invalid = """\
version: "1.0"
metadata:
  name: test
  region: us-east-1
resources:
  a:
    type: aws:s3:bucket
    properties:
      bucket_name: a
  b:
    type: aws:sqs:queue
    properties:
      queue_name: b
connections:
  - from: a
    to: b
    type: invalid_connection_type
"""
    result = await validate_yaml(invalid, mock_tool_context)
    assert "FAILED" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_bad_yaml_syntax(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    bad_yaml = "version: [unclosed"
    result = await validate_yaml(bad_yaml, mock_tool_context)
    # Should not crash; returns a parse error or validation failure
    assert "error" in result.lower() or "FAILED" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_non_object(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    result = await validate_yaml("- just a list", mock_tool_context)
    assert "FAILED" in result
    assert "mapping" in result or "object" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_wrong_version(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    invalid = """\
version: "2.0"
metadata:
  name: test
  region: us-east-1
resources:
  x:
    type: aws:s3:bucket
    properties:
      bucket_name: x
"""
    result = await validate_yaml(invalid, mock_tool_context)
    assert "FAILED" in result


@pytest.mark.asyncio
async def test_validate_yaml_fails_additional_properties(mock_tool_context):
    from iac_agent.tools.convert import validate_yaml

    invalid = """\
version: "1.0"
metadata:
  name: test
  region: us-east-1
resources:
  x:
    type: aws:s3:bucket
    properties:
      bucket_name: x
unknown_top_level_key: should_fail
"""
    result = await validate_yaml(invalid, mock_tool_context)
    assert "FAILED" in result


@pytest.mark.asyncio
async def test_convert_agent_exists_in_root():
    from iac_agent.agent import root_agent

    agent_names = [a.name for a in root_agent.sub_agents]
    assert "convert_agent" in agent_names


@pytest.mark.asyncio
async def test_convert_agent_has_correct_tools():
    from iac_agent.agents.convert import convert_agent

    tool_names = [t.__name__ if hasattr(t, "__name__") else str(t) for t in convert_agent.tools]
    assert "validate_yaml" in tool_names
    assert "read_file" in tool_names
    assert "list_directory" in tool_names


@pytest.mark.asyncio
async def test_convert_agent_has_output_key():
    from iac_agent.agents.convert import convert_agent

    assert convert_agent.output_key == "converted_yaml"
