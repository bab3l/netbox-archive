from typing import Any

from django.db import models

class ContentTypeField:
    def __init__(
        self,
        *,
        queryset: models.Manager[Any] | models.QuerySet[Any, Any],
        **kwargs: Any,
    ) -> None: ...
