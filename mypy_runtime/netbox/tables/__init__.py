import django_tables2 as tables


class NetBoxTable(tables.Table):
    class Meta:
        abstract = True
