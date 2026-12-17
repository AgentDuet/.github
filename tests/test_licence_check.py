"""The policy's licence check (B3-DEV-PRO-03 3.6): the allow-list in policy.yml and per-repo exceptions.

Run: python -m unittest discover -s tests
"""

import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from enforce import Enforcer  # noqa: E402

POLICY = open(os.path.join(ROOT, ".github", "workflows", "policy.yml"), encoding="utf-8").read()


def allowed() -> set[str]:
    block = re.search(r"allow-licenses: >-\n(.*?)\n\s+allow-dependencies-licenses:", POLICY, re.S)
    return {item.strip() for item in " ".join(block.group(1).split()).split(",") if item.strip()}


def accepted(expression: str, allow: set[str]) -> bool:
    """A tiny SPDX check: OR needs one side allowed, AND needs every part. WITH stays one term."""
    return any(all(term.strip() in allow for term in side.split(" AND "))
               for side in expression.split(" OR "))


# Licences GitHub reported for dependencies added by Dependabot PRs in the public repositories
# (2026-12-05 dry run), without the packages covered by an exception.
SEEN = [
    "MIT", "Apache-2.0", "BSD-3-Clause", "BlueOak-1.0.0", "ISC", "BSD-2-Clause", "MPL-2.0",
    "CC-BY-4.0", "BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0",
    "Apache-2.0 WITH LLVM-exception", "Apache-2.0 OR BSD-2-Clause", "Apache-2.0 AND MIT",
]


class AllowList(unittest.TestCase):
    def test_strong_copyleft_is_not_allowed(self):
        allow = allowed()
        for licence in ["GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only", "GPL-3.0-or-later",
                        "AGPL-3.0-only", "AGPL-3.0-or-later", "SSPL-1.0", "GPL-1.0-or-later"]:
            with self.subTest(licence=licence):
                self.assertNotIn(licence, allow)

    def test_licences_already_in_use_pass(self):
        allow = allowed()
        for expression in SEEN:
            with self.subTest(expression=expression):
                self.assertTrue(accepted(expression, allow))

    def test_a_gpl_dependency_fails(self):
        self.assertFalse(accepted("GPL-3.0-only", allowed()))
        self.assertFalse(accepted("Apache-2.0 AND GPL-2.0-only", allowed()))

    def test_our_own_sdk_is_always_accepted(self):
        # `agentduet` on PyPI is published as LicenseRef-Proprietary: B3Networks' own package.
        line = re.search(r"allow-dependencies-licenses: (.*)", POLICY).group(1)
        self.assertEqual(line.count("pkg:pypi/agentduet"), 2)  # with and without repository extras

    def test_go_x_modules_are_always_accepted(self):
        # BSD-3-Clause plus the Go PATENTS grant (LicenseRef-scancode-google-patent-license-golang).
        line = re.search(r"allow-dependencies-licenses: (.*)", POLICY).group(1)
        for module in ["crypto", "mod", "net", "oauth2", "sync", "sys", "term", "text", "time", "tools"]:
            with self.subTest(module=module):
                self.assertEqual(len(re.findall(rf"pkg:golang/golang\.org/x/{module}\b", line)), 2)

    def test_no_wildcard_exceptions(self):
        # The action matches exceptions by exact name; a wildcard would silently match nothing.
        line = re.search(r"allow-dependencies-licenses: (.*)", POLICY).group(1)
        self.assertNotIn("*", line)


class Exceptions(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "enforcer", "config.json"), encoding="utf-8") as f:
            self.enforcer = Enforcer(None, json.load(f), apply=False, prune=False)

    def caller(self, repo):
        return self.enforcer.render_callers(self.enforcer.settings(repo))[".github/workflows/agentduet-policy.yml"]

    def test_desktop_accepts_its_build_tool(self):
        # PyInstaller is GPL with an exception that allows distributing the apps it builds.
        # The Windows Recorder (desktop #37): the MSIX build tools (build only, not shipped) and
        # WinUI (shipped under Microsoft's redistribution terms, listed in the app's notices).
        self.assertIn('licence_exceptions: "pkg:pypi/pyinstaller, pkg:pypi/pyinstaller-hooks-contrib, '
                      'pkg:nuget/Microsoft.Windows.SDK.BuildTools.MSIX, pkg:nuget/Microsoft.WindowsAppSDK.WinUI"',
                      self.caller("agentduet-desktop"))

    def test_team_keeps_only_pyinstaller(self):
        self.assertIn('licence_exceptions: "pkg:pypi/pyinstaller, pkg:pypi/pyinstaller-hooks-contrib"\n',
                      self.caller("agentduet-team"))

    def test_other_repositories_have_no_extra_exceptions(self):
        for repo in ["agentduet-samples", "agentduet-pipecat", "agentduet-adapters", "voice-cloning-tts"]:
            with self.subTest(repo=repo):
                self.assertNotIn("licence_exceptions", self.caller(repo))


if __name__ == "__main__":
    unittest.main()
