"""The package contract: what this source declares to a host and its entry point's name.

Offline: the package's modules, the MCP server in process and the entry point in a child
process. ``mcp.build()`` is the tool set that a host serves (conventions §8; sdk-core ADR-0026,
amendment 2026-11-18, points c and d), and ``_client.ENV_VARS`` the variables that the package
reads, for that host. What the adapters answer a caller, a refused argument, a flagged error, a
problem document, is core's, and core's tests hold it.
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest
from xippios.core import EnvVar
from xippios.core.mcp import build_server

import xippios.x
from xippios.x import mcp, tasks
from xippios.x._client import API_KEY_ENV, ENV_VARS

ENTRY_POINT = "xippios-x-mcp"


def test_the_package_ships_no_reference_scaffold() -> None:
    """The package packages no list (``has_reference_data`` is false), so it has no
    ``params`` or ``enums`` module and no ``reference/`` directory."""
    for module in ("params", "enums"):
        assert importlib.util.find_spec(f"xippios.x.{module}") is None, module
    (package,) = xippios.x.__path__
    assert not (Path(package) / "reference").exists()


def test_env_vars_name_the_bearer_token_secret_and_required() -> None:
    assert (EnvVar(API_KEY_ENV, secret=True, required=True),) == ENV_VARS


@pytest.mark.anyio
async def test_build_is_the_tool_set_the_entry_point_serves() -> None:
    """The caps and the server's text are those of ``tasks.py``, the tools its tasks."""
    tools = mcp.build()
    assert tools.caps == tasks.MCP_CAPS
    assert tools.instructions == tasks.MCP_INSTRUCTIONS
    served = [tool.name for tool in await mcp.server.list_tools()]
    hosted = [tool.name for tool in await build_server(tools).list_tools()]
    assert hosted == served == [f"x_{name}" for name in tasks.__all__]
    assert tools.add_options is None, "no option of the package's own"
    assert tools.apply_options is None


def entry_point(*argv: str) -> subprocess.CompletedProcess[str]:
    """The entry point's run with ``argv``, colours off and a width of its own."""
    environment = {**os.environ, "PYTHON_COLORS": "0", "NO_COLOR": "1", "COLUMNS": "100"}
    environment.pop("FORCE_COLOR", None)
    script = Path(sys.executable).with_name(ENTRY_POINT)
    return subprocess.run(
        [str(script), *argv], capture_output=True, text=True, env=environment, timeout=60
    )


def test_the_entry_point_names_itself_in_its_usage_and_errors() -> None:
    refused = entry_point("--bogus")
    assert refused.returncode == 2
    assert refused.stderr.startswith(f"usage: {ENTRY_POINT} ")
    assert f"{ENTRY_POINT}: error: unrecognized arguments: --bogus" in refused.stderr
