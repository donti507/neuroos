"""NeuroProtocol versioned scientific experiment protocol registry (Phase 5K Track E)."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BUILTIN_PROTOCOL_TEMPLATES: list[dict[str, Any]] = [
    {"template_kind": "electrophysiology", "name": "Single-Neuron F-I & Voltage Clamp", "dataset_id": "fafb", "neuron_model": "hodgkin_huxley"},
    {"template_kind": "compass_circuit", "name": "Drosophila EPG Ring-Attractor Hold", "dataset_id": "fafb", "neuron_model": "rate"},
    {"template_kind": "synaptic_plasticity", "name": "STDP Pairwise Timing Protocol", "dataset_id": "fafb", "neuron_model": "lif"},
    {"template_kind": "neural_ablation", "name": "Targeted Delta7/EPG In-Silico Ablation", "dataset_id": "fafb", "neuron_model": "lif"},
    {"template_kind": "cross_reconstruction", "name": "FAFB vs MaleCNS vs Hemibrain vs BANC Parity", "dataset_id": "fafb", "neuron_model": "rate"},
    {"template_kind": "parameter_uncertainty", "name": "Multi-Seed Gain & Noise Sensitivity", "dataset_id": "fafb", "neuron_model": "lif"},
    {"template_kind": "model_calibration", "name": "NeuroFit Differential Evolution Calibration", "dataset_id": "fafb", "neuron_model": "lif"},
    {"template_kind": "circuit_discovery", "name": "Sparse Pathway & Motif Extraction", "dataset_id": "fafb", "neuron_model": "rate"},
    {"template_kind": "computational_scalability", "name": "CPU vs RTX 5070 CUDA Scaling Benchmark", "dataset_id": "fafb", "neuron_model": "lif"},
    {"template_kind": "comparative_connectomics", "name": "Cross-Species Motif & Spectral Analogy", "dataset_id": "fafb", "neuron_model": "lif"},
]


class ProtocolRegistry:
    """Versioned SQLite registry of reusable scientific protocols."""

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
                CREATE TABLE IF NOT EXISTS protocols (
                    protocol_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    template_kind TEXT NOT NULL,
                    dataset_id TEXT NOT NULL,
                    neuron_model TEXT NOT NULL,
                    spec_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    approved_by TEXT,
                    created_at_utc TEXT NOT NULL,
                    PRIMARY KEY (protocol_id, version)
                );
                """
            )

    def create_protocol(
        self,
        *,
        name: str,
        template_kind: str,
        dataset_id: str,
        neuron_model: str,
        sim_settings: dict[str, Any],
        controls: list[str],
        interventions: list[str],
        statistical_plan: str,
        falsification_criteria: str,
        assumptions: list[str],
        protocol_id: str | None = None,
    ) -> dict[str, Any]:
        pid = protocol_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        spec = {
            "sim_settings": sim_settings,
            "controls": controls,
            "interventions": interventions,
            "statistical_plan": statistical_plan,
            "falsification_criteria": falsification_criteria,
            "assumptions": assumptions,
        }
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM protocols WHERE protocol_id = ?", (pid,)).fetchone()
            ver = int(row[0]) + 1
            conn.execute(
                """
                INSERT INTO protocols (protocol_id, version, name, template_kind, dataset_id, neuron_model, spec_json, status, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?)
                """,
                (pid, ver, name, template_kind, dataset_id, neuron_model, json.dumps(spec), now),
            )
            conn.commit()
        return self.get_protocol(pid, ver)

    def approve_protocol(self, protocol_id: str, version: int, *, approver: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE protocols SET status = 'approved', approved_by = ? WHERE protocol_id = ? AND version = ?",
                (approver, protocol_id, version),
            )
            conn.commit()
        return self.get_protocol(protocol_id, version)

    def get_protocol(self, protocol_id: str, version: int | None = None) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            if version is None:
                row = conn.execute(
                    "SELECT * FROM protocols WHERE protocol_id = ? ORDER BY version DESC LIMIT 1",
                    (protocol_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM protocols WHERE protocol_id = ? AND version = ?",
                    (protocol_id, version),
                ).fetchone()
            if row is None:
                raise KeyError(f"Protocol {protocol_id!r} v{version} not found.")
            d = dict(row)
            d["spec"] = json.loads(d.pop("spec_json"))
            return d

    def list_protocols(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM protocols ORDER BY created_at_utc DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["spec"] = json.loads(d.pop("spec_json"))
                out.append(d)
            return out
