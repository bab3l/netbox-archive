from tenancy.models import (
    Contact,
    ContactAssignment,
    ContactGroup,
    ContactRole,
    Tenant,
    TenantGroup,
)

from netbox_archive.tests.helpers import (
    DeleteTarget,
    combine_dependencies,
    dependent_factory,
    named_factory,
    named_slug_factory,
    site_object_target_dependency,
)


TENANCY_DELETE_TARGETS = (
    DeleteTarget(
        domain="tenancy",
        label="Tenant",
        delete_permission="tenancy.delete_tenant",
        detail_viewname="tenancy-api:tenant-detail",
        create_instance=named_slug_factory(
            Tenant,
            name_prefix="Coverage Tenant",
            slug_prefix="coverage-tenant",
        ),
    ),
    DeleteTarget(
        domain="tenancy",
        label="TenantGroup",
        delete_permission="tenancy.delete_tenantgroup",
        detail_viewname="tenancy-api:tenantgroup-detail",
        create_instance=named_slug_factory(
            TenantGroup,
            name_prefix="Coverage Tenant Group",
            slug_prefix="coverage-tenant-group",
        ),
    ),
    DeleteTarget(
        domain="tenancy",
        label="ContactRole",
        delete_permission="tenancy.delete_contactrole",
        detail_viewname="tenancy-api:contactrole-detail",
        create_instance=named_slug_factory(
            ContactRole,
            name_prefix="Coverage Contact Role",
            slug_prefix="coverage-contact-role",
        ),
    ),
    DeleteTarget(
        domain="tenancy",
        label="ContactGroup",
        delete_permission="tenancy.delete_contactgroup",
        detail_viewname="tenancy-api:contactgroup-detail",
        create_instance=named_slug_factory(
            ContactGroup,
            name_prefix="Coverage Contact Group",
            slug_prefix="coverage-contact-group",
        ),
    ),
    DeleteTarget(
        domain="tenancy",
        label="Contact",
        delete_permission="tenancy.delete_contact",
        detail_viewname="tenancy-api:contact-detail",
        create_instance=named_factory(
            Contact,
            prefix="Coverage Contact",
        ),
    ),
    DeleteTarget(
        domain="tenancy",
        label="ContactAssignment",
        delete_permission="tenancy.delete_contactassignment",
        detail_viewname="tenancy-api:contactassignment-detail",
        create_instance=dependent_factory(
            ContactAssignment,
            dependencies=combine_dependencies(
                {"contact": named_factory(Contact, prefix="Coverage Contact Assignment Contact")},
                {
                    "role": named_slug_factory(
                        ContactRole,
                        name_prefix="Coverage Contact Assignment Role",
                        slug_prefix="coverage-contact-assignment-role",
                    )
                },
                site_object_target_dependency(
                    name_prefix="Coverage Contact Assignment Site",
                    slug_prefix="coverage-contact-assignment-site",
                ),
            ),
        ),
        expects_cascaded_journal_archive=False,
    ),
)
