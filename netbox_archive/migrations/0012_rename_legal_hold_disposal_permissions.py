# NetBox permission codenames must parse as <action>_<model> (see utilities.permissions.resolve_permission).

from django.db import migrations


def rename_auth_permissions_forward(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    for old_c, new_c in (
        ("manage_archiveddeletion_legal_hold", "manage_legal_hold_archiveddeletion"),
        ("approve_archiveddeletion_disposal", "approve_disposal_archiveddeletion"),
    ):
        Permission.objects.filter(
            content_type__app_label="netbox_archive",
            content_type__model="archiveddeletion",
            codename=old_c,
        ).update(codename=new_c)


def rename_auth_permissions_reverse(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    for old_c, new_c in (
        ("manage_legal_hold_archiveddeletion", "manage_archiveddeletion_legal_hold"),
        ("approve_disposal_archiveddeletion", "approve_archiveddeletion_disposal"),
    ):
        Permission.objects.filter(
            content_type__app_label="netbox_archive",
            content_type__model="archiveddeletion",
            codename=old_c,
        ).update(codename=new_c)


def fix_object_permission_actions_forward(apps, schema_editor):
    try:
        ObjectPermission = apps.get_model("users", "ObjectPermission")
    except LookupError:
        return
    action_map = {
        "manage_archiveddeletion_legal_hold": "manage_legal_hold",
        "approve_archiveddeletion_disposal": "approve_disposal",
    }
    for op in ObjectPermission.objects.iterator():
        actions = list(op.actions or [])
        new_actions = []
        changed = False
        for a in actions:
            if a in action_map:
                new_actions.append(action_map[a])
                changed = True
            else:
                new_actions.append(a)
        if changed:
            op.actions = new_actions
            op.save(update_fields=["actions"])


def fix_object_permission_actions_reverse(apps, schema_editor):
    try:
        ObjectPermission = apps.get_model("users", "ObjectPermission")
    except LookupError:
        return
    action_map = {
        "manage_legal_hold": "manage_archiveddeletion_legal_hold",
        "approve_disposal": "approve_archiveddeletion_disposal",
    }
    for op in ObjectPermission.objects.iterator():
        actions = list(op.actions or [])
        new_actions = []
        changed = False
        for a in actions:
            if a in action_map:
                new_actions.append(action_map[a])
                changed = True
            else:
                new_actions.append(a)
        if changed:
            op.actions = new_actions
            op.save(update_fields=["actions"])


class Migration(migrations.Migration):
    dependencies = [
        ("netbox_archive", "0011_archivereconciliationrun"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="archiveddeletion",
            options={
                "ordering": ("-deleted_at", "-pk"),
                "permissions": (
                    ("verify_archiveddeletion", "Can verify archived deletion integrity"),
                    ("export_archiveddeletion", "Can export archived deletion evidence"),
                    (
                        "manage_legal_hold_archiveddeletion",
                        "Can manage archived deletion legal holds",
                    ),
                    ("approve_disposal_archiveddeletion", "Can approve archived deletion disposal"),
                ),
            },
        ),
        migrations.RunPython(rename_auth_permissions_forward, rename_auth_permissions_reverse),
        migrations.RunPython(
            fix_object_permission_actions_forward, fix_object_permission_actions_reverse
        ),
    ]
