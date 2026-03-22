from django.db import models


class NetBoxModel(models.Model):
    _netbox_private = False
    clone_fields: tuple[str, ...] = ()

    class Meta:
        abstract = True
