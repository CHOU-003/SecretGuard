import unittest
from collections import Counter

import pandas as pd

from src.build_features import build_split_rows
from src.candidate import extract_candidates


class CandidateExtractionTests(unittest.TestCase):
    def test_extracts_supported_private_key_headers(self):
        for header in (
            "-----BEGIN PRIVATE KEY-----",
            "-----BEGIN RSA PRIVATE KEY-----",
            "-----BEGIN ENCRYPTED PRIVATE KEY-----",
        ):
            with self.subTest(header=header):
                candidates = extract_candidates(header)
                self.assertEqual(len(candidates), 1)
                self.assertEqual(candidates[0].regex_type, "Private Key")

    def test_extracts_short_passwords_only_with_sensitive_context(self):
        cases = (
            ('password = "p@ss"', "p@ss"),
            ('{"pass": "p@ss"}', "p@ss"),
            ("deploy --password p@ss", "p@ss"),
            ('new GitCredential("alice", "secret-value")', "secret-value"),
            ('getenv("PGPASSWORD", "secret-value")', "secret-value"),
            ('CREATE USER alice IDENTIFIED BY "secret-value"', "secret-value"),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                candidates = extract_candidates(text)
                self.assertIn(expected, [candidate.value for candidate in candidates])

        self.assertEqual(extract_candidates('display_name = "p@ss"'), [])


class MultilinePemTrainingTests(unittest.TestCase):
    def test_labels_only_multiline_pem_header_as_secret_when_value_is_unavailable(self):
        header = "-----BEGIN PRIVATE KEY-----"
        data = pd.DataFrame([
            {
                "text": header,
                "label": 1,
                "type": "PEM Private Key",
                "repo": "repo-a",
                "file_path": "src/key.pem",
                "value": "",
                "multiline": 1,
            },
            {
                "text": header,
                "label": 0,
                "type": "PEM Private Key",
                "repo": "repo-b",
                "file_path": "docs/example.pem",
                "value": "",
                "multiline": 1,
            },
            {
                "text": header,
                "label": 1,
                "type": "PEM Private Key",
                "repo": "repo-c",
                "file_path": "src/unknown.pem",
                "value": "",
                "multiline": 0,
            },
        ])

        features = build_split_rows(data, Counter())

        self.assertEqual(features["label"].tolist(), [1, 0])
        self.assertEqual(features["regex_type_Private Key"].tolist(), [1, 1])


if __name__ == "__main__":
    unittest.main()
