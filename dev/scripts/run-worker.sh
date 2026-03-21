#!/bin/bash
set -euo pipefail

source /opt/netbox/venv/bin/activate
cd /opt/netbox/netbox

exec /opt/netbox/venv/bin/python manage.py rqworker
