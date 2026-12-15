"""Enforcer: merged pull request branches are deleted automatically (scripts/enforce.py).

Run: python -m unittest discover -s tests
"""

import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from enforce import Enforcer  # noqa: E402


class FakeGitHub:
    def __init__(self, delete_branch_on_merge):
        self.repo = {"name": "agentduet-samples", "delete_branch_on_merge": delete_branch_on_merge}
        self.patches = []

    def get(self, path):
        assert path == "/repos/AgentDuet/agentduet-samples", path
        return dict(self.repo)

    def patch(self, path, body):
        self.patches.append((path, body))


class DeleteBranchOnMerge(unittest.TestCase):
    def run_check(self, current, apply):
        gh = FakeGitHub(current)
        enforcer = Enforcer(gh, {"org": "AgentDuet"}, apply=apply, prune=False)  # all this check reads
        # The org listing omits delete_branch_on_merge, so the check must read the repository itself.
        enforcer.check_delete_branch_on_merge({"name": "agentduet-samples"})
        return gh.patches, enforcer.rows[-1][2]

    def test_turned_on_when_applying(self):
        patches, status = self.run_check(False, apply=True)
        self.assertEqual(patches, [("/repos/AgentDuet/agentduet-samples", {"delete_branch_on_merge": True})])
        self.assertEqual(status, "fixed")

    def test_report_only_changes_nothing(self):
        patches, status = self.run_check(False, apply=False)
        self.assertEqual(patches, [])
        self.assertEqual(status, "drift")

    def test_already_on_is_left_alone(self):
        patches, status = self.run_check(True, apply=True)
        self.assertEqual(patches, [])
        self.assertEqual(status, "ok")

    def test_missing_value_counts_as_off_when_applying(self):
        # An admin token always sees the setting; if it's missing anyway, turn it on.
        patches, status = self.run_check(None, apply=True)
        self.assertEqual(status, "fixed")
        # Report only: a read-only token can't see it (tests/test_enforce_readonly.py).


if __name__ == "__main__":
    unittest.main()
