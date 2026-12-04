"""Sparse graph queries, upstream/downstream discovery, multi-hop pathways, and subnetwork extraction."""

from __future__ import annotations

from collections import deque
from typing import Any

import numpy as np
from scipy import sparse

from neuroos.api.contracts import NeuroOSBackend


class CircuitDiscoveryEngine:
    """Sparse CSR/CSC connectome graph query and subnetwork builder."""

    def __init__(self, backend: NeuroOSBackend) -> None:
        self.backend = backend
        self._csr_cache: dict[str, tuple[sparse.csr_matrix, sparse.csc_matrix, np.ndarray, np.ndarray, np.ndarray]] = {}

    def _get_sparse(self, version: str) -> tuple[sparse.csr_matrix, sparse.csc_matrix, np.ndarray, np.ndarray, np.ndarray]:
        if version not in self._csr_cache:
            g = self.backend._load_graph(version)
            csr = g.adjacency.tocsr() if sparse.issparse(g.adjacency) else sparse.csr_matrix(g.adjacency)
            csc = csr.tocsc()
            body_ids = g.neurons["bodyId"].to_numpy(dtype=np.int64)
            types = g.neurons["type"].astype(str).to_numpy()
            signs = np.asarray(g.signs, dtype=np.int64)
            self._csr_cache[version] = (csr, csc, body_ids, types, signs)
        return self._csr_cache[version]

    def _resolve_idx(self, version: str, body_ids: np.ndarray, node_ref: str | int) -> int:
        s = str(node_ref).strip()
        if s.isdigit():
            val = int(s)
            if 0 <= val < len(body_ids):
                return val
            matches = np.where(body_ids == val)[0]
            if len(matches) > 0:
                return int(matches[0])
        raise KeyError(f"Neuron {node_ref!r} not found in {version}")

    def get_partners(
        self,
        version: str,
        node_ref: str | int,
        *,
        direction: str = "both",
        min_weight: float = 1.0,
        limit: int = 25,
    ) -> dict[str, Any]:
        csr, csc, body_ids, types, signs = self._get_sparse(version)
        idx = self._resolve_idx(version, body_ids, node_ref)

        def _fmt(indices: np.ndarray, weights: np.ndarray) -> list[dict[str, Any]]:
            mask = weights >= min_weight
            idxs = indices[mask]
            ws = weights[mask]
            order = np.argsort(-ws)[:limit]
            return [
                {
                    "index": int(idxs[k]),
                    "bodyId": str(int(body_ids[idxs[k]])),
                    "type": str(types[idxs[k]]),
                    "nt_sign": int(signs[idxs[k]]),
                    "weight": float(ws[k]),
                }
                for k in order
            ]

        downstream: list[dict[str, Any]] = []
        upstream: list[dict[str, Any]] = []
        if direction in {"downstream", "both"}:
            row = csr.getrow(idx)
            downstream = _fmt(row.indices, row.data)
        if direction in {"upstream", "both"}:
            col = csc.getcol(idx)
            upstream = _fmt(col.indices, col.data)

        return {
            "version": version,
            "node": {
                "index": idx,
                "bodyId": str(int(body_ids[idx])),
                "type": str(types[idx]),
                "nt_sign": int(signs[idx]),
                "simulation_supported": True,
            },
            "upstream": upstream,
            "downstream": downstream,
        }

    def find_pathways(
        self,
        version: str,
        source_ref: str | int,
        target_ref: str | int,
        *,
        max_hops: int = 3,
        min_weight: float = 1.0,
        max_paths: int = 15,
    ) -> dict[str, Any]:
        csr, _, body_ids, types, _ = self._get_sparse(version)
        src = self._resolve_idx(version, body_ids, source_ref)
        dst = self._resolve_idx(version, body_ids, target_ref)
        if max_hops < 1 or max_hops > 4:
            raise ValueError("max_hops must be between 1 and 4")

        paths: list[dict[str, Any]] = []
        queue: deque[tuple[int, list[int], list[float]]] = deque([(src, [src], [])])
        while queue and len(paths) < max_paths:
            cur, node_path, w_path = queue.popleft()
            if len(w_path) >= max_hops:
                continue
            row = csr.getrow(cur)
            for nxt, w in zip(row.indices, row.data):
                nxt_i = int(nxt)
                w_f = float(w)
                if w_f < min_weight or nxt_i in node_path:
                    continue
                new_nodes = [*node_path, nxt_i]
                new_ws = [*w_path, w_f]
                if nxt_i == dst:
                    paths.append({
                        "hops": len(new_ws),
                        "min_edge_weight": min(new_ws),
                        "node_indices": new_nodes,
                        "body_ids": [str(int(body_ids[i])) for i in new_nodes],
                        "types": [str(types[i]) for i in new_nodes],
                        "weights": new_ws,
                    })
                    if len(paths) >= max_paths:
                        break
                elif len(new_ws) < max_hops:
                    queue.append((nxt_i, new_nodes, new_ws))

        return {"version": version, "source": str(int(body_ids[src])), "target": str(int(body_ids[dst])), "paths": paths}

    def extract_subnetwork(
        self,
        version: str,
        seed_refs: list[str | int],
        *,
        hops: int = 1,
        min_weight: float = 5.0,
        max_nodes: int = 60,
    ) -> dict[str, Any]:
        csr, csc, body_ids, types, signs = self._get_sparse(version)
        selected: set[int] = {self._resolve_idx(version, body_ids, r) for r in seed_refs}
        frontier = set(selected)
        for _ in range(max(0, min(hops, 2))):
            nxt_frontier: set[int] = set()
            for u in frontier:
                if len(selected) >= max_nodes:
                    break
                r = csr.getrow(u)
                for v, w in zip(r.indices, r.data):
                    if w >= min_weight and len(selected) < max_nodes:
                        selected.add(int(v))
                        nxt_frontier.add(int(v))
                c = csc.getcol(u)
                for v, w in zip(c.indices, c.data):
                    if w >= min_weight and len(selected) < max_nodes:
                        selected.add(int(v))
                        nxt_frontier.add(int(v))
            frontier = nxt_frontier

        ordered = sorted(selected)
        sub_mat = csr[ordered, :][:, ordered].toarray()
        edges = []
        rows, cols = np.nonzero(sub_mat >= min_weight)
        for r_i, c_i in zip(rows, cols):
            edges.append({
                "source_idx": int(ordered[r_i]),
                "target_idx": int(ordered[c_i]),
                "weight": float(sub_mat[r_i, c_i]),
            })

        n = len(ordered)
        return {
            "version": version,
            "simulation_supported": True,
            "epistemic_note": "Compass-circuit subnetwork supports NeuroTwin/NeuroCausal; arbitrary whole-brain subsets remain ANATOMICALLY_EXPLORABLE only.",
            "n_nodes": n,
            "n_edges": len(edges),
            "density": float(len(edges) / max(n * (n - 1), 1)),
            "nodes": [
                {
                    "index": int(i),
                    "bodyId": str(int(body_ids[i])),
                    "type": str(types[i]),
                    "nt_sign": int(signs[i]),
                }
                for i in ordered
            ],
            "edges": edges,
            "matrix": sub_mat.tolist(),
        }
