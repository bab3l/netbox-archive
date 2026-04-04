from netbox.plugins import PluginMenuButton, PluginMenuItem


menu_items = (
    PluginMenuItem(
        link="plugins:netbox_archive:compliance_dashboard",
        link_text="Compliance dashboard",
        buttons=(
            PluginMenuButton(
                link="plugins:netbox_archive:compliance_dashboard",
                title="Compliance dashboard",
                icon_class="mdi mdi-shield-check",
            ),
        ),
    ),
    PluginMenuItem(
        link="plugins:netbox_archive:reconciliation_summary",
        link_text="Reconciliation summary",
        buttons=(
            PluginMenuButton(
                link="plugins:netbox_archive:reconciliation_summary",
                title="Reconciliation summary",
                icon_class="mdi mdi-compare",
            ),
        ),
    ),
    PluginMenuItem(
        link="plugins:netbox_archive:archiveddeletion_list",
        link_text="Archived deletions",
        buttons=(
            PluginMenuButton(
                link="plugins:netbox_archive:archiveddeletion_list",
                title="Archived deletions",
                icon_class="mdi mdi-history",
            ),
        ),
    ),
    PluginMenuItem(
        link="plugins:netbox_archive:archivecapturefailure_list",
        link_text="Capture failure log",
        permissions=("netbox_archive.view_log_archivecapturefailure",),
        buttons=(
            PluginMenuButton(
                link="plugins:netbox_archive:archivecapturefailure_list",
                title="Capture failure log",
                icon_class="mdi mdi-alert-circle-outline",
                permissions=("netbox_archive.view_log_archivecapturefailure",),
            ),
        ),
    ),
)
