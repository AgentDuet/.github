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
    def assertBlocks(self, path, patch="@@ -0,0 +1 @@\n+X=1", severity="high", status="added"):
        with self.subTest(path=path, status=status, patch=patch):
            finding = blocked_file_finding(path, status, patch)
            self.assertIsNotNone(finding)
            self.assertEqual(finding["severity"], severity)
            self.assertEqual(finding["path"], path)

    def assertAllowed(self, path, patch="@@ -0,0 +1 @@\n+X=1", status="added"):
        with self.subTest(path=path, status=status, patch=patch):
            self.assertIsNone(blocked_file_finding(path, status, patch))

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

    def test_indented_or_embedded_private_key_blocks(self):
        indented = f"@@ -0,0 +1,2 @@\n+  -----BEGIN RSA {MARKER}\n+  abc"
        in_json = f"@@ -1 +1 @@\n-{{}}\n+{{\"key\": \"-----BEGIN EC {MARKER}\\nabc\"}}"
        in_yaml = f"@@ -0,0 +1,2 @@\n+tls_key: |\n+    -----BEGIN {MARKER}"
        for path, patch in [("config.py", indented), ("config.json", in_json), ("values.yaml", in_yaml)]:
            self.assertBlocks(path, patch=patch, severity="critical")

    def test_private_key_header_only_on_added_lines(self):
        removed = f"@@ -1,3 +0,0 @@\n------BEGIN RSA {MARKER}\n-abc\n------END RSA {MARKER}"
        context = f"@@ -1,2 +1,3 @@\n if line == \"-----BEGIN RSA {MARKER}\":\n+    x = 1\n     pass"
        no_header = f"@@ -0,0 +1 @@\n+    if \"{MARKER}\" in patch:"
        for patch in [removed, context, no_header]:
            self.assertAllowed("src/check.py", patch=patch, status="modified")

    def test_code_spelling_out_the_full_header_is_flagged(self):
        # Can't be told apart from an embedded key; documented in ai_review.py, the override covers it.
        code = f"@@ -0,0 +1 @@\n+    if \"-----BEGIN RSA {MARKER}\" in text:"
        self.assertBlocks("src/check.py", patch=code, severity="critical", status="modified")

    def test_deleting_a_credentials_file_or_key_is_allowed(self):
        for path, patch in [(".env", "@@ -1 +0,0 @@\n-TOKEN=abc"), ("release.jks", None),
                            ("certs/server.pem", f"@@ -1 +0,0 @@\n------BEGIN RSA {MARKER}")]:
            self.assertAllowed(path, patch=patch, status="removed")

    def test_changing_or_renaming_a_credentials_file_still_blocks(self):
        # The file stays in the repository either way; only deleting it cleans up.
        self.assertBlocks(".env", patch="@@ -1,2 +1 @@\n-TOKEN=abc\n KEEP=1", status="modified")
        self.assertBlocks("config/.env", patch=None, status="renamed")

    def test_private_key_wins_over_credentials_file(self):
        self.assertBlocks(".env", patch=KEY_PATCH, severity="critical")


if __name__ == "__main__":
    unittest.main()
