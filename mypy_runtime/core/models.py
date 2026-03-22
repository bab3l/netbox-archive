from django.contrib.contenttypes.models import ContentType


class ObjectType(ContentType):
    class Meta:
        proxy = True
