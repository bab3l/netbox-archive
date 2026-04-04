from typing import Any

from django.views.generic import View

class ObjectListView(View):
    queryset: Any
    table: type[Any] | None
    template_name: str | None
    filterset: type[Any] | None
    filterset_form: type[Any] | None

    def get_permitted_actions(self, user: Any, model: Any = None) -> list[str]: ...

class ObjectView(View):
    queryset: Any
    template_name: str | None

    def get_required_permission(self) -> str: ...
