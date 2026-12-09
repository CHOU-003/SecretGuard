# Whole-repository scan comparison: gin

Exploratory operational comparison on one complete local repository. All tools received the same tracked-file snapshot supported by SecretGuard.

- Commit: `eb4d4b52e5a0cf794e915ac2a62f0b0e3c631fa8`
- Modified tracked files in scanned worktree: 0
- SecretGuard model: `creddata_candidate_v3`
- Machine: {"os": "Windows-11-10.0.26300-SP0", "python": "3.14.0", "logical_cpus": 16}
- Files / lines: 120 / 29291
- Repeats after one warm-up: 3
- Versions: {"SecretGuard": "SecretGuard local runtime", "Gitleaks": "8.30.1", "TruffleHog": "trufflehog 3.99.7"}
- SecretGuard thresholds: warn 0.5, block 0.8
- TruffleHog verification: disabled; Gitleaks findings redacted.

| Tool | Findings | Files with findings | Median seconds | Range seconds |
|---|---:|---:|---:|---:|
| SecretGuard | 75 | 16 | 4.141 | 4.118–4.224 |
| Gitleaks | 3 | 1 | 0.395 | 0.389–0.410 |
| TruffleHog | 0 | 0 | 0.881 | 0.865–0.887 |

## Shared finding files

| Pair | Shared | Only first | Only second | Jaccard |
|---|---:|---:|---:|---:|
| SecretGuard / Gitleaks | 1 | 15 | 0 | 0.062 |
| SecretGuard / TruffleHog | 0 | 16 | 0 | 0.000 |
| Gitleaks / TruffleHog | 0 | 1 | 0 | 0.000 |

## Scope and limitations

The snapshot consists of tracked working-tree files matching SecretGuard's extension, directory, filename, and 1 MB rules. Scanner-specific config/ignore files were omitted. The exact same snapshot was scanned locally by all three tools; TruffleHog API verification was disabled and finding values were not persisted.

Finding counts and file overlap are operational observations only. There is no independently adjudicated ground truth for this complete repository, so these numbers do not estimate precision, recall, or which tool is more accurate. One repository is not a statistical sample of software projects.
