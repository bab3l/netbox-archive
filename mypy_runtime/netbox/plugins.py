from __future__ import annotations

from dataclasses import dataclass

from django.apps import AppConfig


class PluginConfig(AppConfig):
    min_version = ""
    max_version = ""
    base_url = ""
    default_settings: dict[str, object] = {}
    events_pipeline: list[str] = []


@dataclass(frozen=True)
class PluginMenuButton:
    link: str
    title: str
    icon_class: str


@dataclass(frozen=True)
class PluginMenuItem:
    link: str
    link_text: str
    buttons: tuple[PluginMenuButton, ...] = ()
