from __future__ import annotations

import subprocess


def run_command(command: list[str]) -> str:
    proc = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.strip()
        raise RuntimeError(f"Command failed ({' '.join(command)}): {stderr}")
    return proc.stdout.strip()


def run_command_or_none(command: list[str]) -> str | None:
    try:
        return run_command(command)
    except Exception:
        return None
