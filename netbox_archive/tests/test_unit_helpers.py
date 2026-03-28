from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from django.utils.translation import gettext_lazy

from netbox_archive.integrity import calculate_archived_deletion_hash, normalize_for_integrity
from netbox_archive.services import make_json_safe
from netbox_archive.state import (
    cache_journal_entries,
    clear_journal_snapshot_cache,
    pop_cached_journal_entries,
)
from utilities.testing import APITestCase


class JournalSnapshotCacheTest(APITestCase):
    def tearDown(self):
        clear_journal_snapshot_cache()
        super().tearDown()

    def test_cache_round_trip_and_pop_removes_entry(self):
        cache_journal_entries(
            app_label="dcim",
            model="site",
            object_id=42,
            journal_entries=[{"id": 1, "comments": "note"}],
        )
        popped = pop_cached_journal_entries(app_label="dcim", model="site", object_id=42)
        self.assertEqual(popped, [{"id": 1, "comments": "note"}])
        self.assertIsNone(
            pop_cached_journal_entries(app_label="dcim", model="site", object_id=42),
        )

    def test_clear_journal_snapshot_cache_empties_store(self):
        cache_journal_entries(
            app_label="ipam",
            model="prefix",
            object_id="10",
            journal_entries=[],
        )
        clear_journal_snapshot_cache()
        self.assertIsNone(
            pop_cached_journal_entries(app_label="ipam", model="prefix", object_id="10"),
        )


class MakeJsonSafeTest(APITestCase):
    def test_primitives_uuid_datetime_dict_and_list(self):
        uid = UUID("550e8400-e29b-41d4-a716-446655440000")
        when = datetime(2024, 6, 1, 12, 0, tzinfo=UTC)
        payload = {
            "id": uid,
            "when": when,
            "nested": {"ok": True},
            "items": [1, "a"],
        }
        out = make_json_safe(payload)
        self.assertEqual(out["id"], str(uid))
        self.assertEqual(out["when"], when.isoformat())
        self.assertEqual(out["nested"]["ok"], True)
        self.assertEqual(out["items"], [1, "a"])

    def test_lazy_translatable_string_coerces_to_str(self):
        out = make_json_safe(gettext_lazy("archived"))
        self.assertEqual(out, "archived")


class NormalizeForIntegrityTest(APITestCase):
    def test_matches_make_json_safe_style_normalization(self):
        uid = UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")
        payload = {"u": uid, "n": {"x": 1}}
        self.assertEqual(
            normalize_for_integrity(payload),
            {"u": str(uid), "n": {"x": 1}},
        )

    def test_calculate_archived_deletion_hash_is_stable_for_equivalent_payloads(self):
        a = {"k": "v", "n": 1}
        b = {"n": 1, "k": "v"}
        self.assertEqual(
            calculate_archived_deletion_hash(a),
            calculate_archived_deletion_hash(b),
        )
