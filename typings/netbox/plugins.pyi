from django.apps import AppConfig

class PluginConfig(AppConfig):
    min_version: str
    max_version: str
    base_url: str
    default_settings: dict[str, object]
    events_pipeline: list[str]

class PluginMenuButton:
    def __init__(
        self,
        *,
        link: str,
        title: str,
        icon_class: str,
        permissions: tuple[str, ...] | list[str] = ...,
    ) -> None: ...

class PluginMenuItem:
    def __init__(
        self,
        *,
        link: str,
        link_text: str,
        buttons: tuple[PluginMenuButton, ...] = ...,
        permissions: tuple[str, ...] | list[str] = ...,
    ) -> None: ...
