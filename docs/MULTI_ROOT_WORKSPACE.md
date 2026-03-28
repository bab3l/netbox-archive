# Multi-root workspace (VS Code / Cursor)

Developers and agents often need **both** the NetBox plugin and the scenario harness open at once. This repo includes a workspace file that assumes the two git clones are **siblings** on disk.

## Layout

```text
<parent>/
  netbox-archive/          ← this repository (contains netbox-archive.code-workspace)
  netbox-archive-harness/  ← sibling clone
```

If your harness lives elsewhere, either move/reclone it next to the plugin or duplicate `netbox-archive.code-workspace` locally and edit the `path` for the harness folder.

## Open the workspace

1. In VS Code or Cursor: **File → Open Workspace from File…**
2. Choose `netbox-archive/netbox-archive.code-workspace` from this repo.

You should see two roots: **netbox-archive (plugin)** and **netbox-archive-harness**.

## Agent and rules behavior

- **Cursor rules:** `.cursor/rules/` under **netbox-archive** applies to that folder. The harness has its own `AGENTS.md`; add `.cursor/rules/` there only if you want harness-specific rules.
- **AGENTS.md:** Read `AGENTS.md` in each root for scope (plugin vs harness).
- **Default tasks:** Prefer running lint/type/test commands from the **plugin** root (`netbox-archive/`).

## Workspace file location

The committed file is `netbox-archive.code-workspace` at the root of **netbox-archive**. Paths inside it are relative to that file’s directory, so `../netbox-archive-harness` resolves to the sibling folder.

## Optional: workspace at parent level

If you prefer a workspace file sitting **above** both repos (e.g. `Dev/netbox-ecosystem.code-workspace`), create it locally with:

```json
{
  "folders": [
    { "name": "netbox-archive (plugin)", "path": "netbox-archive" },
    { "name": "netbox-archive-harness", "path": "netbox-archive-harness" }
  ]
}
```

Do not commit that file unless your team standardizes a single parent directory name.
