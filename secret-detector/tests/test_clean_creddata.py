import unittest

import pandas as pd

from src.clean_creddata import clean_splits, normalize_text


class CredDataCleaningTests(unittest.TestCase):
    def test_normalization_preserves_case_and_internal_whitespace(self):
        self.assertEqual(normalize_text("  Ａ  b\r\n"), "A  b")

    def test_removes_label_conflicts_and_all_cross_split_text_overlap(self):
        rows = [
            ("shared", 0, "r-train", "train"),
            ("shared", 0, "r-train-2", "train"),
            ("train-only-0", 0, "r-train", "train"),
            ("train-only-1", 1, "r-train-2", "train"),
            ("conflict", 0, "r-train", "train"),
            ("shared", 0, "r-val", "val"),
            ("val-only-0", 0, "r-val", "val"),
            ("val-only-1", 1, "r-val-2", "val"),
            ("conflict", 1, "r-val", "val"),
            ("shared", 0, "r-test", "test"),
            ("test-only-0", 0, "r-test", "test"),
            ("test-only-1", 1, "r-test-2", "test"),
            ("conflict", 0, "r-test", "test"),
        ]
        frame = pd.DataFrame(
            rows, columns=["text", "label", "repo", "split"]
        )

        cleaned, audit = clean_splits(frame)

        self.assertNotIn("conflict", cleaned["text"].tolist())
        self.assertEqual(audit["raw"]["conflicting_unique_texts"], 1)
        self.assertEqual(
            audit["clean"]["splits"]["train"]["rows"], 2
        )
        self.assertEqual(audit["clean"]["splits"]["val"]["rows"], 3)
        self.assertEqual(audit["clean"]["splits"]["test"]["rows"], 2)
        self.assertEqual(
            audit["clean"]["cross_split_unique_text_overlap"],
            {"train-val": 0, "train-test": 0, "val-test": 0},
        )


if __name__ == "__main__":
    unittest.main()
