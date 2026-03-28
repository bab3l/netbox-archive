"""
Aggregates delete-target tuples from ``helper_targets``.

Kept separate from ``helpers`` to avoid import cycles (``helper_targets`` import
helpers; helpers must not import ``helper_targets`` at module load).
"""

from __future__ import annotations

from netbox_archive.tests.helper_targets.circuits import CIRCUITS_DELETE_TARGETS
from netbox_archive.tests.helper_targets.core import CORE_DELETE_TARGETS
from netbox_archive.tests.helper_targets.dcim import DCIM_DELETE_TARGETS
from netbox_archive.tests.helper_targets.extras import EXTRAS_DELETE_TARGETS
from netbox_archive.tests.helper_targets.ipam import IPAM_DELETE_TARGETS
from netbox_archive.tests.helper_targets.tenancy import TENANCY_DELETE_TARGETS
from netbox_archive.tests.helper_targets.virtualization import VIRTUALIZATION_DELETE_TARGETS
from netbox_archive.tests.helper_targets.vpn import VPN_DELETE_TARGETS
from netbox_archive.tests.helper_targets.wireless import WIRELESS_DELETE_TARGETS
from netbox_archive.tests.helpers import DeleteTarget

DOMAIN_DELETE_TARGETS: dict[str, tuple[DeleteTarget, ...]] = {
    "core": CORE_DELETE_TARGETS,
    "dcim": DCIM_DELETE_TARGETS,
    "tenancy": TENANCY_DELETE_TARGETS,
    "circuits": CIRCUITS_DELETE_TARGETS,
    "ipam": IPAM_DELETE_TARGETS,
    "virtualization": VIRTUALIZATION_DELETE_TARGETS,
    "wireless": WIRELESS_DELETE_TARGETS,
    "vpn": VPN_DELETE_TARGETS,
    "extras": EXTRAS_DELETE_TARGETS,
}

REPRESENTATIVE_DELETE_TARGETS: tuple[DeleteTarget, ...] = tuple(
    target for domain_targets in DOMAIN_DELETE_TARGETS.values() for target in domain_targets
)
