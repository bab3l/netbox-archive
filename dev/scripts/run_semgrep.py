from __future__ import annotations

import os
import subprocess


def main() -> int:
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")

    command = [
        "semgrep",
        "scan",
        "--config",
        "auto",
        "--error",
        "--exclude",
        "netbox_archive/tests",
        "--exclude",
        "netbox_archive/migrations",
        "--exclude",
        "dev",
        "--exclude",
        ".venv",
        "netbox_archive",
    ]
    return subprocess.call(command, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
