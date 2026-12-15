"""The read-only drift report: fields GitHub hides from a token that can't change them are not drift.

Run: python -m unittest discover -s tests
"""

import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from enforce import Enforcer, comparable  # noqa: E402


class FakeGitHub:
    def __init__(self, repo: dict, rulesets: list[dict]):
        self.repo, self.rulesets, self.writes = repo, rulesets, []

    def get(self, path):
        for r in self.rulesets:
            if path.endswith(f"/rulesets/{r['id']}"):
                return r
        return self.repo

    def paginate(self, path):
        return [{"id": r["id"], "name": r["name"]} for r in self.rulesets]

    def patch(self, path, body):
        self.writes.append(("patch", path))

    def put(self, path, body):
        self.writes.append(("put", path))

    def post(self, path, body):
        self.writes.append(("post", path))


def config():
    with open(os.path.join(ROOT, "enforcer", "config.json"), encoding="utf-8") as f:
        return json.load(f)


def as_github_returns(want: dict, rid: int, hide_bypass: bool) -> dict:
    have = comparable(want)
    have["id"] = rid
    if hide_bypass:
        have.pop("bypass_actors", None)
    return have


class ReadOnly(unittest.TestCase):
    def enforcer(self, gh, apply=False):
        e = Enforcer(None, config(), apply=apply, prune=False)
        e.gh = gh
        return e

    def rulesets(self, e, hide_bypass):
        s = e.settings("agentduet-samples")
        return [as_github_returns(w, i, hide_bypass) for i, w in enumerate(e.desired_rulesets(s, False), 1)]

    def test_hidden_bypass_actors_are_not_drift(self):
        e = self.enforcer(None)
        e.gh = FakeGitHub({}, self.rulesets(e, hide_bypass=True))
        e.check_rulesets({"name": "agentduet-samples"}, e.settings("agentduet-samples"), False, "main")
        self.assertTrue(all(st == "ok" for _, item, st, _ in e.rows if item.startswith("Ruleset")), e.rows)

    def test_a_changed_rule_is_still_drift_when_bypass_is_hidden(self):
        e = self.enforcer(None)
        rulesets = self.rulesets(e, hide_bypass=True)
        rulesets[0]["rules"] = [r for r in rulesets[0]["rules"] if r["type"] != "non_fast_forward"]
        e.gh = FakeGitHub({}, rulesets)
        e.check_rulesets({"name": "agentduet-samples"}, e.settings("agentduet-samples"), False, "main")
        self.assertIn("drift", [st for _, item, st, _ in e.rows if item.startswith("Ruleset")])

    def test_hidden_delete_branch_setting_is_not_reported(self):
        e = self.enforcer(FakeGitHub({}, []))
        e.check_delete_branch_on_merge({"name": "agentduet-samples"})
        self.assertEqual(e.rows, [])

    def test_delete_branch_setting_off_is_drift(self):
        e = self.enforcer(FakeGitHub({"delete_branch_on_merge": False}, []))
        e.check_delete_branch_on_merge({"name": "agentduet-samples"})
        self.assertEqual([st for _, _, st, _ in e.rows], ["drift"])


if __name__ == "__main__":
    unittest.main()
