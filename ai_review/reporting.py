from __future__ import annotations

import hashlib
from typing import Any

from ai_review.config import FINGERPRINT_MARKER_PREFIX, MAX_COMMENT_CHARS


def normalize_report(raw_report: dict[str, Any]) -> dict[str, Any]:
    findings = raw_report.get("findings")
    if not isinstance(findings, list):
        findings = []

    normalized = []
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        line_value = finding.get("line", 1)
        try:
            line_number = int(line_value)
        except (TypeError, ValueError):
            line_number = 1
        normalized.append(
            {
                "path": str(finding.get("path", "")),
                "line": max(1, line_number),
                "severity": str(finding.get("severity", "low")).lower(),
                "title": str(finding.get("title", "")).strip(),
                "details": str(finding.get("details", "")).strip(),
                "suggestion": str(finding.get("suggestion", "")).strip(),
            }
        )

    return {
        "summary": str(raw_report.get("summary", "")).strip(),
        "findings": normalized,
    }


def format_finding_comment(finding: dict[str, Any]) -> str:
    severity = str(finding.get("severity", "low")).upper()
    title = str(finding.get("title", "")).strip() or "Untitled finding"
    details = str(finding.get("details", "")).strip()
    suggestion = str(finding.get("suggestion", "")).strip()
    lines = [f"[{severity}] {title}"]
    if details:
        lines.append("")
        lines.append(f"Details: {details}")
    if suggestion:
        lines.append("")
        lines.append(f"Suggestion: {suggestion}")
    comment = "\n".join(lines).strip()
    if len(comment) > MAX_COMMENT_CHARS:
        return (
            comment[: MAX_COMMENT_CHARS - 80]
            + "\n\n[Comment truncated. Full report is in ai-code-review-report.json artifact.]"
        )
    return comment


def finding_fingerprint(finding: dict[str, Any]) -> str:
    payload = "|".join(
        [
            str(finding.get("path", "")).strip().lower(),
            str(int(finding.get("line", 1) or 1)),
            str(finding.get("severity", "low")).strip().lower(),
            str(finding.get("title", "")).strip().lower(),
        ]
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def is_bot_comment(raw_comment: str) -> bool:
    return FINGERPRINT_MARKER_PREFIX in raw_comment


def fingerprint_marker(fingerprint: str) -> str:
    return f"<!-- {FINGERPRINT_MARKER_PREFIX}{fingerprint} -->"
