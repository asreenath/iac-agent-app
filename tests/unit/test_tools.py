# pyright: reportMissingImports=false
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.fixture
def mock_tool_context():
    ctx = MagicMock()
    ctx.state = {}
    return ctx


@pytest.mark.asyncio
async def test_terraform_validate(mock_tool_context):
    """Test terraform validate tool returns validation result."""
    from iac_agent.tools.terraform import terraform_validate

    with patch("asyncio.create_subprocess_exec") as mock_exec:
        mock_process = AsyncMock()
        mock_process.communicate.return_value = (b'{"valid": true}', b"")
        mock_process.returncode = 0
        mock_exec.return_value = mock_process

        result = await terraform_validate("/tmp/tf", mock_tool_context)

        assert "valid" in result.lower() or "true" in result.lower()


@pytest.mark.asyncio
async def test_read_file(mock_tool_context):
    """Test read_file tool returns file content."""
    from iac_agent.tools.filesystem import read_file

    with patch("builtins.open", create=True) as mock_open:
        mock_open.return_value.__enter__ = lambda s: s
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        mock_open.return_value.read = MagicMock(
            return_value='resource "aws_instance" "example" {}'
        )

        result = await read_file("/tmp/main.tf", mock_tool_context)

        assert "aws_instance" in result


@pytest.mark.asyncio
async def test_read_file_not_found(mock_tool_context):
    """Test read_file handles missing files gracefully."""
    from iac_agent.tools.filesystem import read_file

    result = await read_file("/nonexistent/path.tf", mock_tool_context)

    assert "error" in result.lower() or "not found" in result.lower()
