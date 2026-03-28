from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time
from typing import Any
from uuid import UUID

from django.utils.functional import Promise

ARCHIVE_SCHEMA_VERSION = 1
ARCHIVE_HASH_ALGORITHM = "sha256"


def normalize_for_integrity(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float | str):
        return value

    if isinstance(value, Promise):
        return str(value)

    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, datetime | date | time):
        return value.isoformat()

    if isinstance(value, dict):
        return {str(key): normalize_for_integrity(item) for key, item in value.items()}

    if isinstance(value, list | tuple | set):
        return [normalize_for_integrity(item) for item in value]

    return str(value)


def canonicalize_integrity_payload(payload: dict[str, Any]) -> str:
    normalized = normalize_for_integrity(payload)
    return json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def calculate_archived_deletion_hash(payload: dict[str, Any]) -> str:
    canonical_payload = canonicalize_integrity_payload(payload)
    return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
