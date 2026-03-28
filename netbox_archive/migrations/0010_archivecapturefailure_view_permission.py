from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("netbox_archive", "0009_archiveddeletion_event_occurred_at_epoch_sentinel"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="archivecapturefailure",
            options={
                "ordering": ("-last_seen_at", "-pk"),
                "verbose_name": "archive capture failure",
                "verbose_name_plural": "archive capture failures",
                "permissions": (
                    (
                        "view_log_archivecapturefailure",
                        "Can view archive capture failure records",
                    ),
                ),
            },
        ),
    ]
