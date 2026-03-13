from __future__ import annotations

import re

MAX_DIFF_CHARS = 120000
OUTPUT_REPORT = "ai-code-review-report.json"
DEFAULT_TARGET_BRANCH = "main"
MAX_COMMENT_FINDINGS = 50
MAX_COMMENT_CHARS = 4000
OPENAI_MODEL = "gpt-5.2-codex"
OPENAI_BASE_URL = "https://api.openai.com/v1"
MAX_EXISTING_COMMENTS_CONTEXT_CHARS = 8000
FINGERPRINT_MARKER_PREFIX = "ai-cr-fp:"

SENSITIVE_PATH_PATTERNS = [
    re.compile(r"(^|/)\.env($|\.)", re.IGNORECASE),
    re.compile(r"(^|/)secrets?(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)credentials?(/|$)", re.IGNORECASE),
    re.compile(r"(^|/).*\.pem$", re.IGNORECASE),
    re.compile(r"(^|/).*\.key$", re.IGNORECASE),
    re.compile(r"(^|/).*\.p12$", re.IGNORECASE),
    re.compile(r"(^|/).*\.pfx$", re.IGNORECASE),
    re.compile(r"(^|/)id_rsa(\.pub)?$", re.IGNORECASE),
]

SECRET_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?"
            r"-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY_BLOCK]",
    ),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_ACCESS_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "[REDACTED_OPENAI_KEY]"),
    (
        re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._\-+/=]{20,}"),
        r"\1[REDACTED_BEARER_TOKEN]",
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|api[_-]?key)\b"
            r"(\s*[:=]\s*)([^\s'\"`]+|\"[^\"]*\"|'[^']*')"
        ),
        r"\1\2[REDACTED]",
    ),
]

SYSTEM_PROMPT = """You are a senior code reviewer.
Review the provided git diff and return only high-value findings:
- bugs
- security issues
- performance regressions
- data integrity risks
- missing edge case handling
Skip style-only comments.

Return strict JSON with this exact shape:
{
  "summary": "short summary",
  "findings": [
    {
      "path": "file path or empty string",
      "line": 1,
      "severity": "high|medium|low",
      "title": "short issue title",
      "details": "why this is a problem",
      "suggestion": "specific fix suggestion"
    }
  ]
}
If no issues were found, return findings as an empty list.
"""

USER_PROMPT_TEMPLATE = """Repository: {repo_slug}
Source branch: {source_branch}
Target branch: {target_branch}

Git diff:
```diff
{diff}
```

Existing PR AI comments context (avoid repeating already-raised issues):
{existing_comments_context}
"""
