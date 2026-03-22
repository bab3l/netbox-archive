from django.views.generic import View

class ObjectListView(View):
    queryset: object | None
    table: type[object] | None
    template_name: str | None

class ObjectView(View):
    queryset: object | None
