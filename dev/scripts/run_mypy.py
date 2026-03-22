from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    runtime_path = repo_root / "mypy_runtime"

    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "netbox_archive_mypy_settings"
    env["PYTHONUTF8"] = "1"

    python_path_parts = [str(runtime_path)]
    if existing_python_path := env.get("PYTHONPATH"):
        python_path_parts.append(existing_python_path)
    env["PYTHONPATH"] = os.pathsep.join(python_path_parts)

    result = subprocess.run(
        [sys.executable, "-m", "mypy", *sys.argv[1:]],
        cwd=repo_root,
        env=env,
        check=False,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
