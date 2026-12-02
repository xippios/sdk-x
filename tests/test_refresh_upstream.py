"""``scripts/refresh_upstream.py``'s own part, offline: its ``Snapshot`` and its two hooks.

The fetch, the attribution check, ``FETCHED.md``, the write and ``--check`` are the frame's
(``xippios.core.refresh``, sdk-core ADR-0062), and core's tests hold them. The tests here run
the declaration over the committed files, as ``--check`` runs it over X's answers, and hold what
``reduce`` refuses and what ``canonical`` reads past. Nothing here sends a request or writes
under ``docs/upstream/``.
"""

import dataclasses
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import httpx
import pytest
import respx
from xippios.core.refresh import Page, Response, run

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "refresh_upstream.py"
UPSTREAM = ROOT / "docs" / "upstream"


@pytest.fixture(scope="module")
def script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("refresh_upstream", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def document_page(script: ModuleType) -> Page:
    """The page of the OpenAPI document."""
    pages: tuple[Page, ...] = script.SNAPSHOT.pages
    (page,) = [page for page in pages if page.url == script.SPEC_URL]
    return page


def test_the_snapshot_keeps_the_committed_files(script: ModuleType) -> None:
    """15 pages, the HTML introduction alone without a file: every file under
    ``docs/upstream/`` that is not ``FETCHED.md`` or, written by hand, ``OBSERVED.md``."""
    pages = script.SNAPSHOT.pages
    assert len(pages) == 15
    assert [page.url for page in pages if page.file is None] == [script.DOCS_URL]
    committed = {
        path.relative_to(UPSTREAM).as_posix() for path in UPSTREAM.rglob("*") if path.is_file()
    }
    kept = {page.file for page in pages if page.file is not None}
    assert kept == committed - {"FETCHED.md", "OBSERVED.md"}
    assert script.SNAPSHOT.out == UPSTREAM


def test_a_check_over_the_committed_files_finds_none_changed(
    script: ModuleType, respx_mock: respx.MockRouter, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each page holds its title and the statements recorded from it and states no other, one
    request each and none with a key: a title, a statement or a word of ``VOCABULARY`` that the
    script has wrong stops the run here.

    NOT RECORDED: the committed files, read verbatim from the snapshot (conventions §10, kind
    1), and the HTML introduction, which the snapshot keeps no copy of, composed of the link
    that ``FETCHED.md`` records from its footer (kind 2).
    """
    (terms,) = [item for item in script.ATTRIBUTION if item.source == script.DOCS_URL]
    footer = f'<html><footer><a href="{terms.link}">{terms.text}</a></footer></html>'
    for page in script.SNAPSHOT.pages:
        if page.file is None:
            answer = httpx.Response(200, html=footer)
        else:
            kind = "application/json" if page.url == script.SPEC_URL else "text/markdown"
            content = (UPSTREAM / page.file).read_bytes()
            answer = httpx.Response(200, content=content, headers={"content-type": kind})
        respx_mock.get(page.url).mock(return_value=answer)
    run(dataclasses.replace(script.SNAPSHOT, pause=0), ["--check"])
    printed = capsys.readouterr()
    lines = (printed.out + printed.err).splitlines()
    differ = {line.split("differs: ")[1] for line in lines if "differs: " in line}
    assert differ <= {"FETCHED.md"}, "a row's measures and note are the capture's own"
    assert lines[-1].startswith("15 requests sent")
    assert not any("authorization" in call.request.headers for call in respx_mock.calls)


@pytest.mark.parametrize(
    ("body", "said"),
    [
        (b'{"openapi": "3.0.0", "info": {"title": "X Ads API"}}', "its info.title is not"),
        (b'{"title": "X API v2"}', "it is not an OpenAPI 3 document"),
        (b"[]", "it is not an OpenAPI 3 document"),
        (b"<html></html>", "not usable JSON"),
    ],
)
def test_another_document_at_the_documents_address_stops_the_run(
    script: ModuleType, body: bytes, said: str
) -> None:
    """The body is an input of the test, not an answer from X."""
    page = document_page(script)
    answer = Response(
        url=page.url,
        status=200,
        body=body,
        content_type="application/json",
        etag=None,
        last_modified=None,
        redirects=(),
    )
    with pytest.raises(SystemExit, match=said):
        script.SNAPSHOT.reduce(page, answer)


def test_the_check_reads_past_the_order_of_the_scope_lists_alone(script: ModuleType) -> None:
    """X serves the scope lists of the document's security requirements in a new order on each
    request: the committed document with each list turned round compares the same, and with
    another change, or in another form, it does not. The other pages compare as written."""
    page = document_page(script)
    assert page.file is not None
    committed = (UPSTREAM / page.file).read_bytes()
    canonical = script.SNAPSHOT.canonical

    def written(document: object) -> bytes:
        return json.dumps(document, indent=2, ensure_ascii=False).encode("utf-8")

    document = json.loads(committed)
    assert written(document) == committed, "the form that X serves"
    turned = 0
    for path in document["paths"].values():
        for operation in path.values():
            for requirement in operation.get("security", []) if isinstance(operation, dict) else ():
                for scopes in requirement.values():
                    turned += scopes != scopes[::-1]
                    scopes.reverse()
    assert turned > 100
    assert written(document) != committed
    assert canonical(page, written(document)) == canonical(page, committed)
    document["info"]["version"] = "0"
    assert canonical(page, written(document)) != canonical(page, committed)
    compact = json.dumps(json.loads(committed)).encode("utf-8")
    assert canonical(page, compact) == compact
    assert canonical(script.SNAPSHOT.pages[0], committed) == committed
