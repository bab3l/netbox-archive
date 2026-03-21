from virtualization.models import (
    Cluster,
    ClusterGroup,
    ClusterType,
    VMInterface,
    VirtualDisk,
    VirtualMachine,
)

from netbox_archive.tests.helpers import (
    DeleteTarget,
    cluster_dependency,
    cluster_group_dependency,
    cluster_type_dependency,
    combine_dependencies,
    dependent_factory,
    indexed_text,
    named_slug_factory,
    virtual_machine_dependency,
)


VIRTUALIZATION_DELETE_TARGETS = (
    DeleteTarget(
        domain="virtualization",
        label="Cluster",
        delete_permission="virtualization.delete_cluster",
        detail_viewname="virtualization-api:cluster-detail",
        create_instance=dependent_factory(
            Cluster,
            dependencies=combine_dependencies(
                cluster_type_dependency(),
                cluster_group_dependency(),
            ),
            name=indexed_text("Coverage Cluster"),
        ),
    ),
    DeleteTarget(
        domain="virtualization",
        label="VirtualMachine",
        delete_permission="virtualization.delete_virtualmachine",
        detail_viewname="virtualization-api:virtualmachine-detail",
        create_instance=dependent_factory(
            VirtualMachine,
            dependencies=cluster_dependency(),
            name=indexed_text("Coverage Virtual Machine"),
        ),
    ),
    DeleteTarget(
        domain="virtualization",
        label="VMInterface",
        delete_permission="virtualization.delete_vminterface",
        detail_viewname="virtualization-api:vminterface-detail",
        create_instance=dependent_factory(
            VMInterface,
            dependencies=virtual_machine_dependency(),
            name="eth0",
        ),
    ),
    DeleteTarget(
        domain="virtualization",
        label="VirtualDisk",
        delete_permission="virtualization.delete_virtualdisk",
        detail_viewname="virtualization-api:virtualdisk-detail",
        create_instance=dependent_factory(
            VirtualDisk,
            dependencies=virtual_machine_dependency(),
            name=indexed_text("Coverage Virtual Disk"),
            size=10240,
        ),
    ),
    DeleteTarget(
        domain="virtualization",
        label="ClusterType",
        delete_permission="virtualization.delete_clustertype",
        detail_viewname="virtualization-api:clustertype-detail",
        create_instance=named_slug_factory(
            ClusterType,
            name_prefix="Coverage Cluster Type",
            slug_prefix="coverage-cluster-type",
        ),
    ),
    DeleteTarget(
        domain="virtualization",
        label="ClusterGroup",
        delete_permission="virtualization.delete_clustergroup",
        detail_viewname="virtualization-api:clustergroup-detail",
        create_instance=named_slug_factory(
            ClusterGroup,
            name_prefix="Coverage Cluster Group",
            slug_prefix="coverage-cluster-group",
        ),
    ),
)
