"""Enforcer: Actions on at org and repository level; private vulnerability reporting (scripts/enforce.py).

Run: python -m unittest discover -s tests
"""

import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from enforce import Enforcer  # noqa: E402

REPO = {"name": "agentduet-team", "id": 42}


class FakeGitHub:
    def __init__(self, in_org=True, repo_enabled=True, pvr=True):
        self.in_org, self.repo_enabled, self.pvr = in_org, repo_enabled, pvr
        self.puts = []

    def paginate(self, path):
        assert path == "/orgs/AgentDuet/actions/permissions/repositories", path
        return [{"name": "agentduet-team"}] if self.in_org else [{"name": "other"}]

    def get(self, path):
        if path.endswith("/actions/permissions"):
            return {"enabled": self.repo_enabled}
        if path.endswith("/private-vulnerability-reporting"):
            return {"enabled": self.pvr}
        raise AssertionError(path)

    def put(self, path, body=None):
        self.puts.append((path, body))


def enforcer(gh, apply):
    return Enforcer(gh, {"org": "AgentDuet"}, apply=apply, prune=False)


class ActionsEnabled(unittest.TestCase):
    def run_check(self, apply, **state):
        gh = FakeGitHub(**state)
        e = enforcer(gh, apply)
        e.check_actions_enabled(REPO)
        return gh.puts, e.rows[-1]

    def test_both_on_is_ok(self):
        puts, row = self.run_check(True)
        self.assertEqual(puts, [])
        self.assertEqual(row[2], "ok")

    def test_repository_switch_off_is_turned_on(self):
        puts, row = self.run_check(True, repo_enabled=False)
        self.assertEqual(puts, [("/repos/AgentDuet/agentduet-team/actions/permissions", {"enabled": True})])
        self.assertEqual(row[2], "fixed")
        self.assertIn("off in the repository", row[3])

    def test_org_list_missing_is_added(self):
        puts, row = self.run_check(True, in_org=False)
        self.assertEqual(puts, [("/orgs/AgentDuet/actions/permissions/repositories/42", None)])
        self.assertIn("not allowed by the org", row[3])

    def test_report_only_changes_nothing(self):
        puts, row = self.run_check(False, in_org=False, repo_enabled=False)
        self.assertEqual(puts, [])
        self.assertEqual(row[2], "drift")


class PrivateVulnerabilityReporting(unittest.TestCase):
    def run_check(self, apply, pvr):
        gh = FakeGitHub(pvr=pvr)
        e = enforcer(gh, apply)
        e.check_private_vulnerability_reporting(REPO)
        return gh.puts, e.rows[-1][2]

    def test_turned_on_when_applying(self):
        puts, status = self.run_check(True, False)
        self.assertEqual(puts, [("/repos/AgentDuet/agentduet-team/private-vulnerability-reporting", None)])
        self.assertEqual(status, "fixed")

    def test_already_on_is_left_alone(self):
        puts, status = self.run_check(True, True)
        self.assertEqual((puts, status), ([], "ok"))

    def test_report_only_changes_nothing(self):
        puts, status = self.run_check(False, False)
        self.assertEqual((puts, status), ([], "drift"))


if __name__ == "__main__":
    unittest.main()
