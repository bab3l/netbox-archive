#!/bin/bash
set -euo pipefail

/bin/bash /workspace/dev/scripts/bootstrap-plugin.sh
exec /opt/netbox/docker-entrypoint.sh /opt/netbox/launch-netbox.sh
