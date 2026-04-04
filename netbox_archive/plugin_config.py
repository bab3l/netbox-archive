"""Read ``netbox_archive`` keys from ``PLUGINS_CONFIG``."""

from __future__ import annotations

from typing import Any

from django.conf import settings


def _netbox_archive_config() -> dict[str, Any]:
    raw = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    return raw if isinstance(raw, dict) else {}


def is_archive_delete_events_enabled() -> bool:
    """When false, delete events are not archived, observed, or recorded as capture failures."""
    return bool(_netbox_archive_config().get("archive_delete_events", True))


def is_archive_journal_entries_enabled() -> bool:
    """When false, archived rows store an empty ``journal_entries`` list."""
    return bool(_netbox_archive_config().get("archive_journal_entries", True))


def is_strict_provenance_verification_enabled() -> bool:
    """
    When true, ``verify_archive_health`` / ``verify_archived_deletions`` treat literal
    ``unavailable`` provenance sentinels as governance findings (see verification module).
    """
    return bool(_netbox_archive_config().get("strict_provenance_verification", False))
