# Whole-repository scan comparison: express

Exploratory operational comparison on one complete local repository. All tools received the same tracked-file snapshot supported by SecretGuard.

- Commit: `43fca52d28a422c8be48fd489cbd4f2d6152bab6`
- Modified tracked files in scanned worktree: 0
- SecretGuard model: `creddata_candidate_v3`
- Machine: {"os": "Windows-11-10.0.26300-SP0", "python": "3.14.0", "logical_cpus": 16}
- Files / lines: 165 / 27032
- Repeats after one warm-up: 3
- Versions: {"SecretGuard": "SecretGuard local runtime", "Gitleaks": "8.30.1", "TruffleHog": "trufflehog 3.99.7"}
- SecretGuard thresholds: warn 0.5, block 0.8
- TruffleHog verification: disabled; Gitleaks findings redacted.

| Tool | Findings | Files with findings | Median seconds | Range seconds |
|---|---:|---:|---:|---:|
| SecretGuard | 74 | 17 | 4.476 | 4.471–4.584 |
| Gitleaks | 0 | 0 | 0.361 | 0.350–0.368 |
| TruffleHog | 0 | 0 | 0.860 | 0.849–0.866 |

## Shared finding files

| Pair | Shared | Only first | Only second | Jaccard |
|---|---:|---:|---:|---:|
| SecretGuard / Gitleaks | 0 | 17 | 0 | 0.000 |
| SecretGuard / TruffleHog | 0 | 17 | 0 | 0.000 |
| Gitleaks / TruffleHog | 0 | 0 | 0 | 1.000 |

## Scope and limitations

The snapshot consists of tracked working-tree files matching SecretGuard's extension, directory, filename, and 1 MB rules. Scanner-specific config/ignore files were omitted. The exact same snapshot was scanned locally by all three tools; TruffleHog API verification was disabled and finding values were not persisted.

Finding counts and file overlap are operational observations only. There is no independently adjudicated ground truth for this complete repository, so these numbers do not estimate precision, recall, or which tool is more accurate. One repository is not a statistical sample of software projects.
