from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile


def detect_secrets_guard(prompt_payload: str) -> tuple[bool, str]:
    if not shutil.which("detect-secrets"):
        return True, "detect-secrets not installed; skipping detect-secrets guard."

    with tempfile.TemporaryDirectory() as tmpdir:
        source_path = os.path.join(tmpdir, "prompt_payload.txt")
        with open(source_path, "w", encoding="utf-8") as file_obj:
            file_obj.write(prompt_payload)

        proc = subprocess.run(
            ["detect-secrets", "scan", source_path],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            stderr = (proc.stderr or "").strip()
            return False, f"detect-secrets execution failed: {stderr}"

        output = proc.stdout or ""
        try:
            data = json.loads(output)
        except json.JSONDecodeError:
            return False, "detect-secrets returned invalid JSON output."

        findings_count = 0
        results = data.get("results", {})
        if isinstance(results, dict):
            for file_results in results.values():
                if isinstance(file_results, list):
                    findings_count += len(file_results)

        if findings_count > 0:
            return (
                False,
                f"detect-secrets found potential secrets in prompt payload ({findings_count} findings).",
            )

        return True, "detect-secrets found no leaks in prompt payload."
