"""Blocking findings for committed credentials files and private keys (scripts/ai_review.py).

Run: python -m unittest discover -s tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from ai_review import blocked_file_finding  # noqa: E402

# Built at runtime so this file's own diff doesn't trip the private-key check or secret scanners.
MARKER = "PRIVATE" + " KEY-----"
KEY_PATCH = f"@@ -0,0 +1,3 @@\n+-----BEGIN OPENSSH {MARKER}\n+abc\n+-----END OPENSSH {MARKER}"


class BlockedFileFinding(unittest.TestCase):
    # subTest: a failing case is reported and the loop goes on to the next one.
    def assertBlocks(self, path, patch="@@ -0,0 +1 @@\n+X=1", severity="high"):
        with self.subTest(path=path, patch=patch):
            finding = blocked_file_finding(path, patch)
            self.assertIsNotNone(finding)
            self.assertEqual(finding["severity"], severity)
            self.assertEqual(finding["path"], path)

    def assertAllowed(self, path, patch="@@ -0,0 +1 @@\n+X=1"):
        with self.subTest(path=path, patch=patch):
            self.assertIsNone(blocked_file_finding(path, patch))

    def test_env_files_block(self):
        for path in [".env", "app/.env", ".env.local", ".env.production", "svc/.env.prod.local", ".ENV"]:
            self.assertBlocks(path)

    def test_env_templates_allowed(self):
        for path in [".env.example", "app/.env.sample", ".env.template", ".env.dist", ".env.local.example"]:
            self.assertAllowed(path)

    def test_not_env_files_allowed(self):
        for path in ["environment.py", "src/env.py", "docs/.envrc.md", "my.env.py", ".github/workflows/ci.yml"]:
            self.assertAllowed(path)

    def test_key_stores_block_even_without_a_diff(self):
        for path in ["certs/server.key", "app.p12", "release.jks", "android/debug.keystore", "id.pfx"]:
            self.assertBlocks(path, patch=None)

    def test_ssh_private_key_blocks_but_public_key_is_allowed(self):
        self.assertBlocks("deploy/id_ed25519")
        self.assertAllowed("deploy/id_ed25519.pub")

    def test_credentials_files_block(self):
        for path in ["credentials.json", "config/client_secret_123.json", "secrets.yaml",
                     "gcp-credentials.toml", ".netrc", ".pypirc", ".git-credentials"]:
            self.assertBlocks(path)

    def test_public_certificates_and_code_allowed(self):
        for path in ["certs/ca.crt", "certs/ca.pem", "keys/release.asc", "src/secrets.py",
                     "src/credentials_test.go", ".npmrc"]:
            self.assertAllowed(path)

    def test_private_key_contents_block_in_any_file(self):
        for path in ["certs/server.pem", "src/fixtures.py", "README.md"]:
            self.assertBlocks(path, patch=KEY_PATCH, severity="critical")

    def test_private_key_only_on_added_lines(self):
        removed = f"@@ -1,3 +0,0 @@\n------BEGIN RSA {MARKER}\n-abc\n------END RSA {MARKER}"
        context = f"@@ -1,2 +1,3 @@\n if line == \"-----BEGIN RSA {MARKER}\":\n+    x = 1\n     pass"
        mention = f"@@ -0,0 +1 @@\n+    if \"{MARKER}\" in patch:"
        for patch in [removed, context, mention]:
            self.assertAllowed("src/check.py", patch=patch)

    def test_private_key_wins_over_credentials_file(self):
        self.assertBlocks(".env", patch=KEY_PATCH, severity="critical")


if __name__ == "__main__":
    unittest.main()
