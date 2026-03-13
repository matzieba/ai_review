from __future__ import annotations

import os
import subprocess

from ai_review.config import DEFAULT_TARGET_BRANCH, MAX_DIFF_CHARS
from ai_review.shell_utils import run_command_or_none


def best_target_branch() -> str:
    from_bitbucket = os.getenv("BITBUCKET_PR_DESTINATION_BRANCH")
    if from_bitbucket:
        return from_bitbucket
    return DEFAULT_TARGET_BRANCH


def _try_merge_base_diff(target_branch: str) -> str | None:
    merge_base = run_command_or_none(
        ["git", "merge-base", "HEAD", f"origin/{target_branch}"]
    )
    if not merge_base:
        return None
    return run_command_or_none(["git", "diff", "--unified=0", f"{merge_base}..HEAD"])


def collect_diff(target_branch: str) -> str:
    subprocess.run(
        ["git", "fetch", "--depth", "200", "origin", target_branch],
        check=False,
        capture_output=True,
        text=True,
    )

    diff = _try_merge_base_diff(target_branch)

    if not diff:
        subprocess.run(
            ["git", "fetch", "--unshallow", "origin", target_branch],
            check=False,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "fetch", "--depth", "2000", "origin", target_branch],
            check=False,
            capture_output=True,
            text=True,
        )
        diff = _try_merge_base_diff(target_branch)

    if not diff:
        diff = run_command_or_none(
            ["git", "diff", "--unified=0", f"origin/{target_branch}..HEAD"]
        )

    if not diff:
        has_parent = (
            subprocess.run(
                ["git", "rev-parse", "--verify", "HEAD~1"],
                check=False,
                capture_output=True,
                text=True,
            ).returncode
            == 0
        )
        if has_parent:
            diff = run_command_or_none(["git", "diff", "--unified=0", "HEAD~1..HEAD"])
        else:
            diff = run_command_or_none(
                ["git", "show", "--format=", "--unified=0", "HEAD"]
            )

    if not diff:
        raise RuntimeError("No diff found to review")

    if len(diff) > MAX_DIFF_CHARS:
        header = (
            f"# Diff truncated to first {MAX_DIFF_CHARS} characters "
            "for prototype limits\n"
        )
        return header + diff[:MAX_DIFF_CHARS]
    return diff
