#!/bin/bash
set -euo pipefail

source /opt/netbox/venv/bin/activate
cd /workspace

pip install -e .
