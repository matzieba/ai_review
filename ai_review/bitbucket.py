from __future__ import annotations

import json
import os
import re
from typing import Any

import requests

from ai_review.config import (
    FINGERPRINT_MARKER_PREFIX,
    MAX_EXISTING_COMMENTS_CONTEXT_CHARS,
)
from ai_review.reporting import is_bot_comment
from ai_review.sanitization import scrub_sensitive_text


def get_bitbucket_pr_api_context() -> tuple[str, str, str] | None:
    pr_id = os.getenv("BITBUCKET_PR_ID")
    repo_full_name = os.getenv("BITBUCKET_REPO_FULL_NAME")
    token = os.getenv("BITBUCKET_REPOSITORY_ACCESS_TOKEN")
    if not pr_id or not repo_full_name or not token:
        return None
    return pr_id, repo_full_name, token


def fetch_existing_pr_comments() -> list[dict[str, Any]]:
    ctx = get_bitbucket_pr_api_context()
    if not ctx:
        return []

    pr_id, repo_full_name, token = ctx
    url = (
        f"https://api.bitbucket.org/2.0/repositories/"
        f"{repo_full_name}/pullrequests/{pr_id}/comments?pagelen=100"
    )

    comments: list[dict[str, Any]] = []
    while url:
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        if response.status_code >= 400:
            request_id = response.headers.get("x-request-id", "n/a")
            print(
                "Failed to fetch existing PR comments: "
                f"status={response.status_code}, request_id={request_id}"
            )
            return comments

        try:
            data = response.json()
        except json.JSONDecodeError:
            request_id = response.headers.get("x-request-id", "n/a")
            print(
                "Failed to decode PR comments response JSON: "
                f"status={response.status_code}, request_id={request_id}"
            )
            return comments

        values = data.get("values", [])
        if isinstance(values, list):
            comments.extend(v for v in values if isinstance(v, dict))
        next_url = data.get("next")
        url = next_url if isinstance(next_url, str) else ""
    return comments


def extract_existing_fingerprints(comments: list[dict[str, Any]]) -> set[str]:
    result: set[str] = set()
    marker_regex = re.compile(
        rf"{re.escape(FINGERPRINT_MARKER_PREFIX)}([a-f0-9]{{16}})"
    )
    for comment in comments:
        content_raw = (
            comment.get("content", {}).get("raw", "")
            if isinstance(comment.get("content"), dict)
            else ""
        )
        if not isinstance(content_raw, str):
            continue
        if not is_bot_comment(content_raw):
            continue
        for match in marker_regex.findall(content_raw):
            result.add(match)
    return result


def existing_comments_context(comments: list[dict[str, Any]]) -> str:
    snippets: list[str] = []
    for comment in comments:
        raw = (
            comment.get("content", {}).get("raw", "")
            if isinstance(comment.get("content"), dict)
            else ""
        )
        if not isinstance(raw, str):
            continue
        if not is_bot_comment(raw):
            continue
        cleaned = raw.strip()
        if not cleaned:
            continue
        snippets.append(cleaned[:800])

    if not snippets:
        return "No existing PR comments."

    joined = "\n\n---\n\n".join(snippets)
    if len(joined) > MAX_EXISTING_COMMENTS_CONTEXT_CHARS:
        joined = (
            joined[:MAX_EXISTING_COMMENTS_CONTEXT_CHARS] + "\n\n[Context truncated]"
        )
    return scrub_sensitive_text(joined)


def post_comment_to_bitbucket_pr(
    comment: str,
    path: str | None = None,
    line: int | None = None,
) -> bool:
    ctx = get_bitbucket_pr_api_context()
    if not ctx:
        print(
            "Skipping PR comment: missing BITBUCKET_PR_ID, BITBUCKET_REPO_FULL_NAME, "
            "or BITBUCKET_REPOSITORY_ACCESS_TOKEN."
        )
        return False
    pr_id, repo_full_name, repository_access_token = ctx

    url = (
        f"https://api.bitbucket.org/2.0/repositories/"
        f"{repo_full_name}/pullrequests/{pr_id}/comments"
    )
    payload = {"content": {"raw": comment}}
    if path and isinstance(line, int):
        payload["inline"] = {
            "path": path,
            "to": max(1, line),
        }

    response = requests.post(
        url,
        json=payload,
        headers={"Authorization": f"Bearer {repository_access_token}"},
        timeout=30,
    )

    if response.status_code >= 400:
        request_id = response.headers.get("x-request-id", "n/a")
        print(
            "Failed to post PR comment: "
            f"status={response.status_code}, request_id={request_id}"
        )
        return False
    location = f" at {path}:{line}" if path and line else ""
    print(f"Posted AI review comment to PR #{pr_id}{location}.")
    return True
