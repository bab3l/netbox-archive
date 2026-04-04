from typing import Any

class ActionsColumn:
    def __init__(self, *, actions: tuple[Any, ...] = ..., **kwargs: Any) -> None: ...

class BooleanColumn:
    def __init__(
        self, *, verbose_name: object = ..., accessor: str = ..., **kwargs: Any
    ) -> None: ...
