"""The package contract: what this source declares to a host and its entry point's name.

Offline: the package's modules and the entry point in a child process. ``mcp.build()`` is the
tool set that a host serves (conventions §8; sdk-core ADR-0026, amendment 2026-11-18, points c
and d), and ``_client.ENV_VARS`` the variables that the package reads, for that host. That the
server and the router serve the tasks is the family check's (``tests/test_family.py``). What the
adapters answer a caller, a refused argument, a flagged error, a problem document, is core's, and
core's tests hold it.
"""

import importlib.util
import os
import subprocess
import sys
import typing
from enum import StrEnum
from pathlib import Path

from xippios.core import EnvVar

import xippios.x
from xippios.x import api, mcp, tasks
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


def enums_of(annotation: object) -> set[type[StrEnum]]:
    """Each enum that an argument's annotation takes, inside a list or a union too."""
    if typing.get_origin(annotation) is not None:
        return {kind for inner in typing.get_args(annotation) for kind in enums_of(inner)}
    if isinstance(annotation, type) and issubclass(annotation, StrEnum):
        return {annotation}
    return set()


def test_the_package_exports_the_enums_of_the_tasks_arguments() -> None:
    """A caller passes a typed value to ``granularity``, ``exclude`` or ``sort_order`` from the
    package itself, and its docstring names each enum
    (https://github.com/xippios/sdk-x/issues/99)."""
    taken = {
        kind
        for name in tasks.__all__
        for annotation in typing.get_type_hints(getattr(tasks, name)).values()
        for kind in enums_of(annotation)
    }
    assert {kind.__name__ for kind in taken} == {"Exclude", "Granularity", "SortOrder"}
    for kind in taken:
        assert getattr(xippios.x, kind.__name__) is kind
        assert kind.__name__ in xippios.x.__all__
        assert f"``{kind.__name__}``" in (xippios.x.__doc__ or ""), kind.__name__


def test_the_package_exports_the_page_of_every_wrapper() -> None:
    """A caller annotates with the page that a wrapper reads from the package itself, that of a
    wrapper without a task among them."""
    for name in api.__all__:
        answer = typing.get_type_hints(getattr(api, name))["return"]
        (page,) = typing.get_args(answer)
        assert getattr(xippios.x, page.__name__) is page, name
        assert page.__name__ in xippios.x.__all__, name


def test_build_takes_the_caps_and_the_text_of_the_tasks_module() -> None:
    """The caps and the server's text are those of ``tasks.py``."""
    tools = mcp.build()
    assert tools.caps == tasks.MCP_CAPS
    assert tools.instructions == tasks.MCP_INSTRUCTIONS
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
