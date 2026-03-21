from __future__ import annotations

import base64

from dataclasses import dataclass
from typing import Any, Callable

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType

from circuits.models import Circuit, CircuitGroup, CircuitType, Provider
from dcim.models import (
    Device,
    DeviceRole,
    DeviceType,
    Interface,
    Manufacturer,
    RackRole,
    RearPort,
    Site,
)
from extras.models import JournalEntry
from ipam.models import FHRPGroup, IPAddress, RIR, VLANGroup
from virtualization.models import Cluster, ClusterGroup, ClusterType, VirtualMachine
from vpn.models import IKEPolicy, IPSecPolicy, L2VPN, Tunnel, TunnelGroup


User = get_user_model()
ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aD9kAAAAASUVORK5CYII="
)


@dataclass(frozen=True)
class DeleteTarget:
    domain: str
    label: str
    delete_permission: str
    detail_viewname: str
    create_instance: Callable[[int], object]
    expects_cascaded_journal_archive: bool = True
    expected_object_repr: Callable[[object], str] = str
    expects_prechange_snapshot: bool = True


def _resolve_factory_value(value: Any, index: int):
    return value(index) if callable(value) else value


def create_factory(model_class, **field_values: Any) -> Callable[[int], object]:
    def factory(index: int):
        return model_class.objects.create(
            **{field: _resolve_factory_value(value, index) for field, value in field_values.items()}
        )

    return factory


def indexed_text(prefix: str) -> Callable[[int], str]:
    return lambda index: f"{prefix} {index}"


def indexed_slug(prefix: str) -> Callable[[int], str]:
    return lambda index: f"{prefix}-{index}"


def dependent_factory(
    model_class,
    *,
    dependencies: dict[str, Callable[[int], object]] | None = None,
    **field_values: Any,
) -> Callable[[int], object]:
    return create_factory(model_class, **(dependencies or {}), **field_values)


def slugged_factory(
    model_class,
    *,
    label_field: str = "name",
    label_prefix: str,
    slug_prefix: str,
    dependencies: dict[str, Callable[[int], object]] | None = None,
    **extra_fields: Any,
) -> Callable[[int], object]:
    return dependent_factory(
        model_class,
        dependencies=dependencies,
        **{
            label_field: indexed_text(label_prefix),
            "slug": indexed_slug(slug_prefix),
            **extra_fields,
        },
    )


def named_factory(
    model, *, prefix: str, field_name: str = "name", **extra_fields: Any
) -> Callable[[int], object]:
    return create_factory(model, **{field_name: indexed_text(prefix), **extra_fields})


def named_slug_factory(
    model, *, name_prefix: str, slug_prefix: str, **extra_fields: Any
) -> Callable[[int], object]:
    return slugged_factory(
        model,
        label_prefix=name_prefix,
        slug_prefix=slug_prefix,
        **extra_fields,
    )


def user_factory(*, username_prefix: str = "coverage-user") -> Callable[[int], object]:
    return create_factory(User, username=indexed_slug(username_prefix))


def site_dependency(
    *, name_prefix: str = "Coverage Parent Site", slug_prefix: str = "coverage-parent-site"
):
    return {"site": named_slug_factory(Site, name_prefix=name_prefix, slug_prefix=slug_prefix)}


def manufacturer_dependency(
    *,
    name_prefix: str = "Coverage Manufacturer",
    slug_prefix: str = "coverage-manufacturer",
):
    return {
        "manufacturer": named_slug_factory(
            Manufacturer, name_prefix=name_prefix, slug_prefix=slug_prefix
        )
    }


def provider_dependency(
    *, name_prefix: str = "Coverage Provider", slug_prefix: str = "coverage-provider"
):
    return {
        "provider": named_slug_factory(Provider, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def rir_dependency(*, name_prefix: str = "Coverage RIR", slug_prefix: str = "coverage-rir"):
    return {"rir": named_slug_factory(RIR, name_prefix=name_prefix, slug_prefix=slug_prefix)}


def user_dependency(*, username_prefix: str = "coverage-user"):
    return {"user": user_factory(username_prefix=username_prefix)}


def combine_dependencies(*dependency_maps: dict[str, Callable[[int], object]]):
    combined: dict[str, Callable[[int], object]] = {}
    for dependency_map in dependency_maps:
        combined.update(dependency_map)
    return combined


def rack_role_dependency(
    *, name_prefix: str = "Coverage Rack Role", slug_prefix: str = "coverage-rack-role"
):
    return {
        "role": named_slug_factory(
            RackRole,
            name_prefix=name_prefix,
            slug_prefix=slug_prefix,
            color="654321",
        )
    }


def device_role_dependency(
    *,
    name_prefix: str = "Coverage Device Role",
    slug_prefix: str = "coverage-device-role",
):
    return {
        "role": named_slug_factory(
            DeviceRole,
            name_prefix=name_prefix,
            slug_prefix=slug_prefix,
            color="abcdef",
        )
    }


def device_type_dependency(
    *,
    model_prefix: str = "Coverage Device Type",
    slug_prefix: str = "coverage-device-type",
    manufacturer_name_prefix: str = "Coverage Device Manufacturer",
    manufacturer_slug_prefix: str = "coverage-device-manufacturer",
):
    return {
        "device_type": slugged_factory(
            DeviceType,
            label_field="model",
            label_prefix=model_prefix,
            slug_prefix=slug_prefix,
            dependencies=manufacturer_dependency(
                name_prefix=manufacturer_name_prefix,
                slug_prefix=manufacturer_slug_prefix,
            ),
        )
    }


def vlan_group_dependency(
    *,
    name_prefix: str = "Coverage VLAN Group",
    slug_prefix: str = "coverage-vlan-group",
):
    return {
        "group": named_slug_factory(VLANGroup, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def interface_dependency():
    return {
        "interface": dependent_factory(
            Interface,
            dependencies=device_dependency(),
            name="eth0",
            type="1000base-t",
        )
    }


def fhrp_group_dependency(*, prefix: str = "Coverage FHRP Group", group_id_base: int = 100):
    return {
        "group": create_factory(
            FHRPGroup,
            group_id=lambda index: group_id_base + index,
            protocol="vrrp",
            name=indexed_text(prefix),
        )
    }


def cluster_type_dependency(
    *,
    name_prefix: str = "Coverage Cluster Type",
    slug_prefix: str = "coverage-cluster-type",
):
    return {
        "type": named_slug_factory(ClusterType, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def cluster_group_dependency(
    *,
    name_prefix: str = "Coverage Cluster Group",
    slug_prefix: str = "coverage-cluster-group",
):
    return {
        "group": named_slug_factory(ClusterGroup, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def cluster_dependency():
    return {
        "cluster": dependent_factory(
            Cluster,
            dependencies=combine_dependencies(
                cluster_type_dependency(),
                cluster_group_dependency(),
            ),
            name=indexed_text("Coverage Cluster"),
        )
    }


def virtual_machine_dependency():
    return {
        "virtual_machine": dependent_factory(
            VirtualMachine,
            dependencies=cluster_dependency(),
            name=indexed_text("Coverage Virtual Machine"),
        )
    }


def tunnel_group_dependency(
    *,
    name_prefix: str = "Coverage Tunnel Group",
    slug_prefix: str = "coverage-tunnel-group",
):
    return {
        "group": named_slug_factory(TunnelGroup, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def ike_policy_dependency(*, prefix: str = "Coverage IKE Policy"):
    return {"ike_policy": named_factory(IKEPolicy, prefix=prefix)}


def ipsec_policy_dependency(*, prefix: str = "Coverage IPSec Policy"):
    return {"ipsec_policy": named_factory(IPSecPolicy, prefix=prefix)}


def l2vpn_dependency(*, name_prefix: str = "Coverage L2VPN", slug_prefix: str = "coverage-l2vpn"):
    return {
        "l2vpn": named_slug_factory(
            L2VPN,
            name_prefix=name_prefix,
            slug_prefix=slug_prefix,
            type="vpws",
        )
    }


def tunnel_dependency():
    return {
        "tunnel": dependent_factory(
            Tunnel,
            dependencies=tunnel_group_dependency(),
            name=indexed_text("Coverage Tunnel"),
            status="active",
            encapsulation="ipsec",
        )
    }


def site_termination_dependency(
    *,
    name_prefix: str = "Coverage Termination Site",
    slug_prefix: str = "coverage-termination-site",
):
    return {
        "termination": named_slug_factory(Site, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def outside_ip_dependency(*, network_prefix: str = "198.51.100"):
    return {
        "outside_ip": create_factory(
            IPAddress, address=lambda index: f"{network_prefix}.{index}/32"
        )
    }


def circuit_type_dependency(
    *,
    name_prefix: str = "Coverage Circuit Type",
    slug_prefix: str = "coverage-circuit-type",
):
    return {
        "type": named_slug_factory(CircuitType, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def circuit_group_dependency(
    *,
    name_prefix: str = "Coverage Circuit Group",
    slug_prefix: str = "coverage-circuit-group",
):
    return {
        "group": named_slug_factory(CircuitGroup, name_prefix=name_prefix, slug_prefix=slug_prefix)
    }


def circuit_dependency():
    return {
        "circuit": dependent_factory(
            Circuit,
            dependencies=combine_dependencies(
                provider_dependency(),
                circuit_type_dependency(),
            ),
            cid=indexed_slug("coverage-circuit"),
        )
    }


def device_dependency():
    return {
        "device": dependent_factory(
            Device,
            dependencies=combine_dependencies(
                device_type_dependency(),
                device_role_dependency(),
                site_dependency(
                    name_prefix="Coverage Device Site",
                    slug_prefix="coverage-device-site",
                ),
            ),
            name=indexed_slug("coverage-device"),
        )
    }


def site_object_target_dependency(
    *,
    name_prefix: str = "Coverage Target Site",
    slug_prefix: str = "coverage-target-site",
):
    return {
        "object_type": lambda index: ContentType.objects.get_for_model(Site),
        "object_id": lambda index: (
            named_slug_factory(
                Site,
                name_prefix=name_prefix,
                slug_prefix=slug_prefix,
            )(index).pk
        ),
    }


def rear_port_dependency():
    return {
        "rear_port": dependent_factory(
            RearPort,
            dependencies=device_dependency(),
            name="Rear0",
            type="8p8c",
            positions=1,
        )
    }


def create_journal_entry(*, instance, user, comments: str) -> JournalEntry:
    return JournalEntry.objects.create(
        assigned_object=instance,
        created_by=user,
        comments=comments,
    )


from netbox_archive.tests.helper_targets.circuits import CIRCUITS_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.core import CORE_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.dcim import DCIM_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.extras import EXTRAS_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.ipam import IPAM_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.tenancy import TENANCY_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.virtualization import VIRTUALIZATION_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.vpn import VPN_DELETE_TARGETS  # noqa: E402
from netbox_archive.tests.helper_targets.wireless import WIRELESS_DELETE_TARGETS  # noqa: E402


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
