"""Tests for set_backend_image_tag (the stack build workflow edit)."""
import pathlib
import sys

import pytest

# Make the sibling scripts/ directory importable.
_SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from set_backend_image_tag import (  # noqa: E402
    WorkflowEditError,
    set_backend_image_tag,
)

_FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "build-main.yaml"


def _workflow_text():
    return _FIXTURE.read_text()


def test_sets_the_backend_image_tag():
    new_text, _ = set_backend_image_tag(_workflow_text(), "2026.11.2")
    assert "  BE_IMAGE_TAG: 2026.11.2\n" in new_text


def test_keeps_the_frontend_image_tag():
    new_text, frontend_tag = set_backend_image_tag(
        _workflow_text(), "2026.11.2"
    )
    assert "  FE_IMAGE_TAG: 2026.10.2\n" in new_text
    assert frontend_tag == "2026.10.2"


def test_changes_only_one_line():
    old_lines = _workflow_text().splitlines()
    new_text, _ = set_backend_image_tag(_workflow_text(), "2026.11.2")
    new_lines = new_text.splitlines()
    assert len(new_lines) == len(old_lines)
    changed = [
        (old, new) for old, new in zip(old_lines, new_lines) if old != new
    ]
    assert changed == [
        ("  BE_IMAGE_TAG: 2026.11.1", "  BE_IMAGE_TAG: 2026.11.2")
    ]


@pytest.mark.parametrize(
    "bad_tag",
    ["2026.11", "v2026.11.2", "2026.11.2-rc.1", "", "latest"],
)
def test_rejects_a_tag_that_is_not_a_production_tag(bad_tag):
    with pytest.raises(WorkflowEditError):
        set_backend_image_tag(_workflow_text(), bad_tag)


def test_rejects_the_same_tag():
    with pytest.raises(WorkflowEditError):
        set_backend_image_tag(_workflow_text(), "2026.11.1")


def test_fails_when_the_backend_tag_line_is_missing():
    text = _workflow_text().replace("  BE_IMAGE_TAG: 2026.11.1\n", "")
    with pytest.raises(WorkflowEditError):
        set_backend_image_tag(text, "2026.11.2")


def test_fails_when_the_frontend_tag_line_is_missing():
    text = _workflow_text().replace("  FE_IMAGE_TAG: 2026.10.2\n", "")
    with pytest.raises(WorkflowEditError):
        set_backend_image_tag(text, "2026.11.2")


def test_fails_when_the_backend_tag_line_is_duplicated():
    text = _workflow_text() + "  BE_IMAGE_TAG: 2026.09.1\n"
    with pytest.raises(WorkflowEditError):
        set_backend_image_tag(text, "2026.11.2")
