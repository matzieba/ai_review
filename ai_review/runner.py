from __future__ import annotations

import json
import os
import sys

from ai_review.bitbucket import (
    existing_comments_context,
    extract_existing_fingerprints,
    fetch_existing_pr_comments,
    post_comment_to_bitbucket_pr,
)
from ai_review.config import (
    FINGERPRINT_MARKER_PREFIX,
    MAX_COMMENT_FINDINGS,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
    OUTPUT_REPORT,
    SYSTEM_PROMPT,
    USER_PROMPT_TEMPLATE,
)
from ai_review.git_diff import best_target_branch, collect_diff
from ai_review.openai_client import OpenAIProvider
from ai_review.reporting import (
    finding_fingerprint,
    fingerprint_marker,
    format_finding_comment,
    normalize_report,
)
from ai_review.sanitization import sanitize_diff_for_prompt
from ai_review.security_guard import detect_secrets_guard


def run() -> int:
    target_branch = best_target_branch()
    source_branch = os.getenv("BITBUCKET_BRANCH", "unknown")
    repo_slug = os.getenv("BITBUCKET_REPO_FULL_NAME", "unknown")

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        report = {
            "summary": "AI review skipped: Missing OPENAI_API_KEY for AI review",
            "findings": [],
        }
        with open(OUTPUT_REPORT, "w", encoding="utf-8") as file_obj:
            json.dump(report, file_obj, indent=2)
        print("Skipping AI review: Missing OPENAI_API_KEY for AI review")
        print(f"Report written to: {OUTPUT_REPORT}")
        return 0

    provider = OpenAIProvider(
        api_key=api_key,
        model=OPENAI_MODEL,
        base_url=OPENAI_BASE_URL,
    )

    diff = sanitize_diff_for_prompt(collect_diff(target_branch=target_branch))
    comments = fetch_existing_pr_comments()
    comments_context = existing_comments_context(comments)
    prompt_payload = f"{diff}\n\n{comments_context}"
    secrets_ok, secrets_message = detect_secrets_guard(prompt_payload)
    print(secrets_message)
    if not secrets_ok:
        report = {
            "summary": (
                "AI review skipped: detect-secrets detected potential secret leakage risk "
                "in prompt payload."
            ),
            "findings": [],
        }
        with open(OUTPUT_REPORT, "w", encoding="utf-8") as file_obj:
            json.dump(report, file_obj, indent=2)
        print(f"Report written to: {OUTPUT_REPORT}")
        return 0

    user_prompt = USER_PROMPT_TEMPLATE.format(
        repo_slug=repo_slug,
        source_branch=source_branch,
        target_branch=target_branch,
        diff=diff,
        existing_comments_context=comments_context,
    )

    raw_report = provider.review(SYSTEM_PROMPT, user_prompt)
    report = normalize_report(raw_report)

    with open(OUTPUT_REPORT, "w", encoding="utf-8") as file_obj:
        json.dump(report, file_obj, indent=2)

    finding_count = len(report["findings"])
    print(f"AI code review complete. Findings: {finding_count}")
    print(f"Report written to: {OUTPUT_REPORT}")

    if finding_count == 0:
        post_comment_to_bitbucket_pr(
            "AI Code Review (Prototype): no findings. "
            f"Model `{OPENAI_MODEL}`, base `{target_branch}`.\n\n"
            f"<!-- {FINGERPRINT_MARKER_PREFIX}meta-no-findings -->"
        )
        return 0

    existing_fingerprints = extract_existing_fingerprints(comments)
    findings = report.get("findings", [])
    for finding in findings[:MAX_COMMENT_FINDINGS]:
        if not isinstance(finding, dict):
            continue
        fingerprint = finding_fingerprint(finding)
        if fingerprint in existing_fingerprints:
            continue
        path = str(finding.get("path", "")).strip()
        line = int(finding.get("line", 1) or 1)
        comment = (
            f"{format_finding_comment(finding)}\n\n{fingerprint_marker(fingerprint)}"
        )
        posted_inline = post_comment_to_bitbucket_pr(comment, path=path, line=line)
        if not posted_inline:
            fallback = f"{comment}\n\n(Location requested: {path}:{line})"
            post_comment_to_bitbucket_pr(fallback)

    if finding_count > MAX_COMMENT_FINDINGS:
        remaining = finding_count - MAX_COMMENT_FINDINGS
        post_comment_to_bitbucket_pr(
            f"AI Code Review (Prototype): {remaining} additional findings were not posted "
            f"due to MAX_COMMENT_FINDINGS={MAX_COMMENT_FINDINGS}. "
            "See ai-code-review-report.json artifact.\n\n"
            f"<!-- {FINGERPRINT_MARKER_PREFIX}meta-overflow -->"
        )

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except Exception as exc:
        print(f"AI code review failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
