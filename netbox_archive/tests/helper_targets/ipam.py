from ipam.models import ASN, ASNRange, Aggregate, FHRPGroup, FHRPGroupAssignment, IPAddress, IPRange, Prefix, RIR, Role, RouteTarget, Service, ServiceTemplate, VLAN, VLANGroup, VRF

from netbox_archive.tests.helpers import DeleteTarget, IPNetwork, combine_dependencies, create_factory, dependent_factory, fhrp_group_dependency, indexed_slug, indexed_text, interface_dependency, named_factory, named_slug_factory, rir_dependency, virtual_machine_dependency, vlan_group_dependency


IPAM_DELETE_TARGETS = (
    DeleteTarget(
        domain="ipam",
        label="ASN",
        delete_permission="ipam.delete_asn",
        detail_viewname="ipam-api:asn-detail",
        create_instance=dependent_factory(
            ASN,
            dependencies=rir_dependency(
                name_prefix="Coverage ASN RIR",
                slug_prefix="coverage-asn-rir",
            ),
            asn=lambda index: 64512 + index,
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="ASNRange",
        delete_permission="ipam.delete_asnrange",
        detail_viewname="ipam-api:asnrange-detail",
        create_instance=dependent_factory(
            ASNRange,
            dependencies=rir_dependency(
                name_prefix="Coverage ASN Range RIR",
                slug_prefix="coverage-asn-range-rir",
            ),
            name=indexed_text("Coverage ASN Range"),
            slug=indexed_slug("coverage-asn-range"),
            start=lambda index: 64600 + (index * 10),
            end=lambda index: 64609 + (index * 10),
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="FHRPGroup",
        delete_permission="ipam.delete_fhrpgroup",
        detail_viewname="ipam-api:fhrpgroup-detail",
        create_instance=create_factory(
            FHRPGroup,
            group_id=lambda index: 10 + index,
            protocol="vrrp",
            name=indexed_text("Coverage FHRP Group"),
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="FHRPGroupAssignment",
        delete_permission="ipam.delete_fhrpgroupassignment",
        detail_viewname="ipam-api:fhrpgroupassignment-detail",
        create_instance=dependent_factory(
            FHRPGroupAssignment,
            dependencies=combine_dependencies(
                interface_dependency(),
                fhrp_group_dependency(prefix="Coverage FHRP Assignment Group", group_id_base=200),
            ),
            priority=100,
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="ipam",
        label="RIR",
        delete_permission="ipam.delete_rir",
        detail_viewname="ipam-api:rir-detail",
        create_instance=named_slug_factory(
            RIR,
            name_prefix="Coverage RIR",
            slug_prefix="coverage-rir",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="Role",
        delete_permission="ipam.delete_role",
        detail_viewname="ipam-api:role-detail",
        create_instance=named_slug_factory(
            Role,
            name_prefix="Coverage Role",
            slug_prefix="coverage-role",
            weight=lambda index: 1000 + index,
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="RouteTarget",
        delete_permission="ipam.delete_routetarget",
        detail_viewname="ipam-api:routetarget-detail",
        create_instance=named_factory(
            RouteTarget,
            prefix="65000:",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="VRF",
        delete_permission="ipam.delete_vrf",
        detail_viewname="ipam-api:vrf-detail",
        create_instance=create_factory(
            VRF,
            name=indexed_text("Coverage VRF"),
            rd=lambda index: f"65000:{index}",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="VLANGroup",
        delete_permission="ipam.delete_vlangroup",
        detail_viewname="ipam-api:vlangroup-detail",
        create_instance=named_slug_factory(
            VLANGroup,
            name_prefix="Coverage VLAN Group",
            slug_prefix="coverage-vlan-group",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="Aggregate",
        delete_permission="ipam.delete_aggregate",
        detail_viewname="ipam-api:aggregate-detail",
        create_instance=dependent_factory(
            Aggregate,
            dependencies=rir_dependency(
                name_prefix="Coverage Aggregate RIR",
                slug_prefix="coverage-aggregate-rir",
            ),
            prefix=lambda index: f"10.{index}.0.0/16",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="VLAN",
        delete_permission="ipam.delete_vlan",
        detail_viewname="ipam-api:vlan-detail",
        create_instance=dependent_factory(
            VLAN,
            dependencies=vlan_group_dependency(),
            name=indexed_text("Coverage VLAN"),
            vid=lambda index: 100 + index,
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="Prefix",
        delete_permission="ipam.delete_prefix",
        detail_viewname="ipam-api:prefix-detail",
        create_instance=create_factory(
            Prefix,
            prefix=lambda index: f"10.{index}.0.0/24",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="IPAddress",
        delete_permission="ipam.delete_ipaddress",
        detail_viewname="ipam-api:ipaddress-detail",
        create_instance=create_factory(
            IPAddress,
            address=lambda index: f"10.{index}.0.10/24",
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="IPRange",
        delete_permission="ipam.delete_iprange",
        detail_viewname="ipam-api:iprange-detail",
        create_instance=create_factory(
            IPRange,
            start_address=lambda index: IPNetwork(f"10.{index}.0.10/24"),
            end_address=lambda index: IPNetwork(f"10.{index}.0.20/24"),
            status="active",
            mark_utilized=False,
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="ServiceTemplate",
        delete_permission="ipam.delete_servicetemplate",
        detail_viewname="ipam-api:servicetemplate-detail",
        create_instance=create_factory(
            ServiceTemplate,
            name=indexed_text("Coverage Service Template"),
            protocol="tcp",
            ports=[443],
        ),
    ),
    DeleteTarget(
        domain="ipam",
        label="Service",
        delete_permission="ipam.delete_service",
        detail_viewname="ipam-api:service-detail",
        create_instance=dependent_factory(
            Service,
            dependencies=virtual_machine_dependency(),
            name=indexed_text("Coverage Service"),
            protocol="tcp",
            ports=[443],
        ),
    ),
)
