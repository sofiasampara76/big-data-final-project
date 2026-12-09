"""Check repository-side submission prerequisites that do not require Databricks."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    ".github/workflows/checks.yml",
    ".env.example",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "config/config.yaml",
    "docs/analysis_report.md",
    "docs/architecture.md",
    "docs/cloud_run.md",
    "docs/data_contract.md",
    "docs/data_quality.md",
    "docs/executive_summary.md",
    "docs/fresh_validation.md",
    "docs/product_guide.md",
    "docs/progress.md",
    "docs/presentation_notes.md",
)


def checked_file(path: str) -> bool:
    exists = (ROOT / path).is_file()
    print(f"{'PASS' if exists else 'FAIL'} {path}")
    return exists


def git_output(*args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def main() -> int:
    ok = all(checked_file(path) for path in REQUIRED_FILES)

    branch = git_output("branch", "--show-current")
    status = git_output("status", "--porcelain")
    print(f"PASS branch={branch}" if branch == "main" else f"FAIL expected main, found {branch}")
    if branch != "main":
        ok = False
    print("PASS working tree clean" if not status else "FAIL working tree has uncommitted changes")
    if status:
        ok = False

    tracked_env = git_output("ls-files", ".env")
    print("PASS .env not tracked" if not tracked_env else "FAIL .env is tracked")
    if tracked_env:
        ok = False

    ignored = subprocess.run(
        ["git", "check-ignore", "-q", ".env"],
        cwd=ROOT,
        check=False,
    ).returncode == 0
    print("PASS .env ignored" if ignored else "FAIL .env is not ignored")
    if not ignored:
        ok = False

    if ok:
        print("Repository-side submission prerequisites passed.")
        return 0
    print("Repository-side submission prerequisites failed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
