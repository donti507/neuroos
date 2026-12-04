"""NeuroVault immutable artifact versioning & NeuroReview internal review workflows (Tracks I & K)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class ScientificStatus(str, Enum):
    DRAFT = "draft"
    EXPLORATORY = "exploratory"
    COMPUTATIONALLY_VERIFIED = "computationally_verified"
    SUBMITTED_FOR_REVIEW = "submitted_for_review"
    INTERNALLY_REVIEWED = "internally_reviewed"
    INDEPENDENTLY_REPRODUCED = "independently_reproduced"
    EXPERIMENTALLY_VALIDATED = "experimentally_validated"


class ArtifactVault:
    """Immutable content-addressed scientific artifact vault with SHA-256 lineage & backup."""

    def __init__(self, vault_dir: str | Path) -> None:
        self.vault_dir = Path(vault_dir)
        self.blobs_dir = self.vault_dir / "blobs"
        self.blobs_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.vault_dir / "vault.db"
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS vault_artifacts (
                    artifact_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    org_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    parent_artifact_id TEXT,
                    metadata_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    PRIMARY KEY (artifact_id, version)
                );
                """
            )

    def store_artifact(
        self,
        *,
        artifact_id: str | None = None,
        org_id: str,
        project_id: str,
        kind: str,
        content_bytes: bytes,
        parent_artifact_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        aid = artifact_id or str(uuid.uuid4())
        sha = hashlib.sha256(content_bytes).hexdigest()
        blob_path = self.blobs_dir / sha
        if not blob_path.exists():
            blob_path.write_bytes(content_bytes)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM vault_artifacts WHERE artifact_id = ?", (aid,)).fetchone()
            ver = int(row[0]) + 1
            conn.execute(
                """
                INSERT INTO vault_artifacts (artifact_id, version, org_id, project_id, kind, sha256, parent_artifact_id, metadata_json, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (aid, ver, org_id, project_id, kind, sha, parent_artifact_id, json.dumps(metadata or {}), now),
            )
            conn.commit()
        return {"artifact_id": aid, "version": ver, "org_id": org_id, "project_id": project_id, "kind": kind, "sha256": sha}

    def get_artifact(self, artifact_id: str, version: int | None = None, *, caller_org_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            if version is None:
                row = conn.execute(
                    "SELECT * FROM vault_artifacts WHERE artifact_id = ? ORDER BY version DESC LIMIT 1",
                    (artifact_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM vault_artifacts WHERE artifact_id = ? AND version = ?",
                    (artifact_id, version),
                ).fetchone()
            if row is None:
                raise KeyError(f"Artifact {artifact_id!r} not found.")
            if row["org_id"] != caller_org_id:
                raise PermissionError(f"Cross-organization artifact access denied ({row['org_id']} != {caller_org_id}).")
            d = dict(row)
            d["metadata"] = json.loads(d.pop("metadata_json"))
            return d

    def verify_integrity(self, artifact_id: str, version: int, *, caller_org_id: str) -> dict[str, Any]:
        art = self.get_artifact(artifact_id, version, caller_org_id=caller_org_id)
        blob = self.blobs_dir / art["sha256"]
        actual = hashlib.sha256(blob.read_bytes()).hexdigest() if blob.exists() else ""
        return {"artifact_id": artifact_id, "version": version, "valid": actual == art["sha256"], "sha256": actual}

    def export_backup_bundle(self, *, org_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM vault_artifacts WHERE org_id = ?", (org_id,)).fetchall()
            records = []
            for r in rows:
                d = dict(r)
                blob = self.blobs_dir / d["sha256"]
                d["content_utf8"] = blob.read_text(encoding="utf-8", errors="replace") if blob.exists() else ""
                records.append(d)
            return {"org_id": org_id, "n_records": len(records), "records": records}


class ScientificReviewManager:
    """Structured internal scientific review workflow with strict anti-promotion guards."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS reviews (
                    review_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    experiment_id TEXT NOT NULL,
                    submitter TEXT NOT NULL,
                    reviewer TEXT,
                    scientific_status TEXT NOT NULL,
                    comments_json TEXT NOT NULL DEFAULT '[]',
                    provenance_ok INTEGER NOT NULL DEFAULT 1,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL
                );
                """
            )

    def submit_for_review(self, *, project_id: str, experiment_id: str, submitter: str) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reviews (review_id, project_id, experiment_id, submitter, scientific_status, created_at_utc, updated_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (rid, project_id, experiment_id, submitter, ScientificStatus.SUBMITTED_FOR_REVIEW.value, now, now),
            )
            conn.commit()
        return self.get_review(rid)

    def record_decision(
        self,
        review_id: str,
        *,
        reviewer: str,
        target_status: ScientificStatus,
        comment: str,
    ) -> dict[str, Any]:
        if target_status == ScientificStatus.EXPERIMENTALLY_VALIDATED:
            raise PermissionError(
                "Internal review or automated tests CANNOT promote results to 'experimentally_validated'. "
                "Requires independent biological experiment evidence."
            )
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM reviews WHERE review_id = ?", (review_id,)).fetchone()
            if row is None:
                raise KeyError(f"Review {review_id!r} not found.")
            comments = json.loads(row["comments_json"])
            comments.append({"reviewer": reviewer, "status": target_status.value, "comment": comment, "timestamp_utc": now})
            conn.execute(
                "UPDATE reviews SET reviewer = ?, scientific_status = ?, comments_json = ?, updated_at_utc = ? WHERE review_id = ?",
                (reviewer, target_status.value, json.dumps(comments), now, review_id),
            )
            conn.commit()
        return self.get_review(review_id)

    def get_review(self, review_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM reviews WHERE review_id = ?", (review_id,)).fetchone()
            if row is None:
                raise KeyError(f"Review {review_id!r} not found.")
            d = dict(row)
            d["comments"] = json.loads(d.pop("comments_json"))
            return d
