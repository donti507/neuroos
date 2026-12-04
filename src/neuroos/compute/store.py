"""Persistent transactional SQLite job queue, leases, checkpoints, and audit log (Phase 5J Track J/N)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

from neuroos.compute.models import (
    ALLOWED_COMPUTE_OPERATIONS,
    JobSpec,
    JobState,
    VALID_TRANSITIONS,
    utc_now_iso,
)
from neuroos.reproduce.manifest import _json_default


class PersistentComputeStore:
    """Durable SQLite-backed job queue with atomic state transitions, leases, checkpoints, and audit logs."""

    def __init__(self, store_dir: str | Path) -> None:
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir = self.store_dir / "artifacts"
        self.checkpoints_dir = self.store_dir / "checkpoints"
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoints_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.store_dir / "compute_jobs.db"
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
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS compute_jobs (
                    job_id TEXT PRIMARY KEY,
                    idempotency_key TEXT UNIQUE,
                    operation TEXT NOT NULL,
                    backend TEXT NOT NULL,
                    state TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    role TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    dataset_version TEXT NOT NULL,
                    depends_on_json TEXT NOT NULL,
                    spec_json TEXT NOT NULL,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    max_retries INTEGER NOT NULL DEFAULT 1,
                    worker_id TEXT,
                    lease_expires_utc TEXT,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    started_at_utc TEXT,
                    completed_at_utc TEXT,
                    runtime_s REAL,
                    result_json TEXT,
                    result_checksum TEXT,
                    error_json TEXT
                );
                CREATE TABLE IF NOT EXISTS job_audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workers (
                    worker_id TEXT PRIMARY KEY,
                    backend TEXT NOT NULL,
                    capabilities_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    last_heartbeat_utc TEXT NOT NULL,
                    active_jobs INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS job_checkpoints (
                    checkpoint_id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    payload_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS budget_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    cpu_hours REAL NOT NULL DEFAULT 0.0,
                    gpu_hours REAL NOT NULL DEFAULT 0.0,
                    wall_clock_s REAL NOT NULL DEFAULT 0.0,
                    peak_ram_mb REAL NOT NULL DEFAULT 0.0,
                    peak_vram_mb REAL NOT NULL DEFAULT 0.0,
                    failed INTEGER NOT NULL DEFAULT 0,
                    timestamp_utc TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_jobs_state ON compute_jobs(state, priority DESC);
                """
            )

    def create_job(self, spec: JobSpec, *, actor: str = "api") -> dict[str, Any]:
        """Validate operation allowlist, enforce idempotency, and persist CREATED -> VALIDATED -> QUEUED."""
        if spec.operation not in ALLOWED_COMPUTE_OPERATIONS:
            raise PermissionError(
                f"Operation {spec.operation!r} is not in ALLOWED_COMPUTE_OPERATIONS; arbitrary execution is blocked."
            )

        with self._lock, self._connect() as conn:
            if spec.idempotency_key:
                existing = conn.execute(
                    "SELECT * FROM compute_jobs WHERE idempotency_key = ?",
                    (spec.idempotency_key,),
                ).fetchone()
                if existing is not None:
                    return self._row_to_dict(existing, duplicate_prevented=True)

            job_id = str(uuid.uuid4())
            now = utc_now_iso()
            initial_state = (
                JobState.AWAITING_APPROVAL.value
                if (spec.requires_approval and not spec.approved)
                else JobState.QUEUED.value
            )
            conn.execute(
                """
                INSERT INTO compute_jobs (
                    job_id, idempotency_key, operation, backend, state, owner, role,
                    priority, dataset_version, depends_on_json, spec_json,
                    max_retries, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    spec.idempotency_key,
                    spec.operation,
                    spec.backend.value,
                    initial_state,
                    spec.owner,
                    spec.role,
                    spec.priority,
                    spec.dataset_version,
                    json.dumps(spec.depends_on),
                    spec.model_dump_json(),
                    spec.max_retries,
                    now,
                    now,
                ),
            )
            for frm, to, rsn in (
                (None, JobState.CREATED.value, "job_submitted"),
                (JobState.CREATED.value, JobState.VALIDATED.value, "schema_and_allowlist_ok"),
                (JobState.VALIDATED.value, initial_state, "queued_for_execution"),
            ):
                conn.execute(
                    "INSERT INTO job_audit_log (job_id, from_state, to_state, actor, reason, timestamp_utc) VALUES (?, ?, ?, ?, ?, ?)",
                    (job_id, frm, to, actor, rsn, now),
                )
            conn.commit()
            row = conn.execute("SELECT * FROM compute_jobs WHERE job_id = ?", (job_id,)).fetchone()
            return self._row_to_dict(row, duplicate_prevented=False)

    def transition_job(
        self,
        job_id: str,
        to_state: JobState,
        *,
        actor: str = "system",
        reason: str = "",
        worker_id: str | None = None,
        result: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        runtime_s: float | None = None,
        increment_retry: bool = False,
    ) -> dict[str, Any]:
        """Atomically validate and apply a lifecycle state transition."""
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM compute_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(f"Unknown job_id={job_id!r}")
            cur_state = JobState(row["state"])
            if to_state not in VALID_TRANSITIONS[cur_state]:
                raise ValueError(f"Invalid job transition {cur_state.value} -> {to_state.value} for job_id={job_id}")

            now = utc_now_iso()
            started_at = now if to_state == JobState.RUNNING and not row["started_at_utc"] else row["started_at_utc"]
            completed_at = now if to_state in {JobState.COMPLETED, JobState.CANCELLED, JobState.FAILED, JobState.RESOURCE_EXHAUSTED} else row["completed_at_utc"]
            retry_count = int(row["retry_count"]) + (1 if increment_retry else 0)

            res_json = row["result_json"]
            res_chk = row["result_checksum"]
            if result is not None:
                res_json = json.dumps(result, default=_json_default)
                res_chk = hashlib.sha256(res_json.encode("utf-8")).hexdigest()[:16]

            err_json = json.dumps(error, default=_json_default) if error is not None else row["error_json"]

            conn.execute(
                """
                UPDATE compute_jobs SET
                    state = ?, worker_id = COALESCE(?, worker_id), retry_count = ?,
                    updated_at_utc = ?, started_at_utc = ?, completed_at_utc = ?,
                    runtime_s = COALESCE(?, runtime_s), result_json = ?, result_checksum = ?, error_json = ?
                WHERE job_id = ?
                """,
                (
                    to_state.value,
                    worker_id,
                    retry_count,
                    now,
                    started_at,
                    completed_at,
                    runtime_s,
                    res_json,
                    res_chk,
                    err_json,
                    job_id,
                ),
            )
            conn.execute(
                "INSERT INTO job_audit_log (job_id, from_state, to_state, actor, reason, timestamp_utc) VALUES (?, ?, ?, ?, ?, ?)",
                (job_id, cur_state.value, to_state.value, actor, reason or to_state.value, now),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM compute_jobs WHERE job_id = ?", (job_id,)).fetchone()
            return self._row_to_dict(updated)

    def cancel_job(self, job_id: str, *, actor: str, role: str = "researcher") -> dict[str, Any]:
        """Enforce job ownership or admin role before cancelling."""
        job = self.get_job(job_id)
        if role != "admin" and job["owner"] != actor:
            raise PermissionError(f"Actor {actor!r} is not authorized to cancel job owned by {job['owner']!r}.")
        return self.transition_job(job_id, JobState.CANCELLED, actor=actor, reason="cancelled_by_user")

    def get_job(self, job_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM compute_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(f"Unknown job_id={job_id!r}")
            return self._row_to_dict(row)

    def list_jobs(self, *, state: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if state:
                rows = conn.execute(
                    "SELECT * FROM compute_jobs WHERE state = ? ORDER BY priority DESC, created_at_utc DESC LIMIT ?",
                    (state, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM compute_jobs ORDER BY created_at_utc DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def get_audit_log(self, job_id: str) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT from_state, to_state, actor, reason, timestamp_utc FROM job_audit_log WHERE job_id = ? ORDER BY id ASC",
                (job_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def are_dependencies_satisfied(self, job_id: str) -> bool:
        job = self.get_job(job_id)
        deps = job["depends_on"]
        if not deps:
            return True
        for dep_id in deps:
            try:
                dep = self.get_job(dep_id)
            except KeyError:
                return False
            if dep["state"] != JobState.COMPLETED.value:
                return False
        return True

    def register_worker(self, worker_id: str, backend: str, capabilities: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO workers (worker_id, backend, capabilities_json, status, last_heartbeat_utc, active_jobs)
                VALUES (?, ?, ?, 'online', ?, 0)
                """,
                (worker_id, backend, json.dumps(capabilities), now),
            )
            conn.commit()
        return {"worker_id": worker_id, "backend": backend, "status": "online", "last_heartbeat_utc": now}

    def heartbeat_worker(self, worker_id: str, *, active_jobs: int = 0) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE workers SET last_heartbeat_utc = ?, active_jobs = ?, status = 'online' WHERE worker_id = ?",
                (now, active_jobs, worker_id),
            )
            conn.commit()

    def list_workers(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM workers ORDER BY worker_id ASC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["capabilities"] = json.loads(d.pop("capabilities_json"))
                out.append(d)
            return out

    def save_checkpoint(self, job_id: str, step: int, payload: dict[str, Any]) -> dict[str, Any]:
        ckpt_id = f"{job_id}_step_{step}"
        ckpt_path = self.resolve_safe_artifact_path(f"ckpt_{ckpt_id}.json", base_dir=self.checkpoints_dir)
        raw = json.dumps(payload, sort_keys=True, default=_json_default)
        ckpt_path.write_text(raw, encoding="utf-8")
        sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO job_checkpoints (checkpoint_id, job_id, step, payload_path, sha256, created_at_utc) VALUES (?, ?, ?, ?, ?, ?)",
                (ckpt_id, job_id, step, str(ckpt_path), sha, now),
            )
            conn.commit()
        return {"checkpoint_id": ckpt_id, "job_id": job_id, "step": step, "sha256": sha}

    def load_latest_checkpoint(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM job_checkpoints WHERE job_id = ? ORDER BY step DESC LIMIT 1",
                (job_id,),
            ).fetchone()
            if row is None:
                return None
            p = Path(row["payload_path"])
            if not p.exists():
                return None
            return {"step": int(row["step"]), "sha256": row["sha256"], "payload": json.loads(p.read_text(encoding="utf-8"))}

    def recover_stale_running_jobs(self) -> list[dict[str, Any]]:
        """Recover orphaned RUNNING jobs after an application/worker restart."""
        recovered: list[dict[str, Any]] = []
        for job in self.list_jobs(state=JobState.RUNNING.value, limit=200):
            jid = job["job_id"]
            if job["retry_count"] < job["max_retries"]:
                updated = self.transition_job(
                    jid,
                    JobState.RETRY_SCHEDULED,
                    actor="recovery_manager",
                    reason="recovered_after_restart",
                    increment_retry=True,
                )
            else:
                updated = self.transition_job(
                    jid,
                    JobState.FAILED,
                    actor="recovery_manager",
                    reason="max_retries_exceeded_on_restart",
                    error={"message": "Worker crashed and max_retries exceeded"},
                )
            recovered.append(updated)
        return recovered

    def record_budget_usage(
        self,
        *,
        job_id: str,
        cpu_hours: float,
        gpu_hours: float,
        wall_clock_s: float,
        peak_ram_mb: float = 0.0,
        peak_vram_mb: float = 0.0,
        failed: bool = False,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO budget_ledger (job_id, cpu_hours, gpu_hours, wall_clock_s, peak_ram_mb, peak_vram_mb, failed, timestamp_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (job_id, cpu_hours, gpu_hours, wall_clock_s, peak_ram_mb, peak_vram_mb, int(failed), utc_now_iso()),
            )
            conn.commit()

    def get_budget_totals(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(cpu_hours), 0.0) AS cpu_hours,
                    COALESCE(SUM(gpu_hours), 0.0) AS gpu_hours,
                    COALESCE(SUM(wall_clock_s), 0.0) AS wall_clock_s,
                    COALESCE(SUM(failed), 0) AS failed_jobs,
                    COUNT(*) AS accounted_jobs
                FROM budget_ledger
                """
            ).fetchone()
            return dict(row)

    def resolve_safe_artifact_path(self, filename: str, *, base_dir: Path | None = None) -> Path:
        """Prevent path traversal outside the designated artifact/checkpoint root."""
        root = (base_dir or self.artifacts_dir).resolve()
        candidate = (root / filename).resolve()
        if root not in candidate.parents and candidate != root:
            raise PermissionError(f"Path traversal blocked for artifact {filename!r}")
        return candidate

    @staticmethod
    def _row_to_dict(row: sqlite3.Row, *, duplicate_prevented: bool = False) -> dict[str, Any]:
        d = dict(row)
        d["depends_on"] = json.loads(d.pop("depends_on_json"))
        d["spec"] = json.loads(d.pop("spec_json"))
        d["result"] = json.loads(d.pop("result_json")) if d["result_json"] else None
        d["error"] = json.loads(d.pop("error_json")) if d["error_json"] else None
        d["duplicate_prevented"] = duplicate_prevented
        return d
