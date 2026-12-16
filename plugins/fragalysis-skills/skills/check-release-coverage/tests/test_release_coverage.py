"""Tests for the sub-issue coverage logic in release_coverage."""
import pathlib
import sys

# Make the sibling scripts/ directory importable.
_SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from release_coverage import (  # noqa: E402
    Issue,
    Parent,
    ReleaseTicket,
    build_coverage,
    format_report,
    issue_from_content,
    label_marker,
)


def _issue(
    number,
    owner="m2ms",
    repo="fragalysis-frontend",
    title="An issue",
    parent=None,
    labels=(),
):
    return Issue(
        owner=owner,
        repo=repo,
        number=number,
        title=title,
        url=f"https://github.com/{owner}/{repo}/issues/{number}",
        parent=parent,
        labels=labels,
    )


def _parent(number, owner="m2ms", repo="fragalysis-frontend", title=None):
    return Parent(
        owner=owner,
        repo=repo,
        number=number,
        title=title or f"Release 2026.0{number}.1",
        url=f"https://github.com/{owner}/{repo}/issues/{number}",
    )


def _release(number, owner="m2ms", repo="fragalysis-frontend", title=None):
    return ReleaseTicket(
        owner=owner,
        repo=repo,
        number=number,
        title=title or f"Release 2026.0{number}.1",
        url=f"https://github.com/{owner}/{repo}/issues/{number}",
    )


# --- issue_from_content -----------------------------------------------------


def _content(number, title, parent=None, labels=()):
    return {
        "__typename": "Issue",
        "number": number,
        "title": title,
        "url": f"https://github.com/m2ms/fragalysis-frontend/issues/{number}",
        "repository": {
            "name": "fragalysis-frontend",
            "owner": {"login": "m2ms"},
        },
        "labels": {"nodes": [{"name": label} for label in labels]},
        "parent": parent,
    }


def test_an_issue_without_a_parent_reads_back_parentless():
    issue = issue_from_content(_content(1964, "L/R unification"))
    assert issue.number == 1964
    assert issue.owner == "m2ms"
    assert issue.repo == "fragalysis-frontend"
    assert issue.title == "L/R unification"
    assert issue.parent is None


def test_a_parent_is_read_with_its_own_repository():
    content = _content(
        1964,
        "L/R unification",
        parent=_content(2078, "Release 2026.07.2"),
    )
    issue = issue_from_content(content)
    assert issue.parent == Parent(
        owner="m2ms",
        repo="fragalysis-frontend",
        number=2078,
        title="Release 2026.07.2",
        url="https://github.com/m2ms/fragalysis-frontend/issues/2078",
    )


def test_an_issue_reads_back_its_labels():
    content = _content(
        1749, "L/R uni", labels=["fragalysis-backend", "needs-triage"]
    )
    issue = issue_from_content(content)
    assert issue.labels == ("fragalysis-backend", "needs-triage")


def test_an_issue_with_no_labels_field_defaults_to_none():
    content = _content(1749, "L/R uni")
    del content["labels"]
    issue = issue_from_content(content)
    assert issue.labels == ()


# --- build_coverage ---------------------------------------------------------


def test_an_issue_parented_by_a_release_ticket_is_covered():
    approved = [_issue(1964, parent=_parent(2078))]
    coverage = build_coverage(approved, [_release(2078)])
    assert coverage.orphans == []
    assert coverage.wrong_parent == []
    assert coverage.covered[0][1].number == 2078


def test_an_issue_with_no_parent_is_an_orphan():
    approved = [_issue(1964, parent=_parent(2078)), _issue(2275)]
    coverage = build_coverage(approved, [_release(2078)])
    assert [i.number for i in coverage.orphans] == [2275]


def test_an_issue_parented_by_a_non_release_ticket_is_flagged():
    approved = [_issue(1964, parent=_parent(900, title="Epic: viewer"))]
    coverage = build_coverage(approved, [_release(2078)])
    assert coverage.orphans == []
    issue, parent = coverage.wrong_parent[0]
    assert issue.number == 1964
    assert parent.number == 900


def test_a_parent_in_another_repo_is_not_matched_by_number_alone():
    parent = _parent(2078, repo="fragalysis-backend")
    approved = [_issue(1964, parent=parent)]
    coverage = build_coverage(approved, [_release(2078)])
    assert coverage.covered[0][1] is None
    assert coverage.wrong_parent[0][1].repo == "fragalysis-backend"


def test_a_cross_repo_issue_is_covered_by_its_own_release_ticket():
    approved = [
        _issue(42, repo="fragalysis-backend", parent=_parent(2078)),
    ]
    coverage = build_coverage(approved, [_release(2078)])
    assert coverage.orphans == []
    assert coverage.wrong_parent == []


def test_owner_and_repo_matching_is_case_insensitive():
    parent = _parent(2078, owner="M2MS", repo="Fragalysis-Frontend")
    approved = [_issue(1964, parent=parent)]
    coverage = build_coverage(approved, [_release(2078)])
    assert coverage.covered[0][1].number == 2078


def test_each_release_lists_the_approved_issues_it_covers():
    approved = [
        _issue(1964, parent=_parent(2078)),
        _issue(1965, parent=_parent(2078)),
    ]
    releases = [_release(2078), _release(2079)]
    coverage = build_coverage(approved, releases)
    assert [i.number for i in coverage.by_release[releases[0]]] == [1964, 1965]
    assert coverage.by_release[releases[1]] == []


def test_no_approved_issues_gives_empty_coverage():
    coverage = build_coverage([], [_release(2078)])
    assert coverage.covered == []
    assert coverage.orphans == []
    assert coverage.wrong_parent == []


# --- label_marker ------------------------------------------------------------


def test_label_marker_flags_a_backend_labelled_issue():
    issue = _issue(1, labels=("fragalysis-backend",))
    assert label_marker(issue) == "b/e"


def test_label_marker_flags_a_frontend_labelled_issue():
    issue = _issue(1, labels=("fragalysis-frontend",))
    assert label_marker(issue) == "f/e"


def test_label_marker_flags_both_backend_and_frontend_in_a_fixed_order():
    issue = _issue(1, labels=("fragalysis-frontend", "fragalysis-backend"))
    assert label_marker(issue) == "b/e f/e"


def test_label_marker_ignores_unrelated_labels():
    issue = _issue(1, labels=("bug", "priority-high"))
    assert label_marker(issue) == ""


# --- format_report ----------------------------------------------------------


def test_the_report_marks_a_backend_labelled_orphan():
    approved = [_issue(2275, title="Broken thing", labels=("fragalysis-backend",))]
    report = format_report(build_coverage(approved, []))
    assert "b/e" in report


def test_the_report_marks_a_frontend_labelled_covered_issue():
    approved = [
        _issue(1964, parent=_parent(2078), labels=("fragalysis-frontend",))
    ]
    report = format_report(build_coverage(approved, [_release(2078)]))
    assert "f/e" in report


def test_the_report_names_every_orphan():
    approved = [_issue(2275, title="Broken thing")]
    report = format_report(build_coverage(approved, []))
    assert "2275" in report
    assert "Broken thing" in report


def test_the_report_names_the_release_that_covers_an_issue():
    approved = [_issue(1964, parent=_parent(2078))]
    report = format_report(build_coverage(approved, [_release(2078)]))
    assert "2078" in report


def test_the_report_names_a_wrong_parent():
    parent = _parent(900, title="Epic: viewer")
    approved = [_issue(1964, parent=parent)]
    report = format_report(build_coverage(approved, [_release(2078)]))
    assert "900" in report
    assert "Epic: viewer" in report


if __name__ == "__main__":
    import pytest

    sys.exit(pytest.main([__file__, "-q"]))
