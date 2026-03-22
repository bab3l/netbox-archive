class NetBoxReadOnlyModelViewSet:
    queryset: object | None
    serializer_class: type[object] | None
