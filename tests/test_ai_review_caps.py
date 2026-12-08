import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from ai_review import cap_unverifiable  # noqa: E402


class CapUnverifiable(unittest.TestCase):
    def test_ai_artifact_is_capped_to_low(self):
        for severity in ("critical", "high", "medium"):
            f = {"severity": severity, "category": "ai-artifact", "title": "Hallucinated model",
                 "explanation": "gemini-3.1 does not exist"}
            cap_unverifiable(f)
            self.assertEqual(f["severity"], "low")
            self.assertIn(f"Rated {severity} by the model", f["explanation"])

    def test_low_ai_artifact_unchanged(self):
        f = {"severity": "low", "category": "ai-artifact", "title": "t", "explanation": "e"}
        cap_unverifiable(f)
        self.assertEqual(f, {"severity": "low", "category": "ai-artifact", "title": "t", "explanation": "e"})

    def test_other_categories_keep_their_severity(self):
        for category in ("security", "bug", "concurrency", "privacy", "dependency", "other"):
            f = {"severity": "high", "category": category, "title": "t", "explanation": "e"}
            cap_unverifiable(f)
            self.assertEqual(f["severity"], "high")


if __name__ == "__main__":
    unittest.main()
