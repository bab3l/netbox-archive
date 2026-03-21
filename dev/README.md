# Local development

This directory contains a minimal Docker-based NetBox development environment pinned to NetBox `4.1.11`.

## Start the stack

```powershell
cd dev
docker compose up -d
```

NetBox will be available on `http://localhost:8000`.

## Create plugin migrations

```powershell
docker compose exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py makemigrations netbox_archive
docker compose exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py migrate
```

## Notes

- The plugin is installed in editable mode from the repository root.
- NetBox config is loaded from `dev/netbox/config/extra.py`.
- `DEVELOPER=true` is enabled so plugin migrations can be generated.
