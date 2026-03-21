from circuits.models import (
    Circuit,
    CircuitGroup,
    CircuitGroupAssignment,
    CircuitTermination,
    CircuitType,
    Provider,
    ProviderAccount,
    ProviderNetwork,
)

from netbox_archive.tests.helpers import (
    DeleteTarget,
    circuit_dependency,
    circuit_group_dependency,
    circuit_type_dependency,
    combine_dependencies,
    dependent_factory,
    indexed_slug,
    indexed_text,
    named_slug_factory,
    provider_dependency,
    site_dependency,
)


CIRCUITS_DELETE_TARGETS = (
    DeleteTarget(
        domain="circuits",
        label="Provider",
        delete_permission="circuits.delete_provider",
        detail_viewname="circuits-api:provider-detail",
        create_instance=named_slug_factory(
            Provider,
            name_prefix="Coverage Provider",
            slug_prefix="coverage-provider",
        ),
    ),
    DeleteTarget(
        domain="circuits",
        label="ProviderAccount",
        delete_permission="circuits.delete_provideraccount",
        detail_viewname="circuits-api:provideraccount-detail",
        create_instance=dependent_factory(
            ProviderAccount,
            dependencies=provider_dependency(
                name_prefix="Coverage Provider Account Provider",
                slug_prefix="coverage-provider-account-provider",
            ),
            account=indexed_slug("coverage-account"),
            name=indexed_text("Coverage Provider Account"),
        ),
    ),
    DeleteTarget(
        domain="circuits",
        label="ProviderNetwork",
        delete_permission="circuits.delete_providernetwork",
        detail_viewname="circuits-api:providernetwork-detail",
        create_instance=dependent_factory(
            ProviderNetwork,
            dependencies=provider_dependency(
                name_prefix="Coverage Provider Network Provider",
                slug_prefix="coverage-provider-network-provider",
            ),
            name=indexed_text("Coverage Provider Network"),
        ),
    ),
    DeleteTarget(
        domain="circuits",
        label="CircuitType",
        delete_permission="circuits.delete_circuittype",
        detail_viewname="circuits-api:circuittype-detail",
        create_instance=named_slug_factory(
            CircuitType,
            name_prefix="Coverage Circuit Type",
            slug_prefix="coverage-circuit-type",
        ),
    ),
    DeleteTarget(
        domain="circuits",
        label="CircuitGroup",
        delete_permission="circuits.delete_circuitgroup",
        detail_viewname="circuits-api:circuitgroup-detail",
        create_instance=named_slug_factory(
            CircuitGroup,
            name_prefix="Coverage Circuit Group",
            slug_prefix="coverage-circuit-group",
        ),
    ),
    DeleteTarget(
        domain="circuits",
        label="Circuit",
        delete_permission="circuits.delete_circuit",
        detail_viewname="circuits-api:circuit-detail",
        create_instance=dependent_factory(
            Circuit,
            dependencies=combine_dependencies(
                provider_dependency(
                    name_prefix="Coverage Circuit Provider",
                    slug_prefix="coverage-circuit-provider",
                ),
                circuit_type_dependency(
                    name_prefix="Coverage Circuit Type Parent",
                    slug_prefix="coverage-circuit-type-parent",
                ),
            ),
            cid=indexed_slug("coverage-circuit"),
        ),
    ),
    DeleteTarget(
        domain="circuits",
        label="CircuitTermination",
        delete_permission="circuits.delete_circuittermination",
        detail_viewname="circuits-api:circuittermination-detail",
        create_instance=dependent_factory(
            CircuitTermination,
            dependencies=combine_dependencies(
                circuit_dependency(),
                site_dependency(
                    name_prefix="Coverage Circuit Termination Site",
                    slug_prefix="coverage-circuit-termination-site",
                ),
            ),
            term_side="A",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="circuits",
        label="CircuitGroupAssignment",
        delete_permission="circuits.delete_circuitgroupassignment",
        detail_viewname="circuits-api:circuitgroupassignment-detail",
        create_instance=dependent_factory(
            CircuitGroupAssignment,
            dependencies=combine_dependencies(
                circuit_dependency(),
                circuit_group_dependency(
                    name_prefix="Coverage Circuit Assignment Group",
                    slug_prefix="coverage-circuit-assignment-group",
                ),
            ),
        ),
        expects_cascaded_journal_archive=False,
    ),
)
