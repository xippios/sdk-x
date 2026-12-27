"""``docs/upstream/OBSERVED.md`` as committed: what X does but never documents.

sdk-core's conventions §3 keep these notes in one file written by hand, each with its evidence.
Core's family check holds the file's row in ``FETCHED.md``, the label and the date that open a
note's last paragraph and the files that its code spans cite (sdk-core ADR-0044, decision 1). The
tests here hold the rest, the package's own (ADR-0044, decision 3): the day of each sample, the
headings that the code cites, and that no dated note of what X answered stands outside the file
(https://github.com/xippios/sdk-x/issues/52).
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "docs" / "upstream"
PACKAGE_TEXT = [
    ROOT / "README.md",
    ROOT / "CLAUDE.md",
    ROOT / "docs" / "layout.md",
    ROOT / "scripts" / "reach_rate_limit.py",
    ROOT / "scripts" / "record_fixture.py",
    ROOT / "scripts" / "refresh_upstream.py",
    *sorted((ROOT / "src").rglob("*.py")),
]
"""The package's own text: its README, ``CLAUDE.md``, its layout, the script that reaches a rate
limit, the recorder and the snapshot script, and the modules."""
DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
DATES_NO_ANSWER = re.compile(
    r"""[`"']20\d\d-\d\d-\d\d"""
    r"|\bamendment(?: of)? 20\d\d-\d\d-\d\d"
    r"|\bon or after 2010-11-06"
)
"""A date that opens a value, an example of an argument; one that cites an amendment; and X's bound
of a time. The enumerations name the capture besides, which ``tests/test_api.py`` holds."""


def flat(path: Path) -> str:
    """The text of ``path`` in one line, so that a wrapped sentence is read whole."""
    return " ".join(path.read_text(encoding="utf-8").split())


def notes() -> dict[str, str]:
    """Each note's heading and its probe, the last paragraph."""
    text = (UPSTREAM / "OBSERVED.md").read_text(encoding="utf-8")
    parts = re.split(r"^#{2,3} (.+)$", text, flags=re.MULTILINE)
    bodies = zip(parts[1::2], parts[2::2], strict=True)
    return {
        heading: " ".join(body.strip().split("\n\n")[-1].split())
        for heading, body in bodies
        if body.strip()
    }


def test_a_sample_was_recorded_on_a_day_that_its_probe_gives() -> None:
    found = [
        (heading, sample, DATE.findall(probe))
        for heading, probe in notes().items()
        for sample in re.findall(r"`(tests/fixtures/[^`]+\.json)`", probe)
    ]
    assert found
    for heading, sample, days in found:
        recorded_at = json.loads((ROOT / sample).read_text(encoding="utf-8"))["recorded_at"]
        assert recorded_at[:10] in days, f"{heading}: {sample}"


def test_each_note_that_the_code_cites_exists() -> None:
    """A citation is the file and the note's heading in quotes, and every module that follows a
    note has one."""
    citation = re.compile(r'OBSERVED\.md``, ((?:"[^"]+"(?:, | and )?)+)')
    cited = {
        path.name: re.findall(r'"([^"]+)"', " ".join(citation.findall(flat(path))))
        for path in PACKAGE_TEXT
        if path.suffix == ".py"
    }
    headings = {heading for found in cited.values() for heading in found}
    assert headings - set(notes()) == set()
    for name in (
        "models.py",
        "_client.py",
        "tasks.py",
        "get_users_by_usernames.py",
        "reach_rate_limit.py",
    ):
        assert cited[name], name


@pytest.mark.parametrize("path", PACKAGE_TEXT, ids=lambda path: str(path.relative_to(ROOT)))
def test_no_dated_note_stands_outside_the_notes(path: Path) -> None:
    """What X was seen to do stands once, with its probe, and the package's own text cites it. A
    fixture gives the day of its recording, and ``FETCHED.md`` that of the snapshot."""
    text = DATES_NO_ANSWER.sub("", flat(path))
    if path.name == "models.py":
        text = re.sub(r"snapshot of \S+ \(https://api\.x\.com/2/openapi\.json\)", "", text)
    dated = [text[max(0, match.start() - 60) : match.end()] for match in DATE.finditer(text)]
    assert dated == []


def test_the_readme_lists_the_notes() -> None:
    documents = flat(ROOT / "README.md").partition("## Documents")[2].partition("## ")[0]
    assert "/blob/main/docs/upstream/OBSERVED.md)" in documents
