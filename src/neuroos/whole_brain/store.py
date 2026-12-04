"""Scalable SQLite-backed whole-brain index for 139,255 FlyWire FAFB v783 neurons."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.feather as pf


class WholeBrainIndex:
    """Indexed, paginated store for 139,255 FAFB v783 neurons and 2.78M neuropil records."""

    def __init__(self, db_path: str | Path, data_dir: str | Path | None = None, references_dir: str | Path = "references") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.data_dir = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parents[3] / "data" / "whole_brain" / "fafb_783"
        self.references_dir = Path(references_dir)
        self._ensure_built()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_built(self) -> None:
        with self._connect() as conn:
            has_table = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='wb_neurons'"
            ).fetchone()
            if has_table is not None:
                cnt = conn.execute("SELECT COUNT(*) FROM wb_neurons").fetchone()[0]
                if cnt > 0:
                    return

        ids_path = self.data_dir / "proofread_root_ids_783.npy"
        feather_path = self.data_dir / "per_neuron_neuropil_count_pre_783.feather"
        if not ids_path.exists():
            raise FileNotFoundError(
                f"Missing {ids_path}. Download proofread_root_ids_783.npy from Zenodo 10676866 first."
            )

        t0 = time.perf_counter()
        root_ids = np.load(ids_path)

        # Load verified 433-neuron compass-circuit annotations from references/connectometwin
        compass_meta: dict[int, dict[str, Any]] = {}
        fafb_json = self.references_dir / "connectometwin" / "connectometwin" / "web" / "data" / "fafb.json"
        if fafb_json.exists():
            raw = json.loads(fafb_json.read_text(encoding="utf-8"))
            for n in raw.get("neurons", []):
                bid = int(n["id"])
                compass_meta[bid] = {
                    "cell_type": str(n.get("type", "")),
                    "nt_sign": int(n.get("nt", 0)),
                }

        # Aggregate primary presynaptic neuropil & total presynapses from Feather (if present)
        primary_np: dict[int, tuple[str, int]] = {}
        np_summary: list[tuple[str, int, int]] = []
        if feather_path.exists():
            tbl = pf.read_table(feather_path, columns=["pre_pt_root_id", "neuropil", "count"])
            pids = tbl["pre_pt_root_id"].to_numpy(zero_copy_only=False)
            nps = tbl["neuropil"].to_pylist()
            cnts = tbl["count"].to_numpy(zero_copy_only=False)

            totals: dict[int, int] = {}
            best_np: dict[int, tuple[str, int]] = {}
            np_neurons: dict[str, set[int]] = {}
            np_syn_sum: dict[str, int] = {}

            for pid_val, np_name, c_val in zip(pids, nps, cnts):
                pid_i = int(pid_val)
                c_i = int(c_val)
                totals[pid_i] = totals.get(pid_i, 0) + c_i
                prev = best_np.get(pid_i)
                if prev is None or c_i > prev[1]:
                    best_np[pid_i] = (str(np_name), c_i)
                np_neurons.setdefault(str(np_name), set()).add(pid_i)
                np_syn_sum[str(np_name)] = np_syn_sum.get(str(np_name), 0) + c_i

            for pid_i, tot in totals.items():
                primary_np[pid_i] = (best_np[pid_i][0], tot)
            np_summary = sorted(
                ((k, len(v), np_syn_sum[k]) for k, v in np_neurons.items()),
                key=lambda x: -x[2],
            )

        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS wb_neurons (
                    root_id TEXT PRIMARY KEY,
                    cell_type TEXT NOT NULL DEFAULT '',
                    nt_sign INTEGER NOT NULL DEFAULT 0,
                    primary_neuropil TEXT NOT NULL DEFAULT '',
                    total_presynapses INTEGER NOT NULL DEFAULT 0,
                    has_3d_skeleton INTEGER NOT NULL DEFAULT 0,
                    simulation_supported INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS wb_neuropils (
                    neuropil TEXT PRIMARY KEY,
                    neuron_count INTEGER NOT NULL,
                    total_presynapses INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_wb_np ON wb_neurons(primary_neuropil);
                CREATE INDEX IF NOT EXISTS idx_wb_type ON wb_neurons(cell_type);
                CREATE INDEX IF NOT EXISTS idx_wb_sim ON wb_neurons(simulation_supported);
                """
            )
            rows = []
            for rid in root_ids:
                rid_i = int(rid)
                cm = compass_meta.get(rid_i)
                p_np, p_tot = primary_np.get(rid_i, ("", 0))
                rows.append((
                    str(rid_i),
                    cm["cell_type"] if cm else "",
                    cm["nt_sign"] if cm else 0,
                    p_np,
                    p_tot,
                    1 if cm else 0,
                    1 if cm else 0,
                ))
            conn.executemany("INSERT OR REPLACE INTO wb_neurons VALUES (?,?,?,?,?,?,?)", rows)
            if np_summary:
                conn.executemany("INSERT OR REPLACE INTO wb_neuropils VALUES (?,?,?)", np_summary)
            conn.commit()
        self.last_build_ms = (time.perf_counter() - t0) * 1000.0

    def stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM wb_neurons").fetchone()[0]
            sim_ok = conn.execute("SELECT COUNT(*) FROM wb_neurons WHERE simulation_supported = 1").fetchone()[0]
            nps = conn.execute("SELECT COUNT(*) FROM wb_neuropils").fetchone()[0]
        return {
            "dataset": "fafb_v783_whole_brain",
            "source": "Zenodo 10676866 (CC BY 4.0) + FlyWire v783",
            "total_proofread_neurons": int(total),
            "simulation_supported_neurons": int(sim_ok),
            "anatomically_explorable_only": int(total - sim_ok),
            "neuropils_indexed": int(nps),
            "db_bytes": int(self.db_path.stat().st_size) if self.db_path.exists() else 0,
        }

    def neuropil_stats(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT neuropil, neuron_count, total_presynapses FROM wb_neuropils ORDER BY total_presynapses DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def search_neurons(
        self,
        *,
        q: str = "",
        neuropil: str = "",
        simulation_supported_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        clauses: list[str] = []
        params: list[Any] = []
        if q:
            clauses.append("(root_id LIKE ? OR cell_type LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        if neuropil:
            clauses.append("primary_neuropil = ?")
            params.append(neuropil)
        if simulation_supported_only:
            clauses.append("simulation_supported = 1")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM wb_neurons {where}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM wb_neurons {where} ORDER BY simulation_supported DESC, total_presynapses DESC LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return {
            "total": int(total),
            "limit": limit,
            "offset": offset,
            "query_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "items": [dict(r) for r in rows],
        }
