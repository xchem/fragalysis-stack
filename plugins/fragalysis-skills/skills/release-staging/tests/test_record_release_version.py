"""Tests for record_release_version: the versions in a Release ticket body."""
import pathlib
import subprocess
import sys

import pytest

# Make the sibling scripts/ directory importable.
_SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from record_release_version import (  # noqa: E402
    TicketEditError,
    record_version,
    version_read_by_stack_release,
)

ISSUES = "---\n### Issues released to production\n\n- #2469 RHS export\n"


def test_adds_the_line_to_an_empty_body():
    assert record_version("", "backend", "2026.12.2") == "## Backend 2026.12.2\n"
    assert record_version("\n", "backend", "2026.12.2") == "## Backend 2026.12.2\n"


def test_adds_the_line_above_the_existing_text():
    body = "Moorhen proof-of-concept #1812\n"
    assert record_version(body, "backend", "2026.12.2") == (
        "## Backend 2026.12.2\n\nMoorhen proof-of-concept #1812\n"
    )


def test_puts_the_frontend_below_the_backend():
    body = f"## Backend 2026.12.2\n\n{ISSUES}"
    assert record_version(body, "frontend", "2026.12.3") == (
        f"## Backend 2026.12.2\n## Frontend 2026.12.3\n\n{ISSUES}"
    )


def test_puts_the_backend_above_the_frontend():
    body = "## Frontend 2026.12.3\n"
    assert record_version(body, "backend", "2026.12.2") == (
        "## Backend 2026.12.2\n## Frontend 2026.12.3\n"
    )


@pytest.mark.parametrize("line", [
    "## Backend {}",
    "Backend {}",
    "- Backend: {}",
    "* **Backend**: {}",
    "backend - v{}",
])
def test_replaces_an_existing_version_and_keeps_the_format(line):
    body = "Text\n" + line.format("2026.12.1") + "\nFrontend 2026.12.1\n"
    expected = "Text\n" + line.format("2026.12.2") + "\nFrontend 2026.12.1\n"
    assert record_version(body, "backend", "2026.12.2") == expected


def test_makes_no_change_when_the_version_is_recorded():
    body = f"Backend 2026.12.2\nFrontend 2026.12.2\n\n{ISSUES}"
    assert record_version(body, "backend", "2026.12.2") == body
    assert record_version(body, "frontend", "2026.12.2") == body


def test_keeps_windows_line_ends():
    body = "Backend 2026.12.1\r\nText\r\n"
    assert record_version(body, "backend", "2026.12.2") == (
        "Backend 2026.12.2\r\nText\r\n"
    )


def test_does_not_replace_a_version_in_a_sentence():
    body = "The backend needs RDKit 2025.3.1 now\n"
    assert record_version(body, "backend", "2026.12.2") == f"## Backend 2026.12.2\n\n{body}"


def test_the_stack_release_reads_both_versions():
    body = "The frontend and backend use RDKit 2025.3.1\n"
    body = record_version(body, "frontend", "2026.12.3")
    body = record_version(body, "backend", "2026.12.2")
    assert version_read_by_stack_release(body, "backend") == "2026.12.2"
    assert version_read_by_stack_release(body, "frontend") == "2026.12.3"


def test_rejects_two_version_lines():
    with pytest.raises(TicketEditError, match="2 Backend version lines"):
        record_version("Backend 2026.12.1\nBackend 2026.12.2\n", "backend", "2026.12.3")


def test_rejects_a_line_that_the_stack_release_does_not_read():
    body = "The backend needs RDKit 2025.3.1\nBackend 2026.12.1\n"
    with pytest.raises(TicketEditError, match="2025.3.1"):
        record_version(body, "backend", "2026.12.2")


@pytest.mark.parametrize("tag", ["v2026.12.2", "2026.12", "2026.12.2-rc.1", ""])
def test_rejects_a_tag_that_is_not_a_production_tag(tag):
    with pytest.raises(TicketEditError, match="production tag"):
        record_version("", "backend", tag)


def _run(*arguments, body=""):
    return subprocess.run(
        [sys.executable, str(_SCRIPTS / "record_release_version.py"), *arguments],
        input=body, capture_output=True, text=True, check=False,
    )


def test_command_prints_the_new_body():
    result = _run("frontend", "2026.12.2", body="Backend 2026.12.2\n")
    assert result.returncode == 0
    assert result.stdout == "Backend 2026.12.2\n## Frontend 2026.12.2\n"


def test_command_prints_no_body_on_an_error():
    result = _run("backend", "latest", body="Text\n")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "ERROR" in result.stderr


def test_command_rejects_an_unknown_repository():
    assert _run("stack", "2026.12.2").returncode == 2


def test_command_keeps_windows_line_ends():
    result = subprocess.run(
        [sys.executable, str(_SCRIPTS / "record_release_version.py"),
         "backend", "2026.12.2"],
        input="Backend 2026.12.1\r\nCafé\r\n".encode(),
        capture_output=True, check=False,
    )
    assert result.stdout == "Backend 2026.12.2\r\nCafé\r\n".encode()
