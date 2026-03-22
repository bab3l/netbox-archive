from typing import Any

class NetBoxRouter:
    urls: list[object]

    def __init__(self) -> None: ...
    def register(
        self,
        prefix: str,
        viewset: type[Any],
        basename: str | None = ...,
    ) -> None: ...
