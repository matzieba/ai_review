from __future__ import annotations

import re

from ai_review.config import SECRET_REDACTIONS, SENSITIVE_PATH_PATTERNS


def is_sensitive_path(path: str) -> bool:
    return any(pattern.search(path) for pattern in SENSITIVE_PATH_PATTERNS)


def scrub_sensitive_text(text: str) -> str:
    sanitized = text
    for pattern, replacement in SECRET_REDACTIONS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def sanitize_diff_for_prompt(diff: str) -> str:
    lines = diff.splitlines()
    sanitized_lines: list[str] = []
    emit_current_section = True

    for line in lines:
        if line.startswith("diff --git "):
            match = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
            path = ""
            if match:
                path = match.group(2)
            emit_current_section = not is_sensitive_path(path)

            if emit_current_section:
                sanitized_lines.append(line)
            else:
                sanitized_lines.append(line)
                if path:
                    sanitized_lines.append(f"# [REDACTED SENSITIVE FILE DIFF: {path}]")
                else:
                    sanitized_lines.append("# [REDACTED SENSITIVE FILE DIFF]")
            continue

        if emit_current_section:
            sanitized_lines.append(line)

    return scrub_sensitive_text("\n".join(sanitized_lines))
