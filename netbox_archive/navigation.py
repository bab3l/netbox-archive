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
)
