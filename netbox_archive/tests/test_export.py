from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.utils import timezone

from dcim.models import Site
from netbox_archive.export import _calculate_package_hash
from netbox_archive.export import _hash_file
from netbox_archive.export import export_archived_deletions_package
from netbox_archive.export import export_archived_deletions_zip
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchivedDeletionDisposal
from netbox_archive.models import ArchivedDeletionLegalHoldAction
from utilities.testing import APITestCase


class ArchivedDeletionExportTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_export_archived_deletions_writes_manifest_and_payload_files(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="export-site",
            object_repr="Export Site",
            username="auditor",
            actor_display_name="Audit Reviewer",
            request_path="/api/dcim/sites/export-site/",
            request_method="DELETE",
            source_ip="198.51.100.40",
            event_occurred_at=timezone.now(),
            event_occurred_at_status=ArchivedDeletion.ProvenanceAvailability.PRESENT,
            change_reference="CHG-9876",
            data={"name": "Export Site"},
            snapshots={"prechange": {"name": "Export Site"}},
            journal_entries=[],
            legal_hold=True,
            legal_hold_reason="case open",
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=timezone.now(),
            archived_deletion_pk=archived_deletion.pk,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="disposed-export-site",
            object_repr="Disposed Export Site",
            disposal_approved_at=timezone.now(),
            disposal_approved_by="compliance",
            disposed_by="archive-ops",
            disposal_reason="retention expired",
            record_hash="exporthash123",
        )
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="failed-export-site",
            failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED,
            failure_message="boom",
        )
        ArchivedDeletionLegalHoldAction.objects.create(
            archived_deletion_pk=archived_deletion.pk,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id=archived_deletion.object_id,
            object_repr=archived_deletion.object_repr,
            action=ArchivedDeletionLegalHoldAction.Action.APPLIED,
            actor="compliance-reviewer",
            reason="case open",
            legal_hold=True,
        )

        with TemporaryDirectory() as export_dir:
            call_command("export_archived_deletions", "--output-dir", export_dir)

            manifest_path = f"{export_dir}/manifest.json"
            with open(manifest_path, encoding="utf-8") as manifest_file:
                manifest = json.load(manifest_file)

            self.assertEqual(manifest["export_schema_version"], 1)
            self.assertEqual(manifest["record_count"], 4)
            self.assertIn("archived_deletions.json", manifest["files"])
            self.assertIn("archived_deletions_summary.csv", manifest["files"])
            for filename, metadata in manifest["files"].items():
                self.assertEqual(
                    metadata["sha256"], _hash_file(type(self)._build_path(export_dir, filename))
                )
            self.assertEqual(
                manifest["individual_record_hashes"]["archived_deletions"][0]["record_hash"],
                archived_deletion.record_hash,
            )
            expected_package_hash = _calculate_package_hash(
                generated_at=timezone.datetime.fromisoformat(manifest["generated_at"]),
                filters=manifest["filters"],
                file_hashes={
                    filename: file_metadata["sha256"]
                    for filename, file_metadata in manifest["files"].items()
                },
            )
            self.assertEqual(manifest["overall_package_hash"], expected_package_hash)

            with open(f"{export_dir}/archived_deletions.json", encoding="utf-8") as export_file:
                archived_payload = json.load(export_file)
            self.assertEqual(archived_payload[0]["object_id"], "export-site")
            self.assertEqual(archived_payload[0]["record_hash"], archived_deletion.record_hash)
            self.assertEqual(archived_payload[0]["actor_display_name"], "Audit Reviewer")
            self.assertEqual(archived_payload[0]["request_method"], "DELETE")
            self.assertEqual(archived_payload[0]["change_reference"], "CHG-9876")

            with open(
                f"{export_dir}/archive_capture_failures.json", encoding="utf-8"
            ) as export_file:
                capture_failures_payload = json.load(export_file)
            self.assertEqual(
                capture_failures_payload[0]["failure_reason"], "archive_persist_failed"
            )

            with open(
                f"{export_dir}/archived_deletion_legal_hold_actions.json", encoding="utf-8"
            ) as export_file:
                legal_hold_payload = json.load(export_file)
            self.assertEqual(legal_hold_payload[0]["action"], "applied")
            self.assertEqual(legal_hold_payload[0]["actor"], "compliance-reviewer")

            with open(
                f"{export_dir}/archived_deletions_summary.csv", newline="", encoding="utf-8"
            ) as summary_file:
                rows = list(csv.DictReader(summary_file))
            self.assertTrue(any(row["scope"] == "archived_deletions" for row in rows))
            self.assertTrue(any(row["scope"] == "disposals" for row in rows))

    def test_export_archived_deletions_respects_days_filter(self):
        ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=10),
            object_type=self.site_type,
            object_id="old-export-site",
            object_repr="Old Export Site",
            username="auditor",
            data={"name": "Old Export Site"},
            snapshots={"prechange": {"name": "Old Export Site"}},
            journal_entries=[],
        )
        recent_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(hours=12),
            object_type=self.site_type,
            object_id="recent-export-site",
            object_repr="Recent Export Site",
            username="auditor",
            data={"name": "Recent Export Site"},
            snapshots={"prechange": {"name": "Recent Export Site"}},
            journal_entries=[],
        )

        with TemporaryDirectory() as export_dir:
            call_command("export_archived_deletions", "--output-dir", export_dir, "--days", "1")

            with open(f"{export_dir}/archived_deletions.json", encoding="utf-8") as export_file:
                archived_payload = json.load(export_file)

        self.assertEqual(len(archived_payload), 1)
        self.assertEqual(archived_payload[0]["object_id"], recent_archive.object_id)

    def test_export_archived_deletions_days_filter_applies_to_disposals_and_hold_actions(self):
        recent_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(hours=12),
            object_type=self.site_type,
            object_id="recent-filter-site",
            object_repr="Recent Filter Site",
            username="auditor",
            data={"name": "Recent Filter Site"},
            snapshots={"prechange": {"name": "Recent Filter Site"}},
            journal_entries=[],
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=timezone.now() - timedelta(days=3),
            archived_deletion_pk=9991,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="old-disposal",
            object_repr="Old Disposal",
            disposal_approved_at=timezone.now() - timedelta(days=3),
            disposal_approved_by="compliance",
            disposed_by="archive-ops",
            disposal_reason="retention expired",
            record_hash="old-disposal-hash",
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=timezone.now() - timedelta(hours=6),
            archived_deletion_pk=recent_archive.pk,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="recent-disposal",
            object_repr="Recent Disposal",
            disposal_approved_at=timezone.now() - timedelta(hours=6),
            disposal_approved_by="compliance",
            disposed_by="archive-ops",
            disposal_reason="retention expired",
            record_hash="recent-disposal-hash",
        )
        ArchivedDeletionLegalHoldAction.objects.create(
            occurred_at=timezone.now() - timedelta(days=5),
            archived_deletion_pk=9992,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="old-hold",
            object_repr="Old Hold",
            action=ArchivedDeletionLegalHoldAction.Action.APPLIED,
            actor="compliance-reviewer",
            reason="old hold",
            legal_hold=True,
        )
        ArchivedDeletionLegalHoldAction.objects.create(
            occurred_at=timezone.now() - timedelta(hours=3),
            archived_deletion_pk=recent_archive.pk,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id=recent_archive.object_id,
            object_repr=recent_archive.object_repr,
            action=ArchivedDeletionLegalHoldAction.Action.APPLIED,
            actor="compliance-reviewer",
            reason="recent hold",
            legal_hold=True,
        )

        with TemporaryDirectory() as export_dir:
            call_command("export_archived_deletions", "--output-dir", export_dir, "--days", "1")

            with open(
                f"{export_dir}/archived_deletions_disposals.json", encoding="utf-8"
            ) as export_file:
                disposals_payload = json.load(export_file)
            with open(
                f"{export_dir}/archived_deletion_legal_hold_actions.json", encoding="utf-8"
            ) as export_file:
                legal_hold_payload = json.load(export_file)

        self.assertEqual(len(disposals_payload), 1)
        self.assertEqual(disposals_payload[0]["object_id"], "recent-disposal")
        self.assertEqual(len(legal_hold_payload), 1)
        self.assertEqual(legal_hold_payload[0]["reason"], "recent hold")

    def test_export_archived_deletions_package_raises_when_output_dir_is_existing_file(self):
        with NamedTemporaryFile(delete=False) as tmp:
            file_path = tmp.name
        try:
            with self.assertRaises(FileExistsError):
                export_archived_deletions_package(output_dir=file_path)
        finally:
            Path(file_path).unlink(missing_ok=True)

    def test_export_archived_deletions_package_filters_by_record_pks(self):
        ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="scope-a",
            object_repr="Scope A",
            username="u",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
        )
        keep = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="scope-keep",
            object_repr="Scope Keep",
            username="u",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
        )
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="unrelated-failure",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="x",
        )
        with TemporaryDirectory() as export_dir:
            export_archived_deletions_package(output_dir=export_dir, record_pks=[keep.pk])
            with open(f"{export_dir}/archived_deletions.json", encoding="utf-8") as export_file:
                archived_payload = json.load(export_file)
            with open(
                f"{export_dir}/archive_capture_failures.json", encoding="utf-8"
            ) as export_file:
                capture_payload = json.load(export_file)
            with open(f"{export_dir}/manifest.json", encoding="utf-8") as export_file:
                manifest = json.load(export_file)
        self.assertEqual(len(archived_payload), 1)
        self.assertEqual(archived_payload[0]["object_id"], "scope-keep")
        self.assertEqual(capture_payload, [])
        self.assertEqual(manifest["filters"]["record_pks"], [keep.pk])

    def test_export_archived_deletions_zip_contains_expected_files(self):
        ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="zip-site",
            object_repr="Zip Site",
            username="u",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
        )
        z = export_archived_deletions_zip()
        with zipfile.ZipFile(io.BytesIO(z.data)) as zf:
            names = set(zf.namelist())
        self.assertTrue(names.issuperset({"manifest.json", "archived_deletions.json"}))
        self.assertTrue(z.filename.endswith(".zip"))

    @staticmethod
    def _build_path(export_dir: str, filename: str):
        return Path(export_dir) / filename
