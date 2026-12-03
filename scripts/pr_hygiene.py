#!/usr/bin/env python3
"""AgentDuet PR hygiene: pull requests stay small, and code changes come with test changes.

Reads the pull request through the GitHub API; never checks out its code.
Environment: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_EVENT_PATH, MAX_CHANGED_LINES, REQUIRE_TESTS.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GENERATED, GitHub, load_event, maintainer_applied, write_summary  # noqa: E402

LARGE_LABEL = "large-pr"
NO_TESTS_LABEL = "no-tests-needed"
SOURCE = re.compile(r"\.(py|go|ts|tsx|js|jsx|mjs|cjs|rs|java|kt|rb|cs|swift)$")
TEST = re.compile(
    r"(^|/)(tests?|__tests__|spec|testdata)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$|(^|/)conftest\.py$"
)


def main() -> None:
    repo = os.environ["GITHUB_REPOSITORY"]
    gh = GitHub(os.environ["GITHUB_TOKEN"])
    number = load_event()["pull_request"]["number"]
    pr = gh.get(f"/repos/{repo}/pulls/{number}")
    labels = {label["name"] for label in pr.get("labels") or []}
    max_lines = int(os.environ.get("MAX_CHANGED_LINES") or 1000)
    require_tests = (os.environ.get("REQUIRE_TESTS") or "true").lower() == "true"

    files = gh.paginate(f"/repos/{repo}/pulls/{number}/files")
    counted = [f for f in files if not GENERATED.search(f["filename"])]
    changed = sum(f["additions"] + f["deletions"] for f in counted)
    source = [
        f["filename"] for f in counted
        if f["status"] != "removed" and SOURCE.search(f["filename"]) and not TEST.search(f["filename"])
    ]
    tests = [f["filename"] for f in files if TEST.search(f["filename"])]

    problems, notes = [], []
    if changed > max_lines:
        who = maintainer_applied(gh, repo, number, LARGE_LABEL, labels)
        if who:
            notes.append(f"{changed} changed lines (limit {max_lines}): accepted by {who} (`{LARGE_LABEL}`).")
        else:
            problems.append(
                f"{changed} changed lines, over the limit of {max_lines} (lockfiles and generated code "
                f"not counted). Split the pull request, or an org lead (admin) can apply `{LARGE_LABEL}`."
            )
    if require_tests and source and not tests:
        who = maintainer_applied(gh, repo, number, NO_TESTS_LABEL, labels)
        if who:
            notes.append(f"Code changed without test changes: accepted by {who} (`{NO_TESTS_LABEL}`).")
        else:
            problems.append(
                "Code changed but no tests were added or updated ("
                + ", ".join(f"`{p}`" for p in source[:10]) + (" …" if len(source) > 10 else "")
                + f"). Add tests, or an org lead (admin) can apply `{NO_TESTS_LABEL}`."
            )

    lines = [f"## PR hygiene\n\n{changed} changed lines · {len(source)} source file(s) · {len(tests)} test file(s)"]
    lines += [f"- ⚠️ {n}" for n in notes] + [f"- ❌ {p}" for p in problems]
    if not problems:
        lines.append("- ✅ Passed")
    write_summary("\n".join(lines))
    for p in problems:
        print(f"::error::{p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
