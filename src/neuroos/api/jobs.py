"""Result caching, SQLite job persistence, CPU/GPU selection, and async execution for NeuroOS API."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from neuroos.reproduce.manifest import _json_default


def resolve_device(requested: str = "auto") -> str:
    """Resolve 'auto' | 'cpu' | 'cuda' against local PyTorch CUDA availability."""
    if requested not in {"auto", "cpu", "cuda"}:
        raise ValueError(f"Unsupported device {requested!r}; expected 'auto', 'cpu', or 'cuda'")
    if requested == "cpu":
        return "cpu"
    try:
        import torch
        cuda_ok = bool(torch.cuda.is_available())
    except ImportError:
        cuda_ok = False
    if requested == "cuda":
        if not cuda_ok:
            raise ValueError("CUDA device requested but torch.cuda.is_available() is False")
        return "cuda"
    return "cuda" if cuda_ok else "cpu"


class ResultCache:
    """Deterministic disk-backed JSON result cache keyed by SHA-256 of (module, payload)."""

    def __init__(self, cache_dir: str | Path) -> None:
        self.cache_dir = Path(cache_dir) / "results"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    @staticmethod
    def make_key(module: str, payload: dict[str, Any]) -> str:
        raw = json.dumps({"module": module, "payload": payload}, sort_keys=True, default=_json_default)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> dict[str, Any] | None:
        path = self.cache_dir / f"{key}.json"
        with self._lock:
            if not path.exists():
                return None
            return json.loads(path.read_text(encoding="utf-8"))

    def set(self, key: str, value: dict[str, Any]) -> None:
        path = self.cache_dir / f"{key}.json"
        serialized = json.dumps(value, indent=2, default=_json_default)
        with self._lock:
            path.write_text(serialized, encoding="utf-8")


class JobManager:
    """ThreadPoolExecutor + SQLite persistent job store for asynchronous scientific runs."""

    def __init__(self, store_dir: str | Path, max_workers: int = 2) -> None:
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.store_dir / "jobs.db"
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="neuroos-job")
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path), check_same_thread=False)

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    module TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    completed_at_utc TEXT,
                    cache_hit INTEGER NOT NULL DEFAULT 0,
                    result_json TEXT,
                    error_json TEXT
                )
                """
            )
            conn.commit()

    def submit(
        self,
        module: str,
        fn: Callable[[], tuple[dict[str, Any], bool]],
    ) -> dict[str, Any]:
        job_id = str(uuid.uuid4())
        created = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO jobs (job_id, module, status, created_at_utc) VALUES (?, ?, ?, ?)",
                (job_id, module, "queued", created),
            )
            conn.commit()

        def _worker() -> None:
            with self._lock, self._connect() as conn:
                conn.execute("UPDATE jobs SET status = ? WHERE job_id = ?", ("running", job_id))
                conn.commit()
            try:
                res, cache_hit = fn()
                completed = datetime.now(timezone.utc).isoformat()
                with self._lock, self._connect() as conn:
                    conn.execute(
                        "UPDATE jobs SET status = ?, completed_at_utc = ?, cache_hit = ?, result_json = ? WHERE job_id = ?",
                        ("succeeded", completed, int(cache_hit), json.dumps(res, default=_json_default), job_id),
                    )
                    conn.commit()
            except Exception as exc:
                completed = datetime.now(timezone.utc).isoformat()
                err_payload = {
                    "error_code": type(exc).__name__,
                    "message": str(exc),
                }
                with self._lock, self._connect() as conn:
                    conn.execute(
                        "UPDATE jobs SET status = ?, completed_at_utc = ?, error_json = ? WHERE job_id = ?",
                        ("failed", completed, json.dumps(err_payload), job_id),
                    )
                    conn.commit()

        self._executor.submit(_worker)
        return self.get(job_id)  # type: ignore[return-value]

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT job_id, module, status, created_at_utc, completed_at_utc, cache_hit, result_json, error_json FROM jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "job_id": row[0],
            "module": row[1],
            "status": row[2],
            "created_at_utc": row[3],
            "completed_at_utc": row[4],
            "cache_hit": bool(row[5]),
            "result": json.loads(row[6]) if row[6] else None,
            "error": json.loads(row[7]) if row[7] else None,
        }

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT job_id, module, status, created_at_utc, completed_at_utc, cache_hit, result_json, error_json FROM jobs ORDER BY created_at_utc DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "job_id": r[0],
                "module": r[1],
                "status": r[2],
                "created_at_utc": r[3],
                "completed_at_utc": r[4],
                "cache_hit": bool(r[5]),
                "result": json.loads(r[6]) if r[6] else None,
                "error": json.loads(r[7]) if r[7] else None,
            }
            for r in rows
        ]

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT status FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            if row[0] in {"queued", "running"}:
                completed = datetime.now(timezone.utc).isoformat()
                conn.execute(
                    "UPDATE jobs SET status = ?, completed_at_utc = ?, error_json = ? WHERE job_id = ?",
                    ("failed", completed, json.dumps({"error_code": "CANCELLED", "message": "Cancelled by user"}), job_id),
                )
                conn.commit()
        return self.get(job_id)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=True)
