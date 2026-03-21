#!/bin/bash
set -euo pipefail

/bin/bash /workspace/dev/scripts/bootstrap-plugin.sh
exec /opt/netbox/docker-entrypoint.sh /workspace/dev/scripts/run-worker.sh
