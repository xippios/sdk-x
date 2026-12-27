"""The recorder's own part: its rewrite, the requests it refuses, its estimate.

The request, the scrub, the check of the replaced values and the write are core's ``record``,
which core's tests hold (sdk-core ADR-0066). The rewrite step is tested through core's
``fixture_from_response``, which runs it as ``record`` does, on recorded fixtures as they stand
and changed in memory: their placeholders are put back to made-up text, standing for the text
X sent, which the recorder never wrote, and one test adds a made-up user who is not one of the
three accounts. The end-to-end tests record through ``respx`` into a temporary directory, never
into ``tests/fixtures/``. The parameters that the recorder takes are compared with those that
each wrapper hands to the client, whose ``get_answer`` is replaced there, so nothing is sent.
"""

import importlib.util
import inspect
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
import respx
from xippios.core.testing import (
    Fixture,
    fixture_from_response,
    fixture_path,
    fixture_text,
    load_fixture,
    response_from_fixture,
)

from xippios.x import api, tasks
from xippios.x._client import client
from xippios.x._prices import COUNTS_ALL, COUNTS_RECENT, LIST, POST, USER
from xippios.x.models import ListExpansion, PostExpansion, UserExpansion

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "record_fixture.py"
FIXTURES = Path(__file__).parent / "fixtures"
ACCOUNT_IDS = {"2244994945", "61853389", "19649135"}
LIST_ID = "715919216927322112"
USDA = "61853389"
XDEVELOPERS = "2244994945"
LIST_FIELDS = ",".join(tasks.LIST_FIELDS)
"""Every ``list.fields`` value, as the tasks of a user's Lists ask for them."""
FOUR = ",".join(tasks.POST_FIELDS)
"""The post fields of the tasks with the four of https://github.com/xippios/sdk-x/issues/24, in
the OpenAPI document's names under ``post.fields``."""
GUIDES = FOUR.replace("referenced_posts", "referenced_tweets").replace("note_post", "note_tweet")
"""The same fields in the names of ``tweet.fields``, which the OpenAPI document gives its stream
operations and the guide on fields writes (``pages/fields.md``)."""
MADE_UP_KEY = "made-up-key-for-the-recorder-test"  # pragma: allowlist secret


@pytest.fixture(autouse=True)
def placeholder_api_key(monkeypatch: pytest.MonkeyPatch) -> str:
    """Keys resolve as the recorder resolves them: core's pin is lifted here (sdk-core ADR-0035).

    ``--wrong-key`` must send its own key and the scrub must see the key in the
    environment, so ``EnvKeyAuth`` is not pinned; ``X_API_KEY`` holds a made-up key in
    place of the shell's.
    """
    monkeypatch.setenv("X_API_KEY", MADE_UP_KEY)
    return MADE_UP_KEY


@pytest.fixture(scope="module")
def recorder() -> ModuleType:
    spec = importlib.util.spec_from_file_location("record_fixture", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def loaded(wrapper: str, case: str) -> Fixture:
    return load_fixture(fixture_path(FIXTURES, wrapper, case))


def with_body(fixture: Fixture, body: Any) -> Fixture:
    """``fixture`` with ``body``, which is an input of the test, not an answer from X."""
    response = fixture.response.model_copy(update={"body": json.dumps(body)})
    return fixture.model_copy(update={"response": response})


def stepped(recorder: ModuleType, wrapper: str, fixture: Fixture) -> Fixture:
    """``fixture`` through the step as core's ``record`` runs it, between scrub and write."""
    step = recorder.step(wrapper, unknown=False)
    return fixture_from_response(response_from_fixture(fixture), rewrite=step)


def unrewritten(fixture: Fixture) -> tuple[Fixture, list[str]]:
    """``fixture`` with every placeholder made a distinct made-up text, and those texts."""
    made_up: list[str] = []

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {key: walk(value) for key, value in node.items()}
        if isinstance(node, list):
            return [walk(item) for item in node]
        if isinstance(node, str) and node.endswith(" rewritten]"):
            made_up.append(f"made-up {node[1:].split()[0]} number {len(made_up)} été")
            return made_up[-1]
        return node

    return with_body(fixture, walk(json.loads(fixture.response.body))), made_up


def test_every_recorded_fixture_passes_the_step_unchanged(recorder: ModuleType) -> None:
    """The 46 recorded fixtures hold placeholders where X sent text, which the step leaves and
    does not call replaced: core would find each of them and refuse the write. The one named
    ``rate_limited`` is a 429, or the step would refuse it."""
    paths = sorted(FIXTURES.glob("*/*.json"))
    assert len(paths) == 46
    for path in paths:
        fixture = load_fixture(path)
        step = recorder.step(path.parent.name, unknown=path.stem == "unknown_id", case=path.stem)
        rewritten, replaced = step(fixture)
        assert replaced == [], path.stem
        assert fixture_text(rewritten).encode("utf-8") == path.read_bytes(), path.stem
        through = fixture_from_response(response_from_fixture(fixture), rewrite=step)
        assert through.response.body == fixture.response.body, path.stem


def test_the_rewrite_gives_every_recorded_body_back(recorder: ModuleType) -> None:
    """Made-up text in place of each placeholder comes back as the recorded body, byte for
    byte, and the step names each text that it replaced."""
    rewritten = 0
    for path in sorted(FIXTURES.glob("*/*.json")):
        recorded = load_fixture(path)
        fixture, made_up = unrewritten(recorded)
        if not made_up:
            continue
        rewritten += 1
        _, replaced = recorder.step(path.parent.name, unknown=False)(fixture)
        assert sorted(replaced) == sorted(made_up), path.stem
        after = stepped(recorder, path.parent.name, fixture)
        assert after.response.body == recorded.response.body, path.stem
    assert rewritten == 20


def test_the_rewrite_keeps_what_names_the_three_accounts(recorder: ModuleType) -> None:
    """Three accounts with their most recent posts: descriptions and texts rewritten, the
    three accounts' names and handles as sent."""
    fixture, made_up = unrewritten(loaded("get_users_by_usernames", "three_accounts"))
    assert len(made_up) == 6
    after = stepped(recorder, "get_users_by_usernames", fixture)
    users = json.loads(after.response.body)["data"]
    assert {user["username"] for user in users} == {"XDevelopers", "USDA", "FAO"}
    assert {user["description"] for user in users} == {"[description rewritten]"}


def test_the_rewrite_reaches_other_users_and_mentions(recorder: ModuleType) -> None:
    """A user who is not one of the three, and a mention of one, lose handle, name,
    location; ids and metrics stay."""
    fixture, _ = unrewritten(loaded("get_users_by_usernames", "three_accounts"))
    body = json.loads(fixture.response.body)
    stranger = {
        **body["data"][0],
        "id": "12",
        "username": "made_up_handle",
        "name": "Made Up Person",
        "location": "Made Up Town",
    }
    body["includes"]["users"] = [stranger]
    body["includes"]["tweets"][0]["entities"] = {
        "mentions": [{"start": 0, "end": 15, "username": "made_up_handle", "id": "12"}]
    }
    rewritten = stepped(recorder, "get_users_by_usernames", with_body(fixture, body))
    after = json.loads(rewritten.response.body)
    (user,) = after["includes"]["users"]
    assert (user["username"], user["name"], user["location"]) == (
        "[username rewritten]",
        "[name rewritten]",
        "[location rewritten]",
    )
    assert (user["id"], user["public_metrics"]) == ("12", stranger["public_metrics"])
    (mention,) = after["includes"]["tweets"][0]["entities"]["mentions"]
    assert mention == {"start": 0, "end": 15, "username": "[username rewritten]", "id": "12"}
    assert after["data"][1]["name"] == "Dept. of Agriculture"
    assert "made_up_handle" not in rewritten.model_dump_json()


def with_note(fixture: Fixture, entities: dict[str, Any]) -> Fixture:
    """``fixture``'s first post with a made-up ``note_post``, its text and ``entities``, in the
    shape of the OpenAPI document's ``PostNotePost``, URL entities with the fields X adds.

    The post is an input of the test, not an answer from X.
    """
    body = json.loads(fixture.response.body)
    body["data"][0]["note_post"] = {"text": "Made-up long text " * 20, "entities": entities}
    return with_body(fixture, body)


NOTE_ENTITIES: dict[str, Any] = {
    "hashtags": [{"start": 0, "end": 10, "tag": "MadeUpTag"}],
    "cashtags": [{"start": 11, "end": 18, "tag": "MADEUP"}],
    "mentions": [
        {"start": 19, "end": 34, "username": "made_up_handle", "id": "12"},
        {"start": 35, "end": 40, "username": "USDA", "id": USDA},
    ],
    "urls": [
        {
            "start": 41,
            "end": 64,
            "url": "https://t.co/madeup",
            "expanded_url": "https://example.org/made-up-page",
            "display_url": "example.org/made-up-page",
            "unwound_url": "https://example.org/made-up-unwound",
            "title": "Made-up title",
            "description": "Made-up summary",
            "status": 200,
            "images": [{"url": "https://images.example/made-up.jpg", "width": 1, "height": 1}],
        }
    ],
    "annotations": [
        {"start": 0, "end": 3, "probability": 0.5, "type": "Other", "normalized_text": "Made-up"}
    ],
}


def test_the_rewrite_reaches_a_notes_tags_mentions_and_urls(recorder: ModuleType) -> None:
    """Every string of a long post's ``note_post`` entities is rewritten but an ``id`` and the
    handle of one of the three, and the step names each value that it replaced; positions,
    statuses and sizes stay as sent."""
    fixture = with_note(loaded("get_users_posts", "usda_ten"), NOTE_ENTITIES)
    _, replaced = recorder.step("get_users_posts", unknown=False)(fixture)
    assert "MadeUpTag" in replaced
    assert "https://images.example/made-up.jpg" in replaced
    after = stepped(recorder, "get_users_posts", fixture)
    note = json.loads(after.response.body)["data"][0]["note_post"]
    assert note["text"] == "[text rewritten]"
    entities = note["entities"]
    assert entities["hashtags"] == [{"start": 0, "end": 10, "tag": "[tag rewritten]"}]
    assert entities["cashtags"] == [{"start": 11, "end": 18, "tag": "[tag rewritten]"}]
    assert entities["mentions"] == [
        {"start": 19, "end": 34, "username": "[username rewritten]", "id": "12"},
        {"start": 35, "end": 40, "username": "USDA", "id": USDA},
    ]
    (link,) = entities["urls"]
    assert link == {
        "start": 41,
        "end": 64,
        "url": "[url rewritten]",
        "expanded_url": "[url rewritten]",
        "display_url": "[url rewritten]",
        "unwound_url": "[url rewritten]",
        "title": "[value rewritten]",
        "description": "[description rewritten]",
        "status": 200,
        "images": [{"url": "[url rewritten]", "width": 1, "height": 1}],
    }
    (annotation,) = entities["annotations"]
    assert (annotation["type"], annotation["normalized_text"]) == (
        "[value rewritten]",
        "[value rewritten]",
    )
    written = after.model_dump_json()
    for made_up in ("Made-up", "MadeUp", "MADEUP", "made_up", "madeup", "example"):
        assert made_up not in written, made_up


def test_a_notes_tag_that_names_one_of_the_three_does_not_stop_the_write(
    recorder: ModuleType,
) -> None:
    """A hashtag #USDA in a search ``from:USDA`` is rewritten, and the step does not hand core a
    handle of the three, which stays as sent in the request's query and in their objects."""
    fixture = with_note(
        loaded("search_posts_recent", "usda_ten"),
        {"hashtags": [{"start": 0, "end": 5, "tag": "USDA"}]},
    )
    _, replaced = recorder.step("search_posts_recent", unknown=False)(fixture)
    assert "USDA" not in replaced
    after = stepped(recorder, "search_posts_recent", fixture)
    note = json.loads(after.response.body)["data"][0]["note_post"]
    assert note["entities"]["hashtags"] == [{"start": 0, "end": 5, "tag": "[tag rewritten]"}]


def made_up_lists() -> dict[str, Any]:
    """Two Lists in the shape of the OpenAPI document's ``List``, with every ``list.fields``
    value and an ``owner_id``, which is an input of the test, not an answer from X."""
    return {
        "data": [
            {
                "id": "1",
                "name": "Made-up List",
                "description": "Made-up about",
                "owner_id": XDEVELOPERS,
                "created_at": "2016-04-01T15:35:26.000Z",
                "follower_count": 3,
                "member_count": 2,
                "private": False,
            },
            {"id": "2", "name": "Made-up other List", "owner_id": "12"},
        ],
        "meta": {"result_count": 2},
    }


def test_the_rewrite_reaches_a_lists_name(recorder: ModuleType) -> None:
    """A List's ``name`` is free text however the List came, the three accounts' own among
    them, so it is rewritten with its ``description``; its ids, time, counts and flag stay, and
    the step names each value that it replaced (https://github.com/xippios/sdk-x/issues/27)."""
    fixture = with_body(loaded("get_lists_members", "xdevelopers_list_ten"), made_up_lists())
    _, replaced = recorder.step("get_users_owned_lists", unknown=False)(fixture)
    assert sorted(replaced) == ["Made-up List", "Made-up about", "Made-up other List"]
    after = json.loads(stepped(recorder, "get_users_owned_lists", fixture).response.body)
    first, second = after["data"]
    assert (first["name"], first["description"], second["name"]) == (
        "[name rewritten]",
        "[description rewritten]",
        "[name rewritten]",
    )
    kept = ("id", "owner_id", "created_at", "follower_count", "member_count", "private")
    assert {key: first[key] for key in kept} == {
        key: made_up_lists()["data"][0][key] for key in kept
    }
    assert second["owner_id"] == "12"


def made_up_balance() -> dict[str, Any]:
    """A balance in the shape of the OpenAPI document's ``GetUsageCreditsResponse``, a figure it
    does not name beside its own, which is an input of the test, not an answer from X."""
    return {
        "data": {
            "total_balance": 4.87,
            "prepaid_balance": -0.13,
            "free_balance": 5.03,
            "free_grants": [
                {"amount": 3.01, "expires_at": "2026-12-31T00:00:00Z"},
                {"amount": 2.02},
            ],
            "pending_balance": 7.77,
        }
    }


def test_the_rewrite_invents_the_balances_figures(recorder: ModuleType) -> None:
    """Every figure of the balance is invented: each grant's amount, the free balance their sum,
    the prepaid balance, the total as the document defines it, and 0 for a figure the document
    does not name; the grants' expiry stays as sent (https://github.com/xippios/sdk-x/issues/26).
    The step hands core each figure that it replaced as it would stand in the written body, its
    key before it and the character that closes it after it, which no time or id holds
    (https://github.com/xippios/sdk-x/issues/97).
    """
    fixture = with_body(loaded("get_usage", "seven_days"), made_up_balance())
    _, replaced = recorder.step("get_usage_credits", unknown=False)(fixture)
    assert replaced == [
        '"total_balance":4.87,',
        '"prepaid_balance":-0.13,',
        '"free_balance":5.03,',
        '"amount":3.01,',
        '"amount":2.02}',
        '"pending_balance":7.77}',
    ]
    after = stepped(recorder, "get_usage_credits", fixture)
    balance = json.loads(after.response.body)["data"]
    grant = recorder.INVENTED_GRANT
    prepaid = recorder.INVENTED_PREPAID
    assert balance == {
        "total_balance": prepaid + 2 * grant,
        "prepaid_balance": prepaid,
        "free_balance": 2 * grant,
        "free_grants": [{"amount": grant, "expires_at": "2026-12-31T00:00:00Z"}, {"amount": grant}],
        "pending_balance": 0,
    }
    for figure in ("4.87", "-0.13", "5.03", "3.01", "2.02", "7.77"):
        assert figure not in after.response.body, figure
    again = stepped(recorder, "get_usage_credits", after)
    assert again.response.body == after.response.body, "an invented balance stays as it is"


def test_a_real_figure_that_the_rewrite_leaves_refuses_the_write(
    recorder: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Core refuses the write where a figure of the balance survives the rewrite, a fault of the
    rewrite that leaves the prepaid balance as sent standing in for any, and names the place,
    never the figure (https://github.com/xippios/sdk-x/issues/97)."""
    invent = recorder._figures

    def leaves_the_prepaid_balance(node: Any, figures: dict[str, float], key: str = "") -> Any:
        return node if key == "prepaid_balance" else invent(node, figures, key)

    monkeypatch.setattr(recorder, "_figures", leaves_the_prepaid_balance)
    fixture = with_body(loaded("get_usage", "seven_days"), made_up_balance())
    with pytest.raises(ValueError, match=r"in the response body; nothing is written$") as raised:
        stepped(recorder, "get_usage_credits", fixture)
    assert "0.13" not in str(raised.value)


def test_a_figure_that_is_its_invented_one_is_not_handed_on(recorder: ModuleType) -> None:
    """A figure that X sent as the rewrite would write it stands in the written body as sent, so
    the step keeps it from core, as it keeps a placeholder (https://github.com/xippios/sdk-x/issues/97).

    The balance is an input of the test, not an answer from X.
    """
    body = {"data": {"total_balance": 3.0, "prepaid_balance": 12.5, "pending_balance": 0}}
    fixture = with_body(loaded("get_usage", "seven_days"), body)
    _, replaced = recorder.step("get_usage_credits", unknown=False)(fixture)
    assert replaced == ['"total_balance":3.0,']
    after = json.loads(stepped(recorder, "get_usage_credits", fixture).response.body)
    assert after["data"] == {"total_balance": 12.5, "prepaid_balance": 12.5, "pending_balance": 0}


def test_the_lengths_of_the_texts_are_read_before_the_rewrite(recorder: ModuleType) -> None:
    """Each ``text`` by its place in the body, a note's among them, and its length in
    characters, never the text."""
    body = {
        "data": [
            {"id": "1", "text": "é" * 280, "note_post": {"text": "a" * 1203}},
            {"id": "2", "text": "short"},
        ],
        "includes": {"posts": [{"id": "3", "text": "b" * 17}]},
    }
    assert recorder.text_lengths(body) == [
        ("data[0].text", 280),
        ("data[0].note_post.text", 1203),
        ("data[1].text", 5),
        ("includes.posts[0].text", 17),
    ]
    assert recorder.text_lengths({"data": {"cap_reset_day": 1}}) == []


@pytest.mark.parametrize(
    ("field", "text", "place"),
    [
        ("location", "Made-up bio from Washington, DC", "response body"),
        ("location", "  Made-up bio from Washington, DC\n", "response body"),
        ("url", 'Made-up "quoted" bio', "response body, a decoded JSON string"),
    ],
)
def test_a_replaced_value_left_elsewhere_refuses_the_write(
    recorder: ModuleType, field: str, text: str, place: str
) -> None:
    """A description that X repeats in a field the rewrite leaves, without the white space
    around it and behind a JSON escape too, is refused by its place, the value never named."""
    fixture = loaded("get_users_by_usernames", "three_accounts")
    body = json.loads(fixture.response.body)
    body["data"][1]["description"] = text
    body["data"][1][field] = text.strip()
    with pytest.raises(ValueError, match=rf"in the {place}; nothing is written$") as raised:
        stepped(recorder, "get_users_by_usernames", with_body(fixture, body))
    assert "bio" not in str(raised.value)


def test_a_value_that_a_placeholder_holds_is_refused(recorder: ModuleType) -> None:
    """Core masks ``REDACTED`` alone, so a member whose location is the word "rewritten" stops
    the recording; white space alone is replaced and named nowhere."""
    fixture = loaded("get_lists_members", "xdevelopers_list_ten")
    body = json.loads(fixture.response.body)
    body["data"][0]["location"] = "rewritten"
    with pytest.raises(ValueError, match="response body"):
        stepped(recorder, "get_lists_members", with_body(fixture, body))
    body["data"][0]["location"] = "  "
    after = stepped(recorder, "get_lists_members", with_body(fixture, body))
    assert after.response.body == fixture.response.body


def test_the_step_refuses_a_fixture_over_the_cap(recorder: ModuleType) -> None:
    """256 KiB, the family's cap of a fixture (conventions §10), counted as written."""
    fixture = loaded("get_usage", "seven_days")
    body = {**json.loads(fixture.response.body), "errors": ["x" * 256 * 1024]}
    with pytest.raises(ValueError, match="over 256 KiB; narrow the request"):
        recorder.step("get_usage", unknown=False)(with_body(fixture, body))


def test_the_lists_are_owned_by_the_three_accounts(recorder: ModuleType) -> None:
    """Each List of ``LISTS`` is among those that its owner's recorded ``owned_lists`` holds,
    ``get_users_owned_lists/xdevelopers_ten`` for @XDevelopers."""
    assert recorder.LISTS == {LIST_ID: "XDevelopers"}
    assert set(recorder.LISTS.values()) <= set(recorder.ACCOUNTS)
    owned = json.loads(loaded("get_users_owned_lists", "xdevelopers_ten").response.body)
    assert set(recorder.LISTS) <= {item["id"] for item in owned["data"]}


def test_the_three_accounts_ids_come_from_the_recorded_answers(recorder: ModuleType) -> None:
    assert recorder.account_ids() == ACCOUNT_IDS
    posts = recorder.account_post_ids()
    assert {"2114879022433800258", "2115806101480337475", "2115789000682180921"} <= posts


@pytest.mark.parametrize(
    ("wrapper", "params", "unknown", "refused"),
    [
        ("search_users", {"query": "USDA"}, False, "not one of the fifteen wrappers"),
        ("get_users_by_usernames", {"usernames": "USDA", "bio": "x"}, False, "takes no bio"),
        ("get_users_by_usernames", {"usernames": "USDA,someone"}, False, "admits one other"),
        ("get_users_by_usernames", {"usernames": "USDA,someone,other"}, True, "2 were given"),
        ("get_users_posts", {"id": "12"}, False, "not one of the user ids"),
        ("get_users_posts", {"id": "@USDA"}, True, "needs id="),
        ("get_posts_by_ids", {"ids": "2115806101480337475,20"}, False, "1 of the ids"),
        ("get_posts_counts_all", {"query": "lang:en"}, False, "with from:"),
        ("get_posts_counts_all", {"query": "from:USDA OR from:someone"}, False, "with from:"),
        ("get_posts_counts_all", {"query": "from:FAO @someone"}, False, "with from:"),
        ("get_posts_counts_all", {"query": "to:FAO"}, False, "with from:"),
        ("get_posts_by_ids", {"ids": "1", "expansions": "author_id"}, False, "author_id is"),
        (
            "get_posts_by_ids",
            {"ids": "2115806101480337475", "expansions": "referenced_posts"},
            False,
            "referenced_posts is refused",
        ),
        (
            "get_users_posts",
            {"id": "61853389", "expansions": "referenced_posts"},
            False,
            "expansions admits most_recent_post_id",
        ),
        (
            "get_users_by_usernames",
            {"usernames": "USDA", "expansions": "pinned_post_id"},
            False,
            "pinned_post_id is refused",
        ),
        (
            "get_users_by_usernames",
            {"usernames": "USDA", "user.fields": "url,entities"},
            False,
            "entities is",
        ),
        (
            "get_users_posts",
            {"id": "61853389", "user.fields": "profile_image_url"},
            False,
            "refused",
        ),
        ("get_users_posts", {"id": "61853389", "post.fields": "lang,entities"}, False, "entities"),
        (
            "get_posts_by_ids",
            {"ids": "1", "post.fields": "context_annotations"},
            False,
            "context_annotations is",
        ),
        ("get_users_posts", {"id": USDA, "tweet.fields": "entities"}, False, "entities is"),
        (
            "get_users_posts",
            {"id": USDA, "tweet.fields": "referenced_posts"},
            False,
            "tweet.fields referenced_posts is refused",
        ),
        ("get_usage", {"days": "7", "tweet.fields": "lang"}, False, "takes no tweet.fields"),
        (
            "get_posts_counts_all",
            {"query": "from:USDA", "tweet.fields": "lang"},
            False,
            "takes no tweet.fields",
        ),
        ("get_posts_by_ids", {"ids": "1", "post.fields": "withheld"}, False, "withheld is"),
        ("search_posts_recent", {"query": "from:someone"}, False, "returns the posts it matches"),
        ("search_posts_recent", {"query": "from:USDA OR from:someone"}, False, "posts it matches"),
        ("search_posts_recent", {"query": "from:USDA OR lang:en"}, False, "posts it matches"),
        ("search_posts_recent", {"query": "from:USDA wheat"}, False, "posts it matches"),
        ("search_posts_recent", {"query": "from:USDA @someone"}, False, "posts it matches"),
        ("search_posts_recent", {"query": "-is:retweet from:USDA"}, False, "posts it matches"),
        ("search_posts_recent", {"query": "FROM:USDA"}, False, "posts it matches"),
        ("search_posts_recent", {"query": "to:USDA"}, False, "posts it matches"),
        ("search_posts_recent", {"query": ""}, False, "posts it matches"),
        ("search_posts_recent", {"query": "conversation_id:20"}, False, "posts it matches"),
        (
            "search_posts_recent",
            {"query": "conversation_id:2115806101480337475 OR from:someone"},
            False,
            "posts it matches",
        ),
        (
            "search_posts_recent",
            {"query": "from:USDA conversation_id:2115806101480337475"},
            False,
            "posts it matches",
        ),
        (
            "search_posts_recent",
            {"query": "CONVERSATION_ID:2115806101480337475"},
            False,
            "posts it matches",
        ),
        ("search_posts_all", {"query": "from:someone"}, False, "returns the posts it matches"),
        ("search_posts_all", {"query": "from:USDA OR from:someone"}, False, "posts it matches"),
        ("search_posts_all", {"query": "from:USDA wheat"}, False, "posts it matches"),
        ("search_posts_all", {"query": "to:USDA"}, False, "posts it matches"),
        ("search_posts_all", {"query": ""}, False, "posts it matches"),
        ("search_posts_all", {"query": "conversation_id:20"}, False, "posts it matches"),
        (
            "search_posts_all",
            {"query": "from:USDA", "expansions": "referenced_posts"},
            False,
            "referenced_posts is refused",
        ),
        ("get_usage", {"days": "7", "user.fields": "url"}, False, "takes no user.fields"),
        ("get_usage", {"usage.fields": "made_up"}, False, "usage.fields made_up is refused"),
        (
            "search_posts_recent",
            {"query": "from:USDA", "expansions": "author_id"},
            False,
            "author_id is refused",
        ),
        ("get_posts_counts_recent", {"query": "lang:en"}, False, "with from:"),
        ("get_posts_counts_recent", {"query": "from:FAO OR from:someone"}, False, "with from:"),
        ("get_lists_posts", {"id": "12"}, False, "not one of the Lists"),
        ("get_lists_members", {"id": "12"}, False, "not one of the Lists"),
        ("get_lists_posts", {"id": "list"}, True, "needs id="),
        ("get_lists_members", {"id": LIST_ID, "user.fields": "url"}, False, "url is refused"),
        (
            "get_lists_members",
            {"id": LIST_ID, "expansions": "pinned_post_id"},
            False,
            "pinned_post_id is refused",
        ),
        (
            "get_lists_posts",
            {"id": LIST_ID, "expansions": "referenced_posts"},
            False,
            "referenced_posts is refused",
        ),
        ("get_lists_posts", {"id": LIST_ID, "post.fields": "entities"}, False, "entities is"),
        ("get_lists_by_id", {"id": "12"}, False, "not one of the Lists"),
        ("get_lists_by_id", {"id": "list"}, True, "needs id="),
        ("get_lists_by_id", {"id": LIST_ID, "max_results": "1"}, False, "takes no max_results"),
        (
            "get_lists_by_id",
            {"id": LIST_ID, "expansions": "owner_id"},
            False,
            "expansions owner_id is refused",
        ),
        ("get_users_by_ids", {"ids": f"{USDA},12"}, False, "admits one other"),
        ("get_users_by_ids", {"ids": "12,13"}, True, "2 were given"),
        ("get_users_by_ids", {"ids": "@USDA"}, True, "ids of up to 19 digits"),
        (
            "get_users_by_ids",
            {"ids": USDA, "expansions": "pinned_post_id"},
            False,
            "pinned_post_id is refused",
        ),
        ("get_users_owned_lists", {"id": "12"}, False, "not one of the user ids"),
        ("get_users_followed_lists", {"id": "12"}, False, "not one of the user ids"),
        ("get_users_owned_lists", {"id": "@XDevelopers"}, True, "needs id="),
        (
            "get_users_owned_lists",
            {"id": XDEVELOPERS, "expansions": "owner_id"},
            False,
            "expansions owner_id is refused",
        ),
        (
            "get_users_followed_lists",
            {"id": XDEVELOPERS, "list.fields": "name,owner_id"},
            False,
            "list.fields owner_id is refused",
        ),
        ("get_usage_credits", {"days": "7"}, False, "get_usage_credits takes no days"),
    ],
)
def test_requests_beyond_the_three_accounts_are_refused(
    recorder: ModuleType, wrapper: str, params: dict[str, str], unknown: bool, refused: str
) -> None:
    reason = recorder.refusal(wrapper, params, unknown=unknown)
    assert reason is not None
    assert refused in reason


@pytest.mark.parametrize(
    ("wrapper", "params", "unknown"),
    [
        ("get_users_by_usernames", {"usernames": "xdevelopers,USDA,FAO"}, False),
        ("get_users_by_usernames", {"usernames": "XDevelopers,xippiosnouser01"}, True),
        ("get_users_posts", {"id": "61853389", "max_results": "10"}, False),
        ("get_users_posts", {"id": "9000000000000000000"}, True),
        ("get_posts_by_ids", {"ids": "2115806101480337475,2115789000682180921"}, False),
        (
            "get_users_by_usernames",
            {"usernames": "XDevelopers", "expansions": "most_recent_post_id", "user.fields": "url"},
            False,
        ),
        ("get_posts_counts_all", {"query": "from:USDA -is:retweet -is:reply"}, False),
        ("search_posts_recent", {"query": "from:usda -is:retweet -is:reply"}, False),
        ("search_posts_recent", {"query": "from:XDevelopers -is:reply"}, False),
        ("search_posts_recent", {"query": "(from:USDA"}, False),
        ("search_posts_recent", {"query": "(from:FAO -is:retweet) -is:reply"}, False),
        ("search_posts_recent", {"query": "conversation_id:2115806101480337475"}, False),
        (
            "search_posts_recent",
            {"query": "conversation_id:2114879022433800258", "max_results": "10"},
            False,
        ),
        ("get_usage", {"days": "7"}, False),
        ("get_usage", {"days": "1", "usage.fields": "project_usage,cap_reset_day"}, False),
        ("get_posts_counts_recent", {"query": "from:FAO", "granularity": "day"}, False),
        ("get_lists_posts", {"id": LIST_ID, "max_results": "10"}, False),
        ("get_lists_posts", {"id": "9000000000000000000"}, True),
        (
            "get_lists_members",
            {"id": LIST_ID, "user.fields": "created_at,location,verified_type"},
            False,
        ),
        ("get_users_posts", {"id": "61853389", "user.fields": "url"}, False),
        ("get_users_posts", {"id": USDA, "max_results": "10", "post.fields": FOUR}, False),
        ("get_users_posts", {"id": USDA, "max_results": "10", "tweet.fields": GUIDES}, False),
        (
            "get_users_posts",
            {"id": USDA, "exclude": "replies,retweets", "since_id": "1", "until_id": "2"},
            False,
        ),
        (
            "get_posts_counts_all",
            {"query": "from:USDA", "since_id": "2128575426490441855", "until_id": "2"},
            False,
        ),
        (
            "get_posts_counts_recent",
            {"query": "from:USDA", "since_id": "2128575426490441855", "until_id": "2"},
            False,
        ),
        (
            "search_posts_recent",
            {"query": "from:USDA", "since_id": "2128575426490441855", "sort_order": "relevancy"},
            False,
        ),
        ("search_posts_recent", {"query": "from:USDA", "post.fields": FOUR}, False),
        ("search_posts_recent", {"query": "from:USDA", "tweet.fields": GUIDES}, False),
        (
            "search_posts_all",
            {"query": "from:USDA", "max_results": "10", "post.fields": FOUR, "next_token": "a"},
            False,
        ),
        (
            "search_posts_all",
            {
                "query": "from:USDA",
                "start_time": "2026-10-03T00:00:00Z",
                "end_time": "2026-10-05T00:00:00Z",
            },
            False,
        ),
        ("search_posts_all", {"query": "(from:USDA"}, False),
        ("search_posts_all", {"query": "conversation_id:2115806101480337475"}, False),
        ("get_lists_by_id", {"id": LIST_ID, "list.fields": LIST_FIELDS}, False),
        ("get_lists_by_id", {"id": "9000000000000000000", "list.fields": LIST_FIELDS}, True),
        ("get_lists_posts", {"id": LIST_ID, "post.fields": FOUR}, False),
        ("get_lists_posts", {"id": LIST_ID, "tweet.fields": GUIDES}, False),
        ("get_posts_by_ids", {"ids": "2115806101480337475", "post.fields": FOUR}, False),
        ("get_posts_by_ids", {"ids": "2115806101480337475", "tweet.fields": GUIDES}, False),
        (
            "get_users_by_usernames",
            {"usernames": "XDevelopers", "expansions": "most_recent_post_id", "post.fields": FOUR},
            False,
        ),
        (
            "get_users_by_usernames",
            {
                "usernames": "XDevelopers",
                "expansions": "most_recent_post_id",
                "tweet.fields": GUIDES,
            },
            False,
        ),
        (
            "get_users_by_ids",
            {
                "ids": f"{XDEVELOPERS},{USDA},19649135",
                "user.fields": ",".join(tasks.USER_FIELDS),
            },
            False,
        ),
        ("get_users_by_ids", {"ids": f"{XDEVELOPERS},12"}, True),
        (
            "get_users_owned_lists",
            {"id": XDEVELOPERS, "max_results": "10", "list.fields": LIST_FIELDS},
            False,
        ),
        (
            "get_users_owned_lists",
            {"id": "9000000000000000000", "max_results": "10", "list.fields": LIST_FIELDS},
            True,
        ),
        (
            "get_users_followed_lists",
            {"id": XDEVELOPERS, "max_results": "5", "list.fields": LIST_FIELDS},
            False,
        ),
        ("get_usage_credits", {}, False),
    ],
)
def test_requests_for_the_three_accounts_pass(
    recorder: ModuleType, wrapper: str, params: dict[str, str], unknown: bool
) -> None:
    assert recorder.refusal(wrapper, params, unknown=unknown) is None


GIVEN: dict[str, Any] = {
    "usernames": ["USDA"],
    "ids": [USDA],
    "id": USDA,
    "query": "from:USDA",
    "max_results": 10,
    "next_token": "a",
    "pagination_token": "a",
    "start_time": datetime(2026, 10, 27, tzinfo=UTC),
    "end_time": datetime(2026, 10, 28, tzinfo=UTC),
    "since_id": "1",
    "until_id": "2",
    "exclude": ["replies"],
    "sort_order": "recency",
    "granularity": "day",
    "days": 7,
    "user_fields": ["created_at"],
    "post_fields": ["lang"],
    "list_fields": ["name"],
    "usage_fields": ["project_cap"],
}
"""A valid value of each argument of a wrapper but ``expansions``, whose values differ."""


def given(parameter: inspect.Parameter) -> Any:
    """A valid value of ``parameter``, an argument of a wrapper."""
    if parameter.name != "expansions":
        return GIVEN[parameter.name]
    kinds = (ListExpansion, PostExpansion, UserExpansion)
    (kind,) = [kind for kind in kinds if kind.__name__ in str(parameter.annotation)]
    return [next(iter(kind))]


@pytest.mark.anyio
@pytest.mark.parametrize("wrapper", api.__all__)
async def test_the_recorder_takes_what_the_wrapper_sends(
    recorder: ModuleType, monkeypatch: pytest.MonkeyPatch, wrapper: str
) -> None:
    """``taken`` reads a wrapper's parameters from its signature, so each argument, given one at a
    time beside those that the wrapper needs, is sent under the name that ``taken`` gives it, to the
    path of ``WRAPPERS``. ``tweet.fields``, the guides' name, stands beside each ``post.fields``."""
    paths: set[str] = set()
    sent: set[str] = set()

    async def seen(path: str, *, params: dict[str, str] | None = None, **_: Any) -> None:
        paths.add(path)
        sent.update(params or {})

    monkeypatch.setattr(client, "get_answer", seen)
    call = getattr(api, wrapper)
    parameters = inspect.signature(call).parameters.values()
    needed = {p.name: given(p) for p in parameters if p.default is p.empty}
    await call(**needed)
    for parameter in parameters:
        await call(**{**needed, parameter.name: given(parameter)})
    path = recorder.WRAPPERS[wrapper]
    assert paths == {path.format(id=USDA)}
    guides = {"tweet.fields"} if "post.fields" in sent else set()
    assert recorder.taken(wrapper) == sent | guides | ({"id"} if "{id}" in path else set())


def test_the_recorder_serves_every_wrapper(recorder: ModuleType) -> None:
    assert set(recorder.WRAPPERS) == set(api.__all__)


@pytest.mark.parametrize(
    ("wrapper", "params", "name"),
    [
        ("get_users_by_ids", {"ids": USDA, "user.fields": "created_at"}, "user.fields"),
        ("get_lists_by_id", {"id": LIST_ID, "expansions": "owner_id"}, "expansions"),
        ("get_usage", {"usage.fields": "project_cap"}, "usage.fields"),
    ],
)
def test_a_list_of_fields_without_its_admitted_values_is_refused(
    recorder: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    wrapper: str,
    params: dict[str, str],
    name: str,
) -> None:
    """``taken`` follows a wrapper to a list of fields that it gains, and the recorder sends none of
    its values before ``ADMITTED`` names them, with the rewrite that they need."""
    monkeypatch.delitem(recorder.ADMITTED, name)
    reason = recorder.refusal(wrapper, params, unknown=False)
    assert reason is not None
    assert f"{name} {params[name]} is refused" in reason
    assert f"{name} admits no value" in reason


def test_every_recorded_request_passes_the_guard(recorder: ModuleType) -> None:
    """The query of each recorded fixture, read back, is one the recorder admits today;
    ``most_recent_post_id`` is the one expansion any of them sends (``most_recent_three``
    re-recorded without the expansion ``referenced_posts``, https://github.com/xippios/sdk-x/pull/4,
    and recorded again with the field of that name)."""
    assert recorder.ADMITTED["expansions"] == {"most_recent_post_id"}
    expansions: set[str] = set()
    for path in sorted(FIXTURES.glob("*/*.json")):
        url = httpx.URL(load_fixture(path).request.url)
        params = dict(url.params)
        if path.parent.name in (
            "get_users_posts",
            "get_lists_by_id",
            "get_lists_posts",
            "get_lists_members",
            "get_users_owned_lists",
            "get_users_followed_lists",
        ):
            params["id"] = url.path.split("/")[3]
        unknown = path.stem in ("partial_errors", "nobody", "unknown_id", "username_too_long")
        assert recorder.refusal(path.parent.name, params, unknown=unknown) is None, path.stem
        expansions.update(item for item in params.get("expansions", "").split(",") if item)
    assert expansions == {"most_recent_post_id"}


@pytest.mark.parametrize(
    ("wrapper", "params", "wrong_key", "cost"),
    [
        (
            "get_users_by_usernames",
            {"usernames": "XDevelopers,USDA,FAO", "expansions": "most_recent_post_id"},
            False,
            3 * (USER + POST),
        ),
        ("get_posts_by_ids", {"ids": "1,2,3"}, False, 3 * POST),
        ("get_posts_by_ids", {"ids": "1,2,3", "expansions": "referenced_posts"}, False, 9 * POST),
        ("get_users_posts", {"id": "61853389"}, False, 100 * POST),
        ("get_users_posts", {"id": "61853389", "max_results": "10"}, False, 10 * POST),
        ("get_posts_counts_all", {"query": "from:USDA"}, False, COUNTS_ALL),
        ("get_users_by_usernames", {"usernames": "XDevelopers"}, True, 0.0),
        ("search_posts_recent", {"query": "from:USDA"}, False, 10 * POST),
        ("search_posts_recent", {"query": "from:USDA", "max_results": "100"}, False, 100 * POST),
        ("search_posts_all", {"query": "from:USDA"}, False, 10 * POST),
        ("search_posts_all", {"query": "from:USDA", "max_results": "10"}, False, 10 * POST),
        ("search_posts_all", {"query": "from:USDA", "max_results": "500"}, False, 500 * POST),
        ("get_lists_by_id", {"id": LIST_ID, "list.fields": LIST_FIELDS}, False, LIST),
        ("get_posts_counts_recent", {"query": "from:USDA"}, False, COUNTS_RECENT),
        ("get_lists_posts", {"id": LIST_ID}, False, 100 * POST),
        ("get_lists_posts", {"id": LIST_ID, "max_results": "10"}, False, 10 * POST),
        ("get_lists_members", {"id": LIST_ID}, False, 100 * USER),
        ("get_lists_members", {"id": LIST_ID, "max_results": "10"}, False, 10 * USER),
        (
            "get_lists_members",
            {"id": LIST_ID, "max_results": "10", "expansions": "most_recent_post_id"},
            False,
            10 * (USER + POST),
        ),
        (
            "search_posts_recent",
            {"query": "conversation_id:2115806101480337475", "max_results": "10"},
            False,
            10 * POST,
        ),
        ("get_usage", {"days": "7"}, False, 0.0),
        ("get_users_by_ids", {"ids": "1,2,3"}, False, 3 * USER),
        (
            "get_users_by_ids",
            {"ids": "1,2,3", "expansions": "most_recent_post_id"},
            False,
            3 * (USER + POST),
        ),
        ("get_users_owned_lists", {"id": XDEVELOPERS}, False, 100 * LIST),
        ("get_users_owned_lists", {"id": XDEVELOPERS, "max_results": "10"}, False, 10 * LIST),
        ("get_users_followed_lists", {"id": XDEVELOPERS, "max_results": "5"}, False, 5 * LIST),
        ("get_usage_credits", {}, False, 0.0),
    ],
)
def test_the_estimate_is_the_snapshots_prices(
    recorder: ModuleType, wrapper: str, params: dict[str, str], wrong_key: bool, cost: float
) -> None:
    """An upper bound: a page without ``max_results`` counts the document's default, 10 posts of
    either search and 100 of a List's posts or members or of a user's Lists, a List at its own
    price (List: Read), one by its id too, and a user's posts, for which the document states none,
    its maximum, 100 (https://github.com/xippios/sdk-x/issues/72)."""
    estimate, uncounted = recorder.estimate(wrapper, params, wrong_key=wrong_key)
    assert estimate == pytest.approx(cost)
    assert uncounted == []


def test_an_unknown_that_exists_is_not_written(recorder: ModuleType) -> None:
    assert (
        recorder.unknown_answered(
            "get_users_by_usernames", loaded("get_users_by_usernames", "partial_errors")
        )
        is None
    )
    assert (
        recorder.unknown_answered("get_users_posts", loaded("get_users_posts", "unknown_id"))
        is None
    )
    assert "has posts" in recorder.unknown_answered(
        "get_users_posts", loaded("get_users_posts", "usda_ten")
    )
    fixture = loaded("get_users_by_usernames", "partial_errors")
    body = json.loads(fixture.response.body)
    body["data"].append({"id": "12", "username": "made_up_handle", "name": "Made Up"})
    assert "belongs to an account" in recorder.unknown_answered(
        "get_users_by_usernames", with_body(fixture, body)
    )
    for wrapper in ("get_lists_posts", "get_lists_members"):
        assert recorder.unknown_answered(wrapper, loaded(wrapper, "unknown_id")) is None
        assert "names a List" in recorder.unknown_answered(
            wrapper, loaded(wrapper, "xdevelopers_list_ten")
        )
    assert (
        recorder.unknown_answered("get_lists_by_id", loaded("get_lists_by_id", "unknown_id"))
        is None
    )
    assert "names a List" in recorder.unknown_answered(
        "get_lists_by_id", loaded("get_lists_by_id", "xdevelopers_list")
    )
    nobody = loaded("get_lists_posts", "unknown_id")
    for wrapper in ("get_users_owned_lists", "get_users_followed_lists"):
        assert recorder.unknown_answered(wrapper, nobody) is None
        assert "owns or follows Lists" in recorder.unknown_answered(
            wrapper, with_body(nobody, {"data": [{"id": "1", "name": "Made-up List"}]})
        )
    found = with_body(nobody, {"data": [{"id": "12", "username": "made_up_handle"}]})
    assert "belongs to an account" in recorder.unknown_answered("get_users_by_ids", found)
    assert recorder.unknown_answered("get_users_by_ids", nobody) is None


@pytest.fixture
def scratch(recorder: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The recorder writes under ``tmp_path``; the recorded fixtures stay where they are."""
    monkeypatch.setattr(recorder, "ROOT", tmp_path)
    monkeypatch.setattr(recorder, "FIXTURES", tmp_path / "tests" / "fixtures")
    return tmp_path / "tests" / "fixtures"


def test_main_records_rewrites_and_writes_once(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The key goes out and stays out of the fixture and the print, the texts are rewritten
    before the one write, and a case that stands is not sent again.

    NOT RECORDED: a user with the most recent post, composed from the OpenAPI document in the
    shape of ``get_users_by_usernames/three_accounts`` (conventions §10, kind 2).
    """
    sent = {
        "data": [
            {
                "id": "61853389",
                "username": "USDA",
                "name": "Dept. of Agriculture",
                "description": "Made-up bio",
            }
        ],
        "includes": {
            "tweets": [{"id": "1", "text": "Made-up post", "edit_history_tweet_ids": ["1"]}]
        },
    }
    argv = ["get_users_by_usernames", "made_up", "usernames=USDA", "expansions=most_recent_post_id"]
    with respx.mock(assert_all_called=True) as router:
        route = router.get("https://api.x.com/2/users/by").mock(
            return_value=httpx.Response(
                200,
                json=sent,
                headers={
                    "x-rate-limit-remaining": "9",
                    "x-echo": MADE_UP_KEY,
                    "x-transaction-id": "0123456789abcdef",
                },
            )
        )
        assert recorder.main(argv) == 0
        assert recorder.main(argv) == 1, "a fixture is recorded once"
    assert route.call_count == 1
    assert route.calls.last.request.headers["Authorization"] == f"Bearer {placeholder_api_key}"
    path = scratch / "get_users_by_usernames" / "made_up.json"
    written = path.read_text(encoding="utf-8")
    assert written == fixture_text(load_fixture(path)), "laid out as core's writer lays it out"
    assert "Made-up" not in written
    assert placeholder_api_key not in written
    headers = json.loads(written)["response"]["headers"]
    assert ["x-echo", "REDACTED"] in headers
    assert "x-transaction-id" not in {name for name, _ in headers}, "a request id is dropped"
    body = json.loads(json.loads(written)["response"]["body"])
    assert body["data"][0]["description"] == "[description rewritten]"
    assert body["includes"]["tweets"][0]["text"] == "[text rewritten]"
    out = capsys.readouterr().out
    assert f"estimate: at most {USER + POST:.3f} USD" in out
    assert "x-rate-limit-remaining: 9" in out
    assert "2 values rewritten" in out
    assert "exists; fixtures are recorded once" in out
    assert placeholder_api_key not in out


def test_main_prints_the_lengths_of_the_texts_and_never_a_text(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The lengths that show what ``text`` holds for a long post, printed before the rewrite,
    with the four fields of https://github.com/xippios/sdk-x/issues/24 sent as asked; the
    recorded lookups give the guard @USDA's id.

    NOT RECORDED: two posts of @USDA, a long one with its ``note_post``, composed from the
    OpenAPI document's ``Post`` in the shape of ``get_users_posts/usda_ten`` (conventions §10,
    kind 2).
    """
    sent = {
        "data": [
            {
                "id": "1",
                "author_id": USDA,
                "text": "Made-up start " * 20,
                "note_post": {"text": "Made-up whole text " * 70},
            },
            {"id": "2", "author_id": USDA, "text": "Made-up reply", "in_reply_to_user_id": "12"},
        ],
        "meta": {"result_count": 2},
    }
    shutil.copytree(FIXTURES / "get_users_by_usernames", scratch / "get_users_by_usernames")
    argv = ["get_users_posts", "made_up", f"id={USDA}", "max_results=5", f"post.fields={FOUR}"]
    with respx.mock(assert_all_called=True) as router:
        route = router.get(f"https://api.x.com/2/users/{USDA}/tweets").mock(
            return_value=httpx.Response(200, json=sent)
        )
        assert recorder.main(argv) == 0
    assert route.calls.last.request.url.params["post.fields"] == FOUR
    out = capsys.readouterr().out
    assert (
        "text lengths before the rewrite: data[0].text 280, data[0].note_post.text 1330, "
        "data[1].text 13"
    ) in out
    assert "Made-up" not in out
    written = (scratch / "get_users_posts" / "made_up.json").read_text(encoding="utf-8")
    assert "Made-up" not in written


def test_main_sends_the_wrong_key_and_records_the_401(
    recorder: ModuleType, scratch: Path, placeholder_api_key: str
) -> None:
    """The recorded request and its recorded answer, recorded again."""
    recorded = loaded("get_users_by_usernames", "wrong_key")
    with respx.mock(assert_all_called=True) as router:
        route = router.get(recorded.request.url).mock(return_value=response_from_fixture(recorded))
        argv = ["get_users_by_usernames", "wrong", "usernames=XDevelopers", "--wrong-key"]
        assert recorder.main(argv) == 0
    assert route.calls.last.request.headers["Authorization"] == "Bearer not-a-valid-key"
    written = load_fixture(scratch / "get_users_by_usernames" / "wrong.json")
    assert (written.response.status, written.response.body) == (401, recorded.response.body)


def test_main_refuses_before_any_request(
    recorder: ModuleType, scratch: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with respx.mock(assert_all_called=False) as router:
        route = router.route()
        assert recorder.main(["get_users_by_usernames", "other", "usernames=someone"]) == 1
    assert route.call_count == 0
    assert not scratch.exists()
    assert "not recorded" in capsys.readouterr().out


def test_main_writes_nothing_when_the_unknown_exists(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The step's refusal, after the request: the print says that it was sent.

    NOT RECORDED: a user, composed from the OpenAPI document's ``User`` in the shape of
    ``get_users_by_usernames/partial_errors`` (conventions §10, kind 2).
    """
    found = {"data": [{"id": "12", "username": "made_up_handle", "name": "Made Up"}]}
    with respx.mock(assert_all_called=True) as router:
        router.get("https://api.x.com/2/users/by").mock(
            return_value=httpx.Response(200, json=found)
        )
        argv = ["get_users_by_usernames", "unknown", "usernames=made_up_handle", "--unknown"]
        assert recorder.main(argv) == 1
    assert not (scratch / "get_users_by_usernames" / "unknown.json").exists()
    out = capsys.readouterr().out
    assert "though the request was sent: the unknown username belongs to an account" in out
    assert "made_up_handle" not in out


def test_main_records_a_lists_members_rewritten(
    recorder: ModuleType, scratch: Path, placeholder_api_key: str
) -> None:
    """The List id fills the path; a member who is not one of the three loses handle, name
    and location, keeps id and metrics.

    NOT RECORDED: a member, composed from the OpenAPI document's ``User`` in the shape of
    ``get_lists_members/xdevelopers_list_ten`` (conventions §10, kind 2).
    """
    sent = {
        "data": [
            {
                "id": "12",
                "username": "made_up_member",
                "name": "Made Up Member",
                "location": "Made Up Town",
                "public_metrics": {
                    "followers_count": 3,
                    "following_count": 2,
                    "tweet_count": 1,
                    "listed_count": 0,
                },
            }
        ],
        "meta": {"result_count": 1},
    }
    argv = [
        "get_lists_members",
        "made_up",
        f"id={LIST_ID}",
        "max_results=1",
        "user.fields=location,public_metrics",
    ]
    with respx.mock(assert_all_called=True) as router:
        route = router.get(f"https://api.x.com/2/lists/{LIST_ID}/members").mock(
            return_value=httpx.Response(200, json=sent)
        )
        assert recorder.main(argv) == 0
    assert route.call_count == 1
    written = (scratch / "get_lists_members" / "made_up.json").read_text(encoding="utf-8")
    assert "Made Up" not in written
    assert "made_up_member" not in written
    (member,) = json.loads(json.loads(written)["response"]["body"])["data"]
    assert (member["username"], member["name"], member["location"]) == (
        "[username rewritten]",
        "[name rewritten]",
        "[location rewritten]",
    )
    assert (member["id"], member["public_metrics"]) == ("12", sent["data"][0]["public_metrics"])  # type: ignore[index]


def test_main_records_a_users_lists_rewritten(
    recorder: ModuleType, scratch: Path, placeholder_api_key: str
) -> None:
    """The user id fills the path, the guard reads it from the recorded lookups, and each
    List's name and description are rewritten before the one write.

    NOT RECORDED: two Lists, composed from the OpenAPI document's ``GetUsersOwnedListsResponse``
    (conventions §10, kind 2).
    """
    shutil.copytree(FIXTURES / "get_users_by_usernames", scratch / "get_users_by_usernames")
    argv = [
        "get_users_owned_lists",
        "made_up",
        f"id={XDEVELOPERS}",
        "max_results=2",
        f"list.fields={LIST_FIELDS}",
    ]
    with respx.mock(assert_all_called=True) as router:
        route = router.get(f"https://api.x.com/2/users/{XDEVELOPERS}/owned_lists").mock(
            return_value=httpx.Response(200, json=made_up_lists())
        )
        assert recorder.main(argv) == 0
    assert dict(route.calls.last.request.url.params) == {
        "max_results": "2",
        "list.fields": LIST_FIELDS,
    }
    written = (scratch / "get_users_owned_lists" / "made_up.json").read_text(encoding="utf-8")
    assert "Made-up" not in written
    names = [item["name"] for item in json.loads(json.loads(written)["response"]["body"])["data"]]
    assert names == ["[name rewritten]", "[name rewritten]"]


def test_main_records_a_list_by_id_rewritten(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The List id fills the path and leaves the query, the estimate is that of one List, and
    the name and the description of the one List in ``data`` are rewritten before the write.

    NOT RECORDED: a List, composed from the OpenAPI document's ``GetListsByIdResponse``
    (conventions §10, kind 2).
    """
    sent = {"data": made_up_lists()["data"][0]}
    argv = ["get_lists_by_id", "made_up", f"id={LIST_ID}", f"list.fields={LIST_FIELDS}"]
    with respx.mock(assert_all_called=True) as router:
        route = router.get(f"https://api.x.com/2/lists/{LIST_ID}").mock(
            return_value=httpx.Response(200, json=sent)
        )
        assert recorder.main(argv) == 0
    assert route.call_count == 1
    assert dict(route.calls.last.request.url.params) == {"list.fields": LIST_FIELDS}
    written = (scratch / "get_lists_by_id" / "made_up.json").read_text(encoding="utf-8")
    assert "Made-up" not in written
    after = json.loads(json.loads(written)["response"]["body"])["data"]
    assert (after["name"], after["description"]) == ("[name rewritten]", "[description rewritten]")
    assert (after["id"], after["member_count"]) == ("1", 2)
    assert f"estimate: at most {LIST:.3f} USD" in capsys.readouterr().out


def test_main_records_the_balance_with_invented_figures(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``get_usage_credits`` takes no parameter, prints that it has no price, and writes the
    balance with its figures invented; neither the fixture nor the print holds one sent.

    NOT RECORDED: the OpenAPI document's ``GetUsageCreditsResponse`` (conventions §10, kind 2).
    """
    with respx.mock(assert_all_called=True) as router:
        route = router.get("https://api.x.com/2/usage/credits").mock(
            return_value=httpx.Response(200, json=made_up_balance())
        )
        assert recorder.main(["get_usage_credits", "made_up"]) == 0
    assert dict(route.calls.last.request.url.params) == {}
    written = (scratch / "get_usage_credits" / "made_up.json").read_text(encoding="utf-8")
    balance = json.loads(json.loads(written)["response"]["body"])["data"]
    assert balance["prepaid_balance"] == recorder.INVENTED_PREPAID
    out = capsys.readouterr().out
    assert (
        "estimate: no price; docs/upstream/pages/pricing.md states none for GET /2/usage/credits"
        in out
    )
    for figure in ("4.87", "-0.13", "7.77"):
        assert figure not in written, figure
        assert figure not in out, figure


def test_main_writes_a_rate_limited_case_from_a_429_alone(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A case named ``rate_limited`` promises X's 429, so the balance that X sends where its limit
    is not spent is refused after the request, and nothing is written. The print gives the status
    and the limit's headers, which say how far off the limit was, and no figure."""
    recorded = loaded("get_usage_credits", "balance")
    with respx.mock(assert_all_called=True) as router:
        route = router.get(recorded.request.url).mock(return_value=response_from_fixture(recorded))
        assert recorder.main(["get_usage_credits", "rate_limited"]) == 1
    assert route.call_count == 1
    assert not scratch.exists()
    out = capsys.readouterr().out
    assert "rate_limited.json, though the request was sent: " in out
    assert "from HTTP 429 alone, and X answered HTTP 200, x-rate-limit-limit: 30, " in out
    assert "x-rate-limit-remaining: 29" in out
    for figure in ("13.75", "12.5", "1.25"):
        assert figure in recorded.response.body, figure
        assert figure not in out, figure


def test_main_records_a_429_as_sent(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The recorded 429 of ``GET /2/usage/credits``, recorded again: it holds no balance and no X
    Content, so the rewrite leaves its body byte for byte, and its headers stand as sent."""
    recorded = loaded("get_usage_credits", "rate_limited")
    with respx.mock(assert_all_called=True) as router:
        route = router.get(recorded.request.url).mock(return_value=response_from_fixture(recorded))
        assert recorder.main(["get_usage_credits", "rate_limited"]) == 0
    assert route.call_count == 1
    written = load_fixture(scratch / "get_usage_credits" / "rate_limited.json")
    assert (written.response.status, written.response.body) == (429, recorded.response.body)
    assert written.response.headers == recorded.response.headers
    out = capsys.readouterr().out
    assert "HTTP 429, x-rate-limit-limit: 30, x-rate-limit-remaining: 0, " in out
    assert "0 values rewritten" in out


@pytest.mark.parametrize("wrapper", ["search_posts_recent", "search_posts_all"])
def test_main_refuses_a_search_beyond_the_three_accounts(
    recorder: ModuleType, scratch: Path, capsys: pytest.CaptureFixture[str], wrapper: str
) -> None:
    with respx.mock(assert_all_called=False) as router:
        route = router.route()
        argv = [wrapper, "other", "query=from:USDA OR wheat"]
        assert recorder.main(argv) == 1
    assert route.call_count == 0
    assert not scratch.exists()
    assert "a search returns the posts it matches" in capsys.readouterr().out


def test_the_conversations_admitted_are_the_three_accounts_posts(recorder: ModuleType) -> None:
    """A ``conversation_id:`` query is admitted for the id of a post of the three, as the
    recorded fixtures give it, and for no other id."""
    posts = recorder.account_post_ids()
    assert "2115806101480337475" in posts
    assert recorder.search_query_admitted("conversation_id:2115806101480337475")
    assert not recorder.search_query_admitted("conversation_id:2115806101480337476")
    assert not recorder.search_query_admitted("conversation_id:2115806101480337475 -is:reply")
    assert not recorder.search_query_admitted("(conversation_id:2115806101480337475)")


def test_main_records_the_usage_without_a_price(
    recorder: ModuleType,
    scratch: Path,
    placeholder_api_key: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``get_usage`` takes ``days`` and ``usage.fields``, prints that it has no price, and
    writes the answer as sent: it holds no text to rewrite.

    NOT RECORDED: the OpenAPI document's ``Usage`` with three of its fields, in the shape of
    ``get_usage/seven_days`` (conventions §10, kind 2).
    """
    sent = {"data": {"cap_reset_day": 1, "project_id": "1", "project_usage": "2"}}
    argv = ["get_usage", "made_up", "days=7"]
    with respx.mock(assert_all_called=True) as router:
        route = router.get("https://api.x.com/2/usage/tweets").mock(
            return_value=httpx.Response(200, json=sent)
        )
        assert recorder.main(argv) == 0
    assert dict(route.calls.last.request.url.params) == {"days": "7"}
    written = json.loads((scratch / "get_usage" / "made_up.json").read_text(encoding="utf-8"))
    assert json.loads(written["response"]["body"]) == sent
    out = capsys.readouterr().out
    assert "estimate: no price" in out
    assert "0 values rewritten" in out


def test_the_help_says_what_the_recorder_does(
    recorder: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--help`` describes the recorder by what it does, with no label it leaves
    unexplained; the environment pins the help's width and leaves its colours off."""
    monkeypatch.setenv("PYTHON_COLORS", "0")
    monkeypatch.setenv("COLUMNS", "200")
    with pytest.raises(SystemExit):
        recorder.parse_args(["--help"])
    printed = " ".join(capsys.readouterr().out.split())
    assert "Record one X API v2 request as a test fixture, X Content rewritten." in printed
