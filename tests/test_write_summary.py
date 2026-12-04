"""write_summary run locally: the reports' ✅ and ❌ must print on a non-UTF-8 console.

Run: python -m unittest discover -s tests
"""

import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

from common import write_summary  # noqa: E402

REPORT = "✅ Every public repository follows the policy.\n- ❌ drift · details"


class WriteSummary(unittest.TestCase):
    def capture(self, encoding):
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding=encoding, newline="\n")
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "stdout", stream):
            write_summary(REPORT)
            stream.flush()
        return raw.getvalue()

    def test_prints_on_a_cp1252_console(self):
        # This raised UnicodeEncodeError before: the Windows default when output is a pipe.
        self.assertEqual(self.capture("cp1252").decode("utf-8"), REPORT + "\n")

    def test_utf8_console_unchanged(self):
        self.assertEqual(self.capture("utf-8").decode("utf-8"), REPORT + "\n")

    def test_no_stdout_or_a_stringio_does_not_crash(self):
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.object(sys, "stdout", None):  # pythonw, a detached process
                write_summary(REPORT)
            text = io.StringIO()  # how tests usually capture output
            with mock.patch.object(sys, "stdout", text):
                write_summary(REPORT)
        self.assertEqual(text.getvalue(), REPORT + "\n")

    def test_actions_writes_the_step_summary_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "summary.md")
            with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": path}):
                write_summary(REPORT)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), REPORT + "\n")


if __name__ == "__main__":
    unittest.main()
