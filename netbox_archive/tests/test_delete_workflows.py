from __future__ import annotations

from django.urls import reverse
from rest_framework import status

from circuits.models import (
    Circuit,
    CircuitGroup,
    CircuitGroupAssignment,
    CircuitTermination,
    CircuitType,
    Provider,
)
from dcim.models import ConsolePortTemplate, DeviceType, Manufacturer, Site
from extras.models import JournalEntry
from netbox_archive.models import ArchivedDeletion
from netbox_archive.tests.delete_targets_registry import REPRESENTATIVE_DELETE_TARGETS
from netbox_archive.tests.helpers import create_journal_entry
from tenancy.models import Tenant
from utilities.testing import APITestCase


class DeleteArchivePersistenceTest(APITestCase):
    def test_delete_site_archives_site_and_cascaded_journal_entries(self):
        site = Site.objects.create(name="Compliance Site", slug="compliance-site")
        journal_entry = JournalEntry.objects.create(
            assigned_object=site,
            created_by=self.user,
            comments="Compliance note",
        )

        self.add_permissions("dcim.delete_site")
        response = self.client.delete(
            reverse("dcim-api:site-detail", kwargs={"pk": site.pk}),
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

        site_archive = ArchivedDeletion.objects.get(
            object_type__app_label="dcim",
            object_type__model="site",
            object_id=str(site.pk),
        )
        self.assertEqual(site_archive.object_repr, site.name)
        self.assertEqual(site_archive.data["name"], site.name)
        self.assertEqual(site_archive.snapshots["prechange"]["name"], site.name)
        self.assertEqual(site_archive.username, self.user.username)
        self.assertEqual(len(site_archive.journal_entries), 1)
        self.assertEqual(site_archive.journal_entries[0]["id"], journal_entry.pk)
        self.assertEqual(site_archive.journal_entries[0]["comments"], "Compliance note")

        journal_archive = ArchivedDeletion.objects.get(
            object_type__app_label="extras",
            object_type__model="journalentry",
            object_id=str(journal_entry.pk),
        )
        self.assertEqual(journal_archive.data["comments"], "Compliance note")
        self.assertEqual(journal_archive.username, self.user.username)

    def test_bulk_delete_archives_all_deleted_sites_and_cascaded_journal_entries(self):
        sites = [
            Site.objects.create(
                name=f"Bulk Compliance Site {index}", slug=f"bulk-compliance-site-{index}"
            )
            for index in range(1, 4)
        ]
        journal_entries = [
            JournalEntry.objects.create(
                assigned_object=site,
                created_by=self.user,
                comments=f"Journal for {site.name}",
            )
            for site in sites
        ]

        self.add_permissions("dcim.delete_site")
        response = self.client.delete(
            reverse("dcim-api:site-list"),
            [{"id": site.pk} for site in sites],
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

        site_archives = ArchivedDeletion.objects.filter(
            object_type__app_label="dcim",
            object_type__model="site",
            object_id__in=[str(site.pk) for site in sites],
        )
        self.assertEqual(site_archives.count(), 3)
        for site in sites:
            archive = site_archives.get(object_id=str(site.pk))
            self.assertEqual(archive.data["name"], site.name)
            self.assertEqual(len(archive.journal_entries), 1)

        journal_archives = ArchivedDeletion.objects.filter(
            object_type__app_label="extras",
            object_type__model="journalentry",
            object_id__in=[str(entry.pk) for entry in journal_entries],
        )
        self.assertEqual(journal_archives.count(), 3)

    def test_delete_tenant_archives_tenant_and_cascaded_journal_entries(self):
        tenant = Tenant.objects.create(name="Compliance Tenant", slug="compliance-tenant")
        journal_entry = JournalEntry.objects.create(
            assigned_object=tenant,
            created_by=self.user,
            comments="Tenant compliance note",
        )

        self.add_permissions("tenancy.delete_tenant")
        response = self.client.delete(
            reverse("tenancy-api:tenant-detail", kwargs={"pk": tenant.pk}),
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

        tenant_archive = ArchivedDeletion.objects.get(
            object_type__app_label="tenancy",
            object_type__model="tenant",
            object_id=str(tenant.pk),
        )
        self.assertEqual(tenant_archive.object_repr, tenant.name)
        self.assertEqual(tenant_archive.data["name"], tenant.name)
        self.assertEqual(tenant_archive.snapshots["prechange"]["name"], tenant.name)
        self.assertEqual(tenant_archive.username, self.user.username)
        self.assertEqual(len(tenant_archive.journal_entries), 1)
        self.assertEqual(tenant_archive.journal_entries[0]["id"], journal_entry.pk)
        self.assertEqual(tenant_archive.journal_entries[0]["comments"], "Tenant compliance note")

        journal_archive = ArchivedDeletion.objects.get(
            object_type__app_label="extras",
            object_type__model="journalentry",
            object_id=str(journal_entry.pk),
        )
        self.assertEqual(journal_archive.data["comments"], "Tenant compliance note")
        self.assertEqual(journal_archive.username, self.user.username)

    def test_bulk_delete_archives_all_deleted_tenants_and_cascaded_journal_entries(self):
        tenants = [
            Tenant.objects.create(
                name=f"Bulk Compliance Tenant {index}", slug=f"bulk-compliance-tenant-{index}"
            )
            for index in range(1, 4)
        ]
        journal_entries = [
            JournalEntry.objects.create(
                assigned_object=tenant,
                created_by=self.user,
                comments=f"Journal for {tenant.name}",
            )
            for tenant in tenants
        ]

        self.add_permissions("tenancy.delete_tenant")
        response = self.client.delete(
            reverse("tenancy-api:tenant-list"),
            [{"id": tenant.pk} for tenant in tenants],
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

        tenant_archives = ArchivedDeletion.objects.filter(
            object_type__app_label="tenancy",
            object_type__model="tenant",
            object_id__in=[str(tenant.pk) for tenant in tenants],
        )
        self.assertEqual(tenant_archives.count(), 3)
        for tenant in tenants:
            archive = tenant_archives.get(object_id=str(tenant.pk))
            self.assertEqual(archive.data["name"], tenant.name)
            self.assertEqual(len(archive.journal_entries), 1)

        journal_archives = ArchivedDeletion.objects.filter(
            object_type__app_label="extras",
            object_type__model="journalentry",
            object_id__in=[str(entry.pk) for entry in journal_entries],
        )
        self.assertEqual(journal_archives.count(), 3)

    def test_delete_template_archives_template_object_but_not_unsupported_journal_rows(self):
        manufacturer = Manufacturer.objects.create(
            name="Template Coverage Manufacturer",
            slug="template-coverage-manufacturer",
        )
        device_type = DeviceType.objects.create(
            model="Template Coverage Device Type",
            slug="template-coverage-device-type",
            manufacturer=manufacturer,
        )
        template = ConsolePortTemplate.objects.create(device_type=device_type, name="Console0")
        journal_entry = JournalEntry.objects.create(
            assigned_object=template,
            created_by=self.user,
            comments="Unsupported template journal",
        )

        self.add_permissions("dcim.delete_consoleporttemplate")
        response = self.client.delete(
            reverse("dcim-api:consoleporttemplate-detail", kwargs={"pk": template.pk}),
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

        template_archive = ArchivedDeletion.objects.get(
            object_type__app_label="dcim",
            object_type__model="consoleporttemplate",
            object_id=str(template.pk),
        )
        self.assertEqual(template_archive.object_repr, str(template))
        self.assertEqual(template_archive.data["name"], template.name)
        self.assertEqual(len(template_archive.journal_entries), 1)
        self.assertEqual(template_archive.journal_entries[0]["id"], journal_entry.pk)
        self.assertEqual(
            template_archive.journal_entries[0]["comments"], "Unsupported template journal"
        )

        self.assertFalse(
            ArchivedDeletion.objects.filter(
                object_type__app_label="extras",
                object_type__model="journalentry",
                object_id=str(journal_entry.pk),
            ).exists()
        )

        journal_entry.refresh_from_db()
        self.assertEqual(journal_entry.assigned_object_type.model, "consoleporttemplate")
        self.assertEqual(journal_entry.assigned_object_id, template.pk)
        self.assertIsNone(journal_entry.assigned_object)

    def test_delete_non_journaling_circuits_rows_archive_parent_objects_but_not_attached_journals(
        self,
    ):
        cases = [
            (
                "circuittermination",
                lambda: CircuitTermination.objects.create(
                    circuit=Circuit.objects.create(
                        cid="REG-CIRCUIT-TERM",
                        provider=Provider.objects.create(
                            name="Regression Circuit Term Provider",
                            slug="regression-circuit-term-provider",
                        ),
                        type=CircuitType.objects.create(
                            name="Regression Circuit Term Type",
                            slug="regression-circuit-term-type",
                        ),
                    ),
                    term_side="A",
                    site=Site.objects.create(
                        name="Regression Circuit Term Site",
                        slug="regression-circuit-term-site",
                    ),
                ),
                "circuits.delete_circuittermination",
                "circuits-api:circuittermination-detail",
            ),
            (
                "circuitgroupassignment",
                lambda: CircuitGroupAssignment.objects.create(
                    circuit=Circuit.objects.create(
                        cid="REG-CIRCUIT-ASSIGN",
                        provider=Provider.objects.create(
                            name="Regression Circuit Assign Provider",
                            slug="regression-circuit-assign-provider",
                        ),
                        type=CircuitType.objects.create(
                            name="Regression Circuit Assign Type",
                            slug="regression-circuit-assign-type",
                        ),
                    ),
                    group=CircuitGroup.objects.create(
                        name="Regression Circuit Group",
                        slug="regression-circuit-group",
                    ),
                ),
                "circuits.delete_circuitgroupassignment",
                "circuits-api:circuitgroupassignment-detail",
            ),
        ]

        for model_name, create_instance, permission, detail_viewname in cases:
            with self.subTest(model=model_name):
                instance = create_instance()
                journal_entry = JournalEntry.objects.create(
                    assigned_object=instance,
                    created_by=self.user,
                    comments=f"Unsupported {model_name} journal",
                )

                self.add_permissions(permission)
                response = self.client.delete(
                    reverse(detail_viewname, kwargs={"pk": instance.pk}),
                    **self.header,
                )

                self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

                parent_archive = ArchivedDeletion.objects.get(
                    object_type__app_label="circuits",
                    object_type__model=model_name,
                    object_id=str(instance.pk),
                )
                self.assertEqual(parent_archive.object_repr, str(instance))
                self.assertEqual(len(parent_archive.journal_entries), 1)
                self.assertEqual(parent_archive.journal_entries[0]["id"], journal_entry.pk)
                self.assertEqual(
                    parent_archive.journal_entries[0]["comments"],
                    f"Unsupported {model_name} journal",
                )

                self.assertFalse(
                    ArchivedDeletion.objects.filter(
                        object_type__app_label="extras",
                        object_type__model="journalentry",
                        object_id=str(journal_entry.pk),
                    ).exists()
                )

                journal_entry.refresh_from_db()
                self.assertEqual(journal_entry.assigned_object_type.model, model_name)
                self.assertEqual(journal_entry.assigned_object_id, instance.pk)
                self.assertIsNone(journal_entry.assigned_object)


class RepresentativeDomainDeleteCoverageTest(APITestCase):
    def test_live_api_delete_archives_representative_models_across_domains(self):
        for target in REPRESENTATIVE_DELETE_TARGETS:
            self.add_permissions(target.delete_permission)

        for index, target in enumerate(REPRESENTATIVE_DELETE_TARGETS, start=1):
            with self.subTest(domain=target.domain, model=target.label):
                instance = target.create_instance(index)
                journal_entry = None
                if target.expects_cascaded_journal_archive:
                    journal_entry = create_journal_entry(
                        instance=instance,
                        user=self.user,
                        comments=f"Journal for {target.domain}.{instance._meta.model_name}",
                    )

                response = self.client.delete(
                    reverse(target.detail_viewname, kwargs={"pk": instance.pk}),
                    **self.header,
                )

                self.assertHttpStatus(response, status.HTTP_204_NO_CONTENT)

                archived_object = ArchivedDeletion.objects.get(
                    object_type__app_label=instance._meta.app_label,
                    object_type__model=instance._meta.model_name,
                    object_id=str(instance.pk),
                )
                self.assertEqual(archived_object.username, self.user.username)
                self.assertEqual(archived_object.object_repr, target.expected_object_repr(instance))
                if "name" in archived_object.data:
                    self.assertEqual(archived_object.data["name"], instance.name)
                    if target.expects_prechange_snapshot:
                        self.assertEqual(
                            archived_object.snapshots["prechange"]["name"], instance.name
                        )
                elif "ssid" in archived_object.data:
                    self.assertEqual(archived_object.data["ssid"], instance.ssid)
                    if target.expects_prechange_snapshot:
                        self.assertEqual(
                            archived_object.snapshots["prechange"]["ssid"], instance.ssid
                        )

                if journal_entry is not None:
                    self.assertEqual(len(archived_object.journal_entries), 1)
                    self.assertEqual(archived_object.journal_entries[0]["id"], journal_entry.pk)
                    self.assertEqual(
                        archived_object.journal_entries[0]["comments"],
                        f"Journal for {target.domain}.{instance._meta.model_name}",
                    )

                    archived_journal = ArchivedDeletion.objects.get(
                        object_type__app_label="extras",
                        object_type__model="journalentry",
                        object_id=str(journal_entry.pk),
                    )
                    self.assertEqual(
                        archived_journal.data["comments"],
                        f"Journal for {target.domain}.{instance._meta.model_name}",
                    )
                    self.assertEqual(archived_journal.username, self.user.username)
                else:
                    self.assertEqual(archived_object.journal_entries, [])
