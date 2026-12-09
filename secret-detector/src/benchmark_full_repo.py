"""Compare whole-repository scans on an identical, tracked-file snapshot.

This benchmark reports scan coverage, runtime, finding counts, and file-level
overlap only. Without adjudicated repository ground truth, it does not calculate
precision, recall, or claim that one scanner is more accurate.
"""

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from src.scoring import load_model

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main as secretguard_main

MAX_FILE_KB = 1024
EXCLUDED_SCANNER_CONFIGS = {
    ".gitleaks.toml",
    ".gitleaksignore",
    ".secretguardignore",
    ".trufflehog.yaml",
    ".trufflehog.yml",
}


def _run(command, cwd, timeout=300):
    environment = os.environ.copy()
    for variable in ("GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML"):
        environment.pop(variable, None)
    result = subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(
            f"Scanner command failed ({result.returncode}): {command[0]}"
        )
    return result


def _version(command, cwd):
    result = _run(command, cwd, timeout=30)
    return (result.stdout + result.stderr).strip().splitlines()[0]


def _git_metadata(repo_root):
    revision = _run(["git", "rev-parse", "HEAD"], repo_root).stdout.strip()
    status = _run(
        ["git", "status", "--porcelain", "--untracked-files=no"], repo_root
    ).stdout
    return revision, sum(bool(line.strip()) for line in status.splitlines())


def _tracked_scan_items(repo_root):
    result = _run(["git", "ls-files", "-z"], repo_root)
    names = [name for name in result.stdout.split("\0") if name]
    items = []
    skipped = {"oversized": 0, "symlink": 0, "scanner_config": 0}
    max_bytes = MAX_FILE_KB * 1024

    for relative_path in names:
        normalized = relative_path.replace("\\", "/")
        base_name = os.path.basename(normalized).lower()
        if base_name in EXCLUDED_SCANNER_CONFIGS:
            skipped["scanner_config"] += 1
            continue
        if (
            secretguard_main.is_excluded_path(normalized)
            or not secretguard_main.should_scan(normalized)
        ):
            continue

        absolute_path = os.path.join(repo_root, relative_path)
        if os.path.islink(absolute_path):
            skipped["symlink"] += 1
            continue
        try:
            if os.path.getsize(absolute_path) > max_bytes:
                skipped["oversized"] += 1
                continue
            with open(absolute_path, "rb") as source:
                content = source.read().decode("utf-8", errors="replace")
        except OSError as error:
            raise RuntimeError(f"Unable to read tracked scan file: {relative_path}") from error
        items.append((normalized, content))

    return items, skipped


def _write_snapshot(items, root):
    for relative_path, content in items:
        destination = os.path.join(root, *relative_path.split("/"))
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        with open(destination, "w", encoding="utf-8", newline="\n") as target:
            target.write(content)


def _normalized_finding_path(path, root):
    if not path:
        return None
    normalized_root = os.path.abspath(root)
    absolute_path = os.path.abspath(path if os.path.isabs(path) else os.path.join(root, path))
    try:
        relative = os.path.relpath(absolute_path, normalized_root)
    except ValueError:
        return None
    if relative == os.pardir or relative.startswith(os.pardir + os.sep):
        return None
    return relative.replace("\\", "/")


def _timed_repeats(function, repeats):
    function()
    durations = []
    last_result = None
    for _ in range(repeats):
        started = time.perf_counter()
        last_result = function()
        durations.append(time.perf_counter() - started)
    return durations, last_result


def _run_gitleaks(binary, scan_root, work_root):
    report_path = os.path.join(work_root, "gitleaks-report.json")
    if os.path.exists(report_path):
        os.remove(report_path)
    _run(
        [
            binary,
            "dir",
            scan_root,
            "--report-format",
            "json",
            "--report-path",
            report_path,
            "--no-banner",
            "--redact",
            "--exit-code",
            "0",
            "--timeout",
            "300",
        ],
        work_root,
    )
    findings = []
    if os.path.exists(report_path) and os.path.getsize(report_path):
        with open(report_path, encoding="utf-8") as report:
            findings = json.load(report)
    files = set()
    rules = {}
    for finding in findings:
        relative = _normalized_finding_path(finding.get("File"), scan_root)
        if relative:
            files.add(relative)
        rule = finding.get("RuleID", "unknown")
        rules[rule] = rules.get(rule, 0) + 1
    return {"finding_count": len(findings), "files": files, "detectors": rules}


def _run_trufflehog(binary, scan_root, work_root):
    result = _run(
        [
            binary,
            "filesystem",
            scan_root,
            "--json",
            "--no-verification",
            "--no-update",
            "--no-color",
        ],
        work_root,
    )
    files = set()
    detectors = {}
    finding_count = 0
    unmapped = 0
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        finding = json.loads(line)
        finding_count += 1
        filesystem = (
            finding.get("SourceMetadata", {})
            .get("Data", {})
            .get("Filesystem", {})
        )
        relative = _normalized_finding_path(filesystem.get("file"), scan_root)
        if relative:
            files.add(relative)
        else:
            unmapped += 1
        detector = finding.get("DetectorName", "unknown")
        detectors[detector] = detectors.get(detector, 0) + 1
    return {
        "finding_count": finding_count,
        "files": files,
        "detectors": detectors,
        "unmapped_findings": unmapped,
    }


def _run_secretguard(python, detector_dir, scan_root, model, threshold, warn_threshold):
    command = [
        python,
        "-X",
        "utf8",
        os.path.join(detector_dir, "main.py"),
        "--path",
        scan_root,
        "--mode",
        "full",
        "--no-report",
        "--json",
        "--model",
        model,
        "--threshold",
        str(threshold),
        "--warn-threshold",
        str(warn_threshold),
    ]
    result = _run(command, detector_dir)
    summary = json.loads(result.stdout)
    findings = summary["findings"]
    warned_files = {finding["file"].replace("\\", "/") for finding in findings}
    blocked_files = {
        finding["file"].replace("\\", "/")
        for finding in findings
        if finding["confidence"] / 100 >= threshold
    }
    return {
        "finding_count": len(findings),
        "files": warned_files,
        "warn_files": warned_files,
        "blocked_files": blocked_files,
        "blocked_count": sum(
            finding["confidence"] / 100 >= threshold for finding in findings
        ),
    }


def _overlap_summary(results):
    names = list(results)
    overlaps = {}
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            a, b = results[first], results[second]
            overlaps[f"{first} / {second}"] = {
                "shared_files": len(a & b),
                "only_first": len(a - b),
                "only_second": len(b - a),
                "jaccard": len(a & b) / len(a | b) if a | b else 1.0,
            }
    return overlaps


def run(args):
    repo_root = os.path.abspath(args.repo)
    detector_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    python = sys.executable

    revision, modified_tracked_files = _git_metadata(repo_root)
    items, skipped = _tracked_scan_items(repo_root)
    if not items:
        raise ValueError("No tracked files are eligible for the common scan scope.")
    total_lines = sum(
        len(content.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
        for _, content in items
    )

    tools = {
        "SecretGuard": {
            "version": "creddata_candidate_v3 or selected --model",
            "run": lambda root, work: _run_secretguard(
                python,
                detector_dir,
                root,
                args.model,
                args.threshold,
                args.warn_threshold,
            ),
        },
        "Gitleaks": {
            "binary": args.gitleaks,
            "version_command": [args.gitleaks, "version"],
            "run": lambda root, work: _run_gitleaks(args.gitleaks, root, work),
        },
        "TruffleHog": {
            "binary": args.trufflehog,
            "version_command": [args.trufflehog, "--version"],
            "run": lambda root, work: _run_trufflehog(args.trufflehog, root, work),
        },
    }

    with tempfile.TemporaryDirectory(prefix="secretguard_full_repo_") as temporary:
        scan_root = os.path.join(temporary, "snapshot")
        os.makedirs(scan_root)
        _write_snapshot(items, scan_root)
        versions = {
            name: (
                "SecretGuard local runtime"
                if name == "SecretGuard"
                else _version(tool["version_command"], temporary)
            )
            for name, tool in tools.items()
        }

        results = {}
        file_sets = {}
        for name, tool in tools.items():
            durations, last = _timed_repeats(
                lambda: tool["run"](scan_root, temporary), args.repeat
            )
            file_sets[name] = last["files"]
            results[name] = {
                "median_seconds": statistics.median(durations),
                "min_seconds": min(durations),
                "max_seconds": max(durations),
                "finding_count": last["finding_count"],
                "files_with_findings": len(last["files"]),
                "detectors": last.get("detectors", {}),
            }
            if name == "SecretGuard":
                results[name]["warn_files"] = len(last["warn_files"])
                results[name]["blocked_findings"] = last["blocked_count"]
                results[name]["blocked_files"] = len(last["blocked_files"])
            if last.get("unmapped_findings"):
                results[name]["unmapped_findings"] = last["unmapped_findings"]

        overlaps = _overlap_summary(file_sets)

    summary = {
        "repo": os.path.basename(os.path.normpath(repo_root)),
        "revision": revision,
        "modified_tracked_files": modified_tracked_files,
        "snapshot": "tracked working-tree files supported by SecretGuard",
        "model": args.model,
        "machine": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "logical_cpus": os.cpu_count(),
        },
        "scope": {
            "files": len(items),
            "lines": total_lines,
            "max_file_kb": MAX_FILE_KB,
            "excluded_dirs_and_names": sorted(
                secretguard_main.EXCLUDED_DIRS | secretguard_main.EXCLUDED_FILENAMES
            ),
            "excluded_scanner_configs": sorted(EXCLUDED_SCANNER_CONFIGS),
            "skipped": skipped,
            "same_file_snapshot_for_all_tools": True,
            "threshold": args.threshold,
            "warn_threshold": args.warn_threshold,
            "verification": "disabled for TruffleHog",
            "report_redaction": "enabled for Gitleaks; output values never persisted",
            "repeats_after_warmup": args.repeat,
        },
        "versions": versions,
        "results": results,
        "finding_file_overlap": overlaps,
        "interpretation": (
            "Finding counts and overlap are not precision/recall. This repository "
            "has no independently adjudicated complete-repository ground truth."
        ),
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as report:
        json.dump(summary, report, ensure_ascii=False, indent=2)
    _write_markdown(args.markdown, summary)
    print(f"Saved redacted full-repository benchmark: {args.markdown}")
    print(
        f"Scope: {len(items)} tracked files, {total_lines} lines; "
        f"all tools received the same snapshot."
    )
    for name, result in results.items():
        print(
            f"{name}: findings={result['finding_count']}, "
            f"files={result['files_with_findings']}, "
            f"median={result['median_seconds']:.3f}s "
            f"({result['min_seconds']:.3f}-{result['max_seconds']:.3f}s)"
        )
    print("Interpret findings as unverified alerts, not accuracy metrics.")


def _write_markdown(path, summary):
    scope = summary["scope"]
    lines = [
        f"# Whole-repository scan comparison: {summary['repo']}",
        "",
        "Exploratory operational comparison on one complete local repository. "
        "All tools received the same tracked-file snapshot supported by SecretGuard.",
        "",
        f"- Commit: `{summary['revision']}`",
        f"- Modified tracked files in scanned worktree: {summary['modified_tracked_files']}",
        f"- SecretGuard model: `{summary['model']}`",
        f"- Machine: {json.dumps(summary['machine'], ensure_ascii=False)}",
        f"- Files / lines: {scope['files']} / {scope['lines']}",
        f"- Repeats after one warm-up: {scope['repeats_after_warmup']}",
        f"- Versions: {json.dumps(summary['versions'], ensure_ascii=False)}",
        f"- SecretGuard thresholds: warn {scope['warn_threshold']}, block {scope['threshold']}",
        "- TruffleHog verification: disabled; Gitleaks findings redacted.",
        "",
        "| Tool | Findings | Files with findings | Median seconds | Range seconds |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, result in summary["results"].items():
        lines.append(
            f"| {name} | {result['finding_count']} | "
            f"{result['files_with_findings']} | {result['median_seconds']:.3f} | "
            f"{result['min_seconds']:.3f}–{result['max_seconds']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Shared finding files",
            "",
            "| Pair | Shared | Only first | Only second | Jaccard |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for pair, overlap in summary["finding_file_overlap"].items():
        lines.append(
            f"| {pair} | {overlap['shared_files']} | {overlap['only_first']} | "
            f"{overlap['only_second']} | {overlap['jaccard']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Scope and limitations",
            "",
            "The snapshot consists of tracked working-tree files matching "
            "SecretGuard's extension, directory, filename, and 1 MB rules. "
            "Scanner-specific config/ignore files were omitted. The exact same "
            "snapshot was scanned locally by all three tools; TruffleHog API "
            "verification was disabled and finding values were not persisted.",
            "",
            "Finding counts and file overlap are operational observations only. "
            "There is no independently adjudicated ground truth for this complete "
            "repository, so these numbers do not estimate precision, recall, or "
            "which tool is more accurate. One repository is not a statistical "
            "sample of software projects.",
            "",
        ]
    )
    with open(path, "w", encoding="utf-8") as report:
        report.write("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare secret scanners on one full repository")
    parser.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        help="Git repository to scan; default is the workspace repository")
    parser.add_argument("--model", default="creddata_candidate_v3")
    parser.add_argument("--gitleaks", default="gitleaks")
    parser.add_argument("--trufflehog", default="trufflehog")
    parser.add_argument("--threshold", type=float, default=0.8)
    parser.add_argument("--warn-threshold", type=float, default=0.5)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--output", default=None)
    parser.add_argument("--markdown", default=None)
    arguments = parser.parse_args()

    reports = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports"
    )
    arguments.output = arguments.output or os.path.join(
        reports, "full_repo_benchmark.json"
    )
    arguments.markdown = arguments.markdown or os.path.join(
        reports, "full_repo_benchmark.md"
    )
    if arguments.repeat < 1:
        parser.error("--repeat must be at least 1")
    run(arguments)
