from django.db import models

class NetBoxModel(models.Model):
    _netbox_private: bool
    clone_fields: tuple[str, ...]

    class Meta: ...
