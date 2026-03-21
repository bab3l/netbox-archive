from typing import Callable

from django.core.files.base import ContentFile

from core.models import ObjectType
from dcim.models import Site
from extras.models import (
    ConfigContext,
    ConfigTemplate,
    CustomField,
    CustomFieldChoiceSet,
    CustomLink,
    EventRule,
    ExportTemplate,
    ImageAttachment,
    JournalEntry,
    NotificationGroup,
    SavedFilter,
    Script,
    ScriptModule,
    Tag,
    Webhook,
)

from netbox_archive.tests.helpers import (
    DeleteTarget,
    ONE_PIXEL_PNG,
    create_factory,
    indexed_text,
    named_factory,
    named_slug_factory,
    user_factory,
)


def custom_field_factory() -> Callable[[int], object]:
    def factory(index: int):
        custom_field = CustomField.objects.create(
            name=f"coverage_text_field_{index}",
            label=f"Coverage Text Field {index}",
            type="text",
        )
        custom_field.object_types.set([ObjectType.objects.get_for_model(Site)])
        return custom_field

    return factory


def image_attachment_factory() -> Callable[[int], object]:
    def factory(index: int):
        site = named_slug_factory(
            Site,
            name_prefix="Coverage Image Site",
            slug_prefix="coverage-image-site",
        )(index)
        return ImageAttachment.objects.create(
            object_type=ObjectType.objects.get_for_model(Site),
            object_id=site.pk,
            image=ContentFile(ONE_PIXEL_PNG, name=f"coverage-image-{index}.png"),
            name=f"Coverage Image {index}",
        )

    return factory


EXTRAS_DELETE_TARGETS = (
    DeleteTarget(
        domain="extras",
        label="ConfigContext",
        delete_permission="extras.delete_configcontext",
        detail_viewname="extras-api:configcontext-detail",
        create_instance=create_factory(
            ConfigContext,
            name=indexed_text("Coverage Config Context"),
            weight=lambda index: 1000 + index,
            data=lambda index: {"test": f"value-{index}"},
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="CustomField",
        delete_permission="extras.delete_customfield",
        detail_viewname="extras-api:customfield-detail",
        create_instance=custom_field_factory(),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="CustomFieldChoiceSet",
        delete_permission="extras.delete_customfieldchoiceset",
        detail_viewname="extras-api:customfieldchoiceset-detail",
        create_instance=create_factory(
            CustomFieldChoiceSet,
            name=indexed_text("Coverage Choice Set"),
            extra_choices=["alpha", "beta"],
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="CustomLink",
        delete_permission="extras.delete_customlink",
        detail_viewname="extras-api:customlink-detail",
        create_instance=create_factory(
            CustomLink,
            name=indexed_text("Coverage Custom Link"),
            link_text="Open",
            link_url="https://example.com",
            weight=lambda index: 1000 + index,
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="EventRule",
        delete_permission="extras.delete_eventrule",
        detail_viewname="extras-api:eventrule-detail",
        create_instance=create_factory(
            EventRule,
            name=indexed_text("Coverage Event Rule"),
            event_types=["object_deleted"],
            action_type="webhook",
            action_object=create_factory(
                Webhook,
                name=indexed_text("Coverage Event Rule Webhook"),
                payload_url="https://example.com/event-rule-hook",
                http_method="POST",
            ),
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="ExportTemplate",
        delete_permission="extras.delete_exporttemplate",
        detail_viewname="extras-api:exporttemplate-detail",
        create_instance=create_factory(
            ExportTemplate,
            name=indexed_text("Coverage Export Template"),
            template_code="{{ obj }}",
            mime_type="text/plain",
            file_extension="txt",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="NotificationGroup",
        delete_permission="extras.delete_notificationgroup",
        detail_viewname="extras-api:notificationgroup-detail",
        create_instance=named_factory(
            NotificationGroup,
            prefix="Coverage Notification Group",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="JournalEntry",
        delete_permission="extras.delete_journalentry",
        detail_viewname="extras-api:journalentry-detail",
        create_instance=create_factory(
            JournalEntry,
            assigned_object=named_slug_factory(
                Site,
                name_prefix="Coverage Journal Site",
                slug_prefix="coverage-journal-site",
            ),
            created_by=user_factory(username_prefix="coverage-journal-user"),
            comments=indexed_text("Coverage Journal Entry"),
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="ImageAttachment",
        delete_permission="extras.delete_imageattachment",
        detail_viewname="extras-api:imageattachment-detail",
        create_instance=image_attachment_factory(),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="SavedFilter",
        delete_permission="extras.delete_savedfilter",
        detail_viewname="extras-api:savedfilter-detail",
        create_instance=named_slug_factory(
            SavedFilter,
            name_prefix="Coverage Saved Filter",
            slug_prefix="coverage-saved-filter",
            parameters=lambda index: {"q": f"coverage-{index}"},
            weight=lambda index: 1000 + index,
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="Script",
        delete_permission="extras.delete_script",
        detail_viewname="extras-api:script-detail",
        create_instance=create_factory(
            Script,
            name=indexed_text("Coverage Script"),
            module=create_factory(
                ScriptModule,
                file_root="/tmp",
                file_path=lambda index: f"/tmp/coverage-script-{index}.py",
            ),
        ),
        expects_cascaded_journal_archive=False,
        expected_object_repr=lambda instance: f"{instance.name} ({instance.module})",
        expects_prechange_snapshot=False,
    ),
    DeleteTarget(
        domain="extras",
        label="Tag",
        delete_permission="extras.delete_tag",
        detail_viewname="extras-api:tag-detail",
        create_instance=named_slug_factory(
            Tag,
            name_prefix="Coverage Tag",
            slug_prefix="coverage-tag",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="Webhook",
        delete_permission="extras.delete_webhook",
        detail_viewname="extras-api:webhook-detail",
        create_instance=create_factory(
            Webhook,
            name=indexed_text("Coverage Webhook"),
            payload_url="https://example.com/hook",
            http_method="POST",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="extras",
        label="ConfigTemplate",
        delete_permission="extras.delete_configtemplate",
        detail_viewname="extras-api:configtemplate-detail",
        create_instance=create_factory(
            ConfigTemplate,
            name=indexed_text("Coverage Config Template"),
            template_code="value",
        ),
        expects_cascaded_journal_archive=False,
    ),
)
