from core.models import DataSource

from netbox_archive.tests.helpers import DeleteTarget, create_factory, indexed_text


CORE_DELETE_TARGETS = (
    DeleteTarget(
        domain="core",
        label="DataSource",
        delete_permission="core.delete_datasource",
        detail_viewname="core-api:datasource-detail",
        create_instance=create_factory(
            DataSource,
            name=indexed_text("Coverage Data Source"),
            type="local",
            source_url=lambda index: f"file:///tmp/coverage-data-source-{index}",
        ),
    ),
)
