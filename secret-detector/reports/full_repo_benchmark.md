# Whole-repository scan comparison: secret-guard

Exploratory operational comparison on one complete local repository. All tools received the same tracked-file snapshot supported by SecretGuard.

- Files / lines: 110 / 9138
- Repeats after one warm-up: 3
- Versions: {"SecretGuard": "SecretGuard local runtime", "Gitleaks": "8.30.1", "TruffleHog": "trufflehog 3.99.7"}
- SecretGuard thresholds: warn 0.5, block 0.8
- TruffleHog verification: disabled; Gitleaks findings redacted.

| Tool | Findings | Files with findings | Median seconds | Range seconds |
|---|---:|---:|---:|---:|
| SecretGuard | 19 | 13 | 4.647 | 4.043–5.284 |
| Gitleaks | 0 | 0 | 0.360 | 0.360–0.362 |
| TruffleHog | 0 | 0 | 0.890 | 0.878–0.892 |

## Shared finding files

| Pair | Shared | Only first | Only second | Jaccard |
|---|---:|---:|---:|---:|
| SecretGuard / Gitleaks | 0 | 13 | 0 | 0.000 |
| SecretGuard / TruffleHog | 0 | 13 | 0 | 0.000 |
| Gitleaks / TruffleHog | 0 | 0 | 0 | 1.000 |

## Scope and limitations

The snapshot consists of tracked working-tree files matching SecretGuard's extension, directory, filename, and 1 MB rules. Scanner-specific config/ignore files were omitted. The exact same snapshot was scanned locally by all three tools; TruffleHog API verification was disabled and finding values were not persisted.

Finding counts and file overlap are operational observations only. There is no independently adjudicated ground truth for this complete repository, so these numbers do not estimate precision, recall, or which tool is more accurate. One repository is not a statistical sample of software projects.
