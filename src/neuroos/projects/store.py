"""SQLite-backed laboratory project persistence, presets, annotations, and import/export."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectStore:
    """Persistent research project, experiment, preset, and annotation store."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    owner TEXT NOT NULL DEFAULT 'local-researcher',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    active_dataset TEXT NOT NULL DEFAULT 'fafb',
                    camera_state_json TEXT NOT NULL DEFAULT '{}',
                    visible_families_json TEXT NOT NULL DEFAULT '[]',
                    active_meshes_json TEXT NOT NULL DEFAULT '["EB","PB","FB"]',
                    presets_json TEXT NOT NULL DEFAULT '[]',
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS project_experiments (
                    exp_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    module TEXT NOT NULL,
                    dataset_version TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    notes TEXT NOT NULL DEFAULT '',
                    params_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS project_annotations (
                    ann_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
                    body_id TEXT,
                    region_code TEXT,
                    note TEXT NOT NULL,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    created_at_utc TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _row_to_project(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "project_id": row["project_id"],
            "name": row["name"],
            "description": row["description"],
            "owner": row["owner"],
            "tags": json.loads(row["tags_json"]),
            "active_dataset": row["active_dataset"],
            "camera_state": json.loads(row["camera_state_json"]),
            "visible_families": json.loads(row["visible_families_json"]),
            "active_meshes": json.loads(row["active_meshes_json"]),
            "presets": json.loads(row["presets_json"]),
            "created_at_utc": row["created_at_utc"],
            "updated_at_utc": row["updated_at_utc"],
        }

    @staticmethod
    def _row_to_exp(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "exp_id": row["exp_id"],
            "project_id": row["project_id"],
            "name": row["name"],
            "module": row["module"],
            "dataset_version": row["dataset_version"],
            "epistemic_tag": row["epistemic_tag"],
            "tags": json.loads(row["tags_json"]),
            "notes": row["notes"],
            "params": json.loads(row["params_json"]),
            "result": json.loads(row["result_json"]),
            "created_at_utc": row["created_at_utc"],
        }

    def create_project(
        self,
        name: str,
        *,
        description: str = "",
        owner: str = "local-researcher",
        tags: list[str] | None = None,
        active_dataset: str = "fafb",
        presets: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        pid = uuid.uuid4().hex[:12]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO projects (
                    project_id, name, description, owner, tags_json, active_dataset,
                    presets_json, created_at_utc, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    name,
                    description,
                    owner,
                    json.dumps(tags or []),
                    active_dataset,
                    json.dumps(presets or []),
                    now,
                    now,
                ),
            )
        return self.get_project(pid)

    def list_projects(self, *, search: str = "", tag: str = "") -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY updated_at_utc DESC").fetchall()
        out = [self._row_to_project(r) for r in rows]
        if search:
            q = search.lower()
            out = [p for p in out if q in p["name"].lower() or q in p["description"].lower()]
        if tag:
            out = [p for p in out if tag in p["tags"]]
        return out

    def get_project(self, project_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
        if row is None:
            raise KeyError(f"Project not found: {project_id}")
        proj = self._row_to_project(row)
        proj["experiments"] = self.list_experiments(project_id)
        proj["annotations"] = self.list_annotations(project_id)
        return proj

    def update_project(self, project_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        cur = self.get_project(project_id)
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE projects SET
                    name = ?, description = ?, tags_json = ?, active_dataset = ?,
                    camera_state_json = ?, visible_families_json = ?, active_meshes_json = ?,
                    presets_json = ?, updated_at_utc = ?
                WHERE project_id = ?
                """,
                (
                    patch.get("name", cur["name"]),
                    patch.get("description", cur["description"]),
                    json.dumps(patch.get("tags", cur["tags"])),
                    patch.get("active_dataset", cur["active_dataset"]),
                    json.dumps(patch.get("camera_state", cur["camera_state"])),
                    json.dumps(patch.get("visible_families", cur["visible_families"])),
                    json.dumps(patch.get("active_meshes", cur["active_meshes"])),
                    json.dumps(patch.get("presets", cur["presets"])),
                    now,
                    project_id,
                ),
            )
        return self.get_project(project_id)

    def delete_project(self, project_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM projects WHERE project_id = ?", (project_id,))
        return cur.rowcount > 0

    def add_experiment(
        self,
        project_id: str,
        *,
        name: str,
        module: str,
        dataset_version: str,
        epistemic_tag: str,
        params: dict[str, Any],
        result: dict[str, Any],
        tags: list[str] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        self.get_project(project_id)
        eid = uuid.uuid4().hex[:12]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO project_experiments (
                    exp_id, project_id, name, module, dataset_version, epistemic_tag,
                    tags_json, notes, params_json, result_json, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    project_id,
                    name,
                    module,
                    dataset_version,
                    epistemic_tag,
                    json.dumps(tags or []),
                    notes,
                    json.dumps(params),
                    json.dumps(result),
                    now,
                ),
            )
            conn.execute("UPDATE projects SET updated_at_utc = ? WHERE project_id = ?", (now, project_id))
            row = conn.execute("SELECT * FROM project_experiments WHERE exp_id = ?", (eid,)).fetchone()
        return self._row_to_exp(row)

    def list_experiments(
        self,
        project_id: str,
        *,
        search: str = "",
        module: str = "",
        tag: str = "",
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM project_experiments WHERE project_id = ? ORDER BY created_at_utc DESC",
                (project_id,),
            ).fetchall()
        out = [self._row_to_exp(r) for r in rows]
        if search:
            q = search.lower()
            out = [e for e in out if q in e["name"].lower() or q in e["notes"].lower()]
        if module:
            out = [e for e in out if e["module"] == module]
        if tag:
            out = [e for e in out if tag in e["tags"]]
        return out

    def duplicate_experiment(self, project_id: str, exp_id: str, new_name: str | None = None) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM project_experiments WHERE project_id = ? AND exp_id = ?",
                (project_id, exp_id),
            ).fetchone()
        if row is None:
            raise KeyError(f"Experiment not found: {exp_id}")
        exp = self._row_to_exp(row)
        return self.add_experiment(
            project_id,
            name=new_name or f"{exp['name']} (copy)",
            module=exp["module"],
            dataset_version=exp["dataset_version"],
            epistemic_tag=exp["epistemic_tag"],
            params=exp["params"],
            result=exp["result"],
            tags=exp["tags"],
            notes=exp["notes"],
        )

    def add_annotation(
        self,
        project_id: str,
        *,
        note: str,
        body_id: str | None = None,
        region_code: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        self.get_project(project_id)
        aid = uuid.uuid4().hex[:12]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO project_annotations (
                    ann_id, project_id, body_id, region_code, note, tags_json, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (aid, project_id, body_id, region_code, note, json.dumps(tags or []), now),
            )
            row = conn.execute("SELECT * FROM project_annotations WHERE ann_id = ?", (aid,)).fetchone()
        return {
            "ann_id": row["ann_id"],
            "project_id": row["project_id"],
            "body_id": row["body_id"],
            "region_code": row["region_code"],
            "note": row["note"],
            "tags": json.loads(row["tags_json"]),
            "created_at_utc": row["created_at_utc"],
        }

    def list_annotations(self, project_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM project_annotations WHERE project_id = ? ORDER BY created_at_utc DESC",
                (project_id,),
            ).fetchall()
        return [
            {
                "ann_id": r["ann_id"],
                "project_id": r["project_id"],
                "body_id": r["body_id"],
                "region_code": r["region_code"],
                "note": r["note"],
                "tags": json.loads(r["tags_json"]),
                "created_at_utc": r["created_at_utc"],
            }
            for r in rows
        ]

    def export_project(self, project_id: str) -> dict[str, Any]:
        proj = self.get_project(project_id)
        return {
            "schema": "neuroos-project-v1",
            "exported_at_utc": _utc_now(),
            "project": proj,
        }

    def import_project(self, bundle: dict[str, Any]) -> dict[str, Any]:
        if bundle.get("schema") != "neuroos-project-v1" or "project" not in bundle:
            raise ValueError("Invalid project bundle: expected schema 'neuroos-project-v1'")
        p = bundle["project"]
        created = self.create_project(
            str(p["name"]),
            description=str(p.get("description", "")),
            owner=str(p.get("owner", "local-researcher")),
            tags=list(p.get("tags", [])),
            active_dataset=str(p.get("active_dataset", "fafb")),
            presets=list(p.get("presets", [])),
        )
        pid = created["project_id"]
        self.update_project(
            pid,
            {
                "camera_state": p.get("camera_state", {}),
                "visible_families": p.get("visible_families", []),
                "active_meshes": p.get("active_meshes", ["EB", "PB", "FB"]),
            },
        )
        for exp in p.get("experiments", []):
            self.add_experiment(
                pid,
                name=str(exp["name"]),
                module=str(exp["module"]),
                dataset_version=str(exp["dataset_version"]),
                epistemic_tag=str(exp["epistemic_tag"]),
                params=dict(exp["params"]),
                result=dict(exp["result"]),
                tags=list(exp.get("tags", [])),
                notes=str(exp.get("notes", "")),
            )
        for ann in p.get("annotations", []):
            self.add_annotation(
                pid,
                note=str(ann["note"]),
                body_id=ann.get("body_id"),
                region_code=ann.get("region_code"),
                tags=list(ann.get("tags", [])),
            )
        return self.get_project(pid)
