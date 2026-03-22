from typing import Any

class Column:
    def __init__(
        self,
        *,
        verbose_name: object = ...,
        linkify: object = ...,
        **kwargs: Any,
    ) -> None: ...

class DateTimeColumn(Column): ...

class Table:
    class Meta: ...
