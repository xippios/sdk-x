"""The prices of ``xippios.x._prices`` against X's pricing page, and each text that states one
against them.

A docstring and a table of the README import nothing, so the figures that they state are read here
and compared with the one definition, in the order in which each text states them
(https://github.com/xippios/sdk-x/issues/45). Where a refresh of the snapshot brings another price,
the page's test fails first, and after its price every text that still states the old one.
"""

import ast
import importlib
import inspect
import re
from pathlib import Path

import pytest

from xippios.x import api, tasks
from xippios.x._prices import COUNTS_ALL, COUNTS_RECENT, LIST, POST, UNPRICED, USER

ROOT = Path(__file__).parents[1]
PAGE = 100
"""The most items of one call, a lookup's ids or a page: each task's docstring gives its cost."""
SHORT = 10
"""The items of a page by default, whose cost the docstring gives where X's own default is larger or
none."""

STATED: dict[str, list[float]] = {
    "get_users": [USER, POST, PAGE * USER, PAGE * (USER + POST)],
    "get_users_by_ids": [USER, POST, PAGE * USER, PAGE * (USER + POST)],
    "get_user_posts": [POST, PAGE * POST, SHORT * POST, PAGE * POST],
    "get_posts": [POST, PAGE * POST],
    "search_recent_posts": [POST, PAGE * POST],
    "search_all_posts": [POST, PAGE * POST],
    "count_posts": [COUNTS_ALL],
    "count_recent_posts": [COUNTS_RECENT],
    "get_user_owned_lists": [LIST, PAGE * LIST, SHORT * LIST, PAGE * LIST],
    "get_list": [LIST],
    "get_list_posts": [POST, PAGE * POST, LIST, SHORT * POST, PAGE * POST],
    "get_list_members": [USER, PAGE * USER, LIST, SHORT * USER, PAGE * USER],
    "get_usage": [],
    "get_usage_credits": [],
}
"""The figures of each task's docstring: what one item costs, what a call costs at most, X's price
of a List beside a List's posts and members, and the cost of a page by default."""
ROWS: dict[str, list[float]] = {
    task: [USER, POST] if task in ("get_users", "get_users_by_ids") else figures[:1]
    for task, figures in STATED.items()
}
"""The figures of each task's row in the README: what one item costs, and the post that the one
expansion adds to a user."""
WRAPPED: dict[str, list[float]] = {
    "get_users_by_usernames": [USER, POST],
    "get_users_by_ids": [USER, POST],
    "get_users_posts": [POST],
    "get_posts_by_ids": [POST],
    "search_posts_recent": [POST],
    "search_posts_all": [POST],
    "get_posts_counts_all": [COUNTS_ALL],
    "get_posts_counts_recent": [COUNTS_RECENT],
    "get_users_owned_lists": [LIST],
    "get_users_followed_lists": [LIST],
    "get_lists_by_id": [LIST],
    "get_lists_posts": [POST],
    "get_lists_members": [USER, POST],
    "get_usage": [],
    "get_usage_credits": [],
}
"""The figures of each wrapper's module: an object in ``data``, and a post in ``includes``."""
LIVE: dict[str, float] = {
    "get_users": USER,
    "get_users_by_ids": USER,
    "get_user_posts": 5 * POST,
    "get_posts": POST,
    "search_recent_posts": SHORT * POST,
    "search_all_posts": SHORT * POST,
    "count_posts": COUNTS_ALL,
    "count_recent_posts": COUNTS_RECENT,
    "get_user_owned_lists": LIST,
    "get_list": LIST,
    "get_list_posts": POST,
    "get_list_members": USER,
}
"""What the live test of each task that X bills costs at most."""


def figures(text: str) -> list[float]:
    """The prices that ``text`` states, ``0.005 USD``, in their order."""
    return [float(figure) for figure in re.findall(r"(\d+\.\d+)\s+USD", text)]


def live_docstrings() -> dict[str, str]:
    """The docstrings of ``tests/test_live.py``, the module's under ``""``, read and not run."""
    module = ast.parse((ROOT / "tests" / "test_live.py").read_text(encoding="utf-8"))
    tests = [node for node in module.body if isinstance(node, ast.FunctionDef)]
    return {
        "": ast.get_docstring(module) or "",
        **{
            node.name.removeprefix("test_"): ast.get_docstring(node) or ""
            for node in tests
            if node.name.startswith("test_")
        },
    }


def test_the_prices_are_the_pages() -> None:
    """Each price is the row of ``docs/upstream/pages/pricing.md`` that it names, and no row prices
    the usage or the credit balance."""
    page = (ROOT / "docs" / "upstream" / "pages" / "pricing.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| \*\*(.+?)\*\* \| \\\$(\d+\.\d+) per \w+ \|$", page, re.MULTILINE))
    assert {
        "Posts: Read": POST,
        "User: Read": USER,
        "List: Read": LIST,
        "Counts: All": COUNTS_ALL,
        "Counts: Recent": COUNTS_RECENT,
    }.items() <= {name: float(price) for name, price in rows.items()}.items()
    assert not [name for name in rows if re.search(r"usage|credit|balance", name, re.IGNORECASE)]


@pytest.mark.parametrize("task", tasks.__all__)
def test_a_tasks_docstring_states_the_prices(task: str) -> None:
    """An agent reads the price of a call there before it calls the tool."""
    text = inspect.getdoc(getattr(tasks, task)) or ""
    assert figures(text) == pytest.approx(STATED[task])
    assert ("pricing.md states none" in " ".join(text.split())) == (task in UNPRICED)


def test_the_recent_count_costs_half_of_the_archives() -> None:
    """The docstring of ``count_recent_posts`` compares the two prices in words."""
    assert "at twice the price" in (inspect.getdoc(tasks.count_recent_posts) or "")
    assert pytest.approx(2 * COUNTS_RECENT) == COUNTS_ALL


def test_the_docstring_of_the_tasks_states_the_prices() -> None:
    """The paragraph on the spend of a call: each price with the cost of the largest call."""
    assert figures(tasks.__doc__ or "") == pytest.approx(
        [
            *(USER, PAGE * USER, POST, PAGE * (USER + POST)),
            *(LIST, PAGE * LIST, LIST),
            *(POST, PAGE * POST),
            *(USER, PAGE * USER),
            *(COUNTS_ALL, COUNTS_RECENT),
        ]
    )


@pytest.mark.parametrize("wrapper", api.__all__)
def test_a_wrappers_module_states_the_price(wrapper: str) -> None:
    text = importlib.import_module(f"xippios.x.api.{wrapper}").__doc__ or ""
    assert figures(text) == pytest.approx(WRAPPED[wrapper])
    assert ("states none for this operation" in text) == (wrapper in UNPRICED)


def test_the_readme_states_the_prices() -> None:
    """The example's two calls, then each row of the status table by its task."""
    example, _, status = (ROOT / "README.md").read_text(encoding="utf-8").partition("## Status")
    assert figures(example) == [USER, POST]
    rows = dict(re.findall(r"^\| `GET [^|]*\| `(\w+)\([^|]*\|[^|]*\|(.*)\|$", status, re.MULTILINE))
    assert {task: figures(text) for task, text in rows.items()} == ROWS
    assert {task for task, text in rows.items() if "no price stated" in text} == UNPRICED


def test_the_live_tests_state_what_a_run_costs() -> None:
    """Each test its own cost, and the module's docstring the sum of a run, each test's cost in the
    order of the tasks, and the least and the most of a night."""
    texts = live_docstrings()
    module = [float(figure) for figure in re.findall(r"\b\d\.\d{3}\b", texts.pop(""))]
    assert {task: figures(text) for task, text in texts.items()} == {
        task: pytest.approx([LIVE[task]] if task in LIVE else []) for task in tasks.__all__
    }
    assert {task for task, text in texts.items() if "no price stated" in text} == UNPRICED
    costs = [LIVE[task] for task in tasks.__all__ if task in LIVE]
    assert module == pytest.approx([sum(costs), *costs, min(costs), max(costs)])
