# Whole-repository scan comparison: requests

Exploratory operational comparison on one complete local repository. All tools received the same tracked-file snapshot supported by SecretGuard.

- Commit: `76dfda3dbbe33933fa68700320ad889a3b97aa6a`
- Modified tracked files in scanned worktree: 0
- SecretGuard model: `creddata_candidate_v3`
- Machine: {"os": "Windows-11-10.0.26300-SP0", "python": "3.14.0", "logical_cpus": 16}
- Files / lines: 66 / 15245
- Repeats after one warm-up: 3
- Versions: {"SecretGuard": "SecretGuard local runtime", "Gitleaks": "8.30.1", "TruffleHog": "trufflehog 3.99.7"}
- SecretGuard thresholds: warn 0.5, block 0.8
- TruffleHog verification: disabled; Gitleaks findings redacted.

| Tool | Findings | Files with findings | Median seconds | Range seconds |
|---|---:|---:|---:|---:|
| SecretGuard | 60 | 13 | 3.122 | 3.118–3.199 |
| Gitleaks | 0 | 0 | 0.401 | 0.391–0.417 |
| TruffleHog | 12 | 3 | 0.869 | 0.859–0.880 |

## Shared finding files

| Pair | Shared | Only first | Only second | Jaccard |
|---|---:|---:|---:|---:|
| SecretGuard / Gitleaks | 0 | 13 | 0 | 0.000 |
| SecretGuard / TruffleHog | 2 | 11 | 1 | 0.143 |
| Gitleaks / TruffleHog | 0 | 0 | 3 | 0.000 |

## Scope and limitations

The snapshot consists of tracked working-tree files matching SecretGuard's extension, directory, filename, and 1 MB rules. Scanner-specific config/ignore files were omitted. The exact same snapshot was scanned locally by all three tools; TruffleHog API verification was disabled and finding values were not persisted.

Finding counts and file overlap are operational observations only. There is no independently adjudicated ground truth for this complete repository, so these numbers do not estimate precision, recall, or which tool is more accurate. One repository is not a statistical sample of software projects.
