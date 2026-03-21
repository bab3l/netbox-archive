param(
    [Parameter(Position = 0)]
    [ValidateSet('dev-install', 'hooks-install', 'hooks-run', 'format', 'lint', 'security', 'audit')]
    [string]$Task = 'hooks-run'
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Python = Join-Path $RepoRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $Python)) {
    throw "Python executable not found at $Python"
}

switch ($Task) {
    'dev-install' {
        & $Python -m pip install -r (Join-Path $RepoRoot 'requirements-dev.txt')
    }
    'hooks-install' {
        & $Python -m pre_commit install
    }
    'hooks-run' {
        & $Python -m pre_commit run --all-files
    }
    'format' {
        & $Python -m ruff format $RepoRoot
    }
    'lint' {
        & $Python -m ruff check $RepoRoot
    }
    'security' {
        & $Python -m bandit -c (Join-Path $RepoRoot 'pyproject.toml') -r (Join-Path $RepoRoot 'netbox_archive') -x 'netbox_archive/tests,netbox_archive/migrations,dev,.venv'
    }
    'audit' {
        & $Python -m pip_audit
    }
}
