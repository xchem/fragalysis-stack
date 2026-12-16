"""Tests for release_position: where a finalised Release ticket goes."""
import json
import pathlib
import subprocess
import sys

# Make the sibling scripts/ directory importable.
_SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from release_position import after_item_id, is_pending  # noqa: E402

RELEASES = "Releases"


def _item(item_id, title, status=RELEASES):
    return {
        "id": item_id,
        "fieldValueByName": {"name": status},
        "content": {"title": title},
    }


def test_is_pending_for_question_marks():
    assert is_pending("Release 2026.??.? (Design navigation rework)")
    assert is_pending("Release 2026.12.? (FFF v1.2)")
    assert is_pending("release 2027.1.? (tag categories)")


def test_is_not_pending_for_a_full_version():
    assert not is_pending("Release 2026.12.1 (FFF v1.1)")
    assert not is_pending("Release 2026.05.5 (users booted out) [DONE]")


def test_is_not_pending_when_only_the_description_has_a_question_mark():
    assert not is_pending("Release 2026.12.1 (Why? Because)")


def test_is_not_pending_for_a_title_that_is_not_a_release():
    assert not is_pending("Fix the 2026.??.? download")


def test_goes_after_the_last_pending_ticket():
    items = [
        _item("A", "Release 2026.12.? (one)"),
        _item("R", "Release 2026.12.2 (the release)"),
        _item("B", "Release 2027.1.? (two)"),
        _item("C", "Release 2026.??.? (three)"),
        _item("D", "Release 2026.12.1 (released)"),
    ]
    assert after_item_id(items, "R", RELEASES) == "C"


def test_ignores_items_in_other_swimlanes():
    items = [
        _item("A", "Release 2026.12.? (one)"),
        _item("X", "Release 2026.??.? (other lane)", status="Backlog"),
        _item("R", "Release 2026.12.2 (the release)"),
        _item("D", "Release 2026.12.1 (released)"),
    ]
    assert after_item_id(items, "R", RELEASES) == "A"


def test_ignores_the_release_ticket_itself():
    items = [
        _item("A", "Release 2026.12.? (one)"),
        _item("R", "Release 2026.12.? (the release, not yet renamed)"),
    ]
    assert after_item_id(items, "R", RELEASES) == "A"


def test_goes_to_the_top_when_no_ticket_is_pending():
    items = [
        _item("D", "Release 2026.12.1 (released)"),
        _item("R", "Release 2026.12.2 (the release)"),
    ]
    assert after_item_id(items, "R", RELEASES) is None


def test_items_without_content_are_ignored():
    items = [
        {"id": "N", "fieldValueByName": None, "content": None},
        _item("A", "Release 2026.12.? (one)"),
        {"id": "M", "fieldValueByName": {"name": RELEASES}, "content": {}},
        _item("R", "Release 2026.12.2 (the release)"),
    ]
    assert after_item_id(items, "R", RELEASES) == "A"


def _run_script(items, *args):
    return subprocess.run(
        [sys.executable, str(_SCRIPTS / "release_position.py"), *args],
        input=json.dumps(items),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_command_line_prints_the_item_id():
    items = [
        _item("A", "Release 2026.12.? (one)"),
        _item("R", "Release 2026.12.2 (the release)"),
    ]
    assert _run_script(items, "R", RELEASES) == "A\n"


def test_command_line_prints_nothing_for_the_top():
    items = [_item("R", "Release 2026.12.2 (the release)")]
    assert _run_script(items, "R", RELEASES) == ""
