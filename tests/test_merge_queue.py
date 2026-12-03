"""Merge queue support: the AI review result carried onto queue commits, and the enforcer's ruleset.

Run: python -m unittest discover -s tests
"""

import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from ai_review import latest_review_state, queue_verdict, queued_pull_requests  # noqa: E402
from enforce import Enforcer  # noqa: E402

REPO = "AgentDuet/agentduet-samples"
SHA = "0123456789abcdef0123456789abcdef01234567"


def run(event="merge_group", branch=f"gh-readonly-queue/main/pr-13-{SHA}", repo=REPO):
    return {"event": event, "head_branch": branch, "head_repository": {"full_name": repo}}


def status(state, login="github-actions[bot]", context="agentduet/ai-review"):
    return {"state": state, "context": context, "creator": {"login": login}}


class QueuedPullRequest(unittest.TestCase):
    def test_queue_branch_gives_the_pull_request_number(self):
        self.assertEqual(queued_pull_requests(run(), REPO), [13])
        self.assertEqual(queued_pull_requests(run(branch=f"gh-readonly-queue/release/v2/pr-7-{SHA}"), REPO), [7])

    def test_a_branch_naming_several_pull_requests_gives_all_of_them(self):
        branch = f"gh-readonly-queue/main/pr-12-{SHA}-pr-13-{SHA}"
        self.assertEqual(queued_pull_requests(run(branch=branch), REPO), [12, 13])

    def test_pull_request_runs_are_not_queue_runs(self):
        self.assertEqual([], queued_pull_requests(run(event="pull_request"), REPO))

    def test_queue_branch_name_alone_is_not_enough(self):
        # A fork can name a branch like a queue branch; only GitHub's merge_group event counts.
        self.assertEqual([], queued_pull_requests(run(event="pull_request"), REPO))
        self.assertEqual([], queued_pull_requests(run(repo="someone/agentduet-samples"), REPO))

    def test_malformed_queue_branches_are_ignored(self):
        for branch in ["gh-readonly-queue/main/pr-13", "main", f"gh-readonly-queue/main/pr-x-{SHA}", ""]:
            with self.subTest(branch=branch):
                self.assertEqual([], queued_pull_requests(run(branch=branch), REPO))


class CarriedOverResult(unittest.TestCase):
    def test_newest_actions_status_wins(self):
        self.assertEqual(latest_review_state([status("success"), status("failure")]), "success")
        self.assertEqual(latest_review_state([status("failure"), status("success")]), "failure")

    def test_statuses_from_others_and_other_contexts_are_ignored(self):
        forged = [status("success", login="someone"), status("success", context="other"), status("failure")]
        self.assertEqual(latest_review_state(forged), "failure")
        self.assertIsNone(latest_review_state([status("success", login="someone")]))
        self.assertIsNone(latest_review_state([]))

    def test_only_success_passes_the_queue(self):
        self.assertEqual(queue_verdict([(13, SHA, "success")])[0], "success")
        for state in ["failure", "pending", "error", None]:
            with self.subTest(state=state):
                self.assertEqual(queue_verdict([(13, SHA, state)])[0], "failure")

    def test_every_queued_pull_request_must_pass(self):
        self.assertEqual(queue_verdict([(12, SHA, "success"), (13, SHA, "success")])[0], "success")
        state, text = queue_verdict([(12, SHA, "success"), (13, SHA, "failure")])
        self.assertEqual(state, "failure")
        self.assertIn("#13", text)
        self.assertNotIn("#12", text)

    def test_no_pull_requests_is_not_a_pass(self):
        self.assertEqual(queue_verdict([])[0], "failure")


class Ruleset(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "enforcer", "config.json"), encoding="utf-8") as f:
            self.enforcer = Enforcer(None, json.load(f), apply=False, prune=False)
        self.settings = self.enforcer.settings("agentduet-samples")

    def branch(self, callers, queue):
        return self.enforcer.desired_rulesets(self.settings, callers, queue)[0]

    def rule(self, ruleset, kind):
        return next((r for r in ruleset["rules"] if r["type"] == kind), None)

    def test_queue_on_drops_the_up_to_date_requirement(self):
        ruleset = self.branch(callers=True, queue=True)
        self.assertEqual(self.rule(ruleset, "merge_queue")["parameters"]["merge_method"], "SQUASH")
        checks = self.rule(ruleset, "required_status_checks")["parameters"]
        self.assertFalse(checks["strict_required_status_checks_policy"])

    def test_queue_off_keeps_branches_up_to_date(self):
        ruleset = self.branch(callers=True, queue=False)
        self.assertIsNone(self.rule(ruleset, "merge_queue"))
        self.assertTrue(self.rule(ruleset, "required_status_checks")["parameters"]["strict_required_status_checks_policy"])

    def test_no_queue_before_the_policy_workflows_are_merged(self):
        self.assertIsNone(self.rule(self.branch(callers=False, queue=True), "merge_queue"))

    def test_queue_method_is_allowed_by_the_pull_request_rule(self):
        ruleset = self.branch(callers=True, queue=True)
        allowed = self.rule(ruleset, "pull_request")["parameters"]["allowed_merge_methods"]
        self.assertIn(self.rule(ruleset, "merge_queue")["parameters"]["merge_method"].lower(), allowed)

    def test_every_configured_repository_gets_the_queue(self):
        # Each repository's own required checks (extra_checks) run on merge_group by now.
        for name in self.enforcer.cfg["repos"]:
            with self.subTest(repo=name):
                self.assertTrue(self.enforcer.settings(name)["merge_queue"])

    def test_a_repository_can_opt_out(self):
        cfg = json.loads(json.dumps(self.enforcer.cfg))
        cfg["repos"]["agentduet-samples"]["merge_queue"] = False
        settings = Enforcer(None, cfg, apply=False, prune=False).settings("agentduet-samples")
        self.assertFalse(settings["merge_queue"])


class DesktopBuildTest(unittest.TestCase):
    """desktop's tests are scripts run by its own required `tests` check, and its extras compile
    native code (llama.cpp, whisper.cpp), so build-test installs the package and compiles it."""

    def setUp(self):
        with open(os.path.join(ROOT, "enforcer", "config.json"), encoding="utf-8") as f:
            self.enforcer = Enforcer(None, json.load(f), apply=False, prune=False)

    def test_policy_caller_passes_the_commands(self):
        caller = self.enforcer.render_callers(self.enforcer.settings("agentduet-desktop"))[
            ".github/workflows/agentduet-policy.yml"]
        self.assertIn('python_version: "3.12"', caller)
        self.assertIn('setup_command: "pip install ."', caller)
        self.assertIn('test_command: "python -m compileall -q src tests entry.py"', caller)

    def test_other_repositories_keep_the_defaults(self):
        caller = self.enforcer.render_callers(self.enforcer.settings("agentduet-samples"))[
            ".github/workflows/agentduet-policy.yml"]
        self.assertNotIn("setup_command", caller)
        self.assertNotIn("test_command", caller)


if __name__ == "__main__":
    unittest.main()
