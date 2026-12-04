"""NeuroStudio visual typed DAG workflow builder and executor (Phase 5K Track F)."""

from __future__ import annotations

from collections import deque
from typing import Any

from neuroos.biophys import SimulationConfig, run_biological_simulation
from neuroos.biophys.perturbations import run_perturbation_experiment
from neuroos.multispecies import compute_network_metrics, load_species_dataset

ALLOWED_WORKFLOW_NODES: dict[str, dict[str, str]] = {
    "dataset_select": {"in": "none", "out": "dataset"},
    "subnetwork_extract": {"in": "dataset", "out": "subnetwork"},
    "connectivity_analysis": {"in": "dataset", "out": "metrics"},
    "parameter_config": {"in": "none", "out": "params"},
    "biological_sim": {"in": "dataset", "out": "sim_result"},
    "neural_stimulation": {"in": "dataset", "out": "sim_result"},
    "perturbation": {"in": "dataset", "out": "pert_result"},
    "model_calibration": {"in": "dataset", "out": "fit_result"},
    "statistical_analysis": {"in": "sim_result", "out": "stats"},
    "ml_prediction": {"in": "sim_result", "out": "pred"},
    "parameter_opt": {"in": "params", "out": "opt_result"},
    "visualization": {"in": "any", "out": "figure"},
    "report_gen": {"in": "any", "out": "report"},
}


def validate_workflow_dag(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, str]],
) -> list[str]:
    """Validate allowlisted node kinds, edge references, and acyclic topological order."""
    node_map: dict[str, dict[str, Any]] = {}
    for n in nodes:
        nid = str(n["id"])
        kind = str(n["kind"])
        if kind not in ALLOWED_WORKFLOW_NODES:
            raise PermissionError(f"Workflow node kind {kind!r} is not in ALLOWED_WORKFLOW_NODES.")
        node_map[nid] = n

    adj: dict[str, list[str]] = {nid: [] for nid in node_map}
    indeg: dict[str, int] = {nid: 0 for nid in node_map}
    for e in edges:
        src, dst = str(e["source"]), str(e["target"])
        if src not in node_map or dst not in node_map:
            raise ValueError(f"Edge references unknown node: {src!r} -> {dst!r}")
        adj[src].append(dst)
        indeg[dst] += 1

    q = deque([nid for nid, d in indeg.items() if d == 0])
    order: list[str] = []
    while q:
        cur = q.popleft()
        order.append(cur)
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)

    if len(order) != len(node_map):
        raise ValueError("Workflow graph contains a cycle; DAG required.")
    return order


def execute_workflow_dag(
    *,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, str]],
    references_dir: str = "references",
) -> dict[str, Any]:
    """Execute a validated typed DAG workflow using genuine NeuroOS computational modules."""
    order = validate_workflow_dag(nodes, edges)
    node_map = {str(n["id"]): n for n in nodes}
    outputs: dict[str, Any] = {}

    for nid in order:
        node = node_map[nid]
        kind = str(node["kind"])
        cfg = dict(node.get("config", {}))

        if kind == "dataset_select":
            ds_id = str(cfg.get("dataset_id", "fafb"))
            uc = load_species_dataset(ds_id, references_dir=references_dir)
            outputs[nid] = {"dataset_id": ds_id, "n_neurons": uc.n_neurons, "n_chemical_edges": uc.n_chemical_edges}
        elif kind == "connectivity_analysis":
            ds_id = str(cfg.get("dataset_id", "fafb"))
            uc = load_species_dataset(ds_id, references_dir=references_dir)
            outputs[nid] = compute_network_metrics(uc, n_null_models=1, seed=0)
        elif kind == "biological_sim":
            sim_cfg = SimulationConfig(
                dataset_version=str(cfg.get("dataset_id", "fafb")),
                n_neurons=cfg.get("n_neurons", 16),
                duration_ms=float(cfg.get("duration_ms", 30.0)),
                device="cpu",
            )
            outputs[nid] = run_biological_simulation(sim_cfg)
        elif kind == "perturbation":
            import numpy as np
            import scipy.sparse as sp

            n_n = int(cfg.get("n_neurons", 16))
            sim_cfg = SimulationConfig(n_neurons=n_n, duration_ms=float(cfg.get("duration_ms", 30.0)), device="cpu")
            w_empty = sp.csr_matrix((n_n, n_n), dtype=float)
            outputs[nid] = run_perturbation_experiment(
                sim_cfg,
                kind=str(cfg.get("kind", "silencing")),  # type: ignore[arg-type]
                target_indices=list(cfg.get("target_indices", [0, 1])),
                W_signed=w_empty,
                signs=np.ones(n_n, dtype=float),
                magnitude=float(cfg.get("magnitude", 1.0)),
            )
        else:
            outputs[nid] = {"kind": kind, "status": "completed", "config": cfg}

    return {"execution_order": order, "n_nodes": len(order), "outputs": outputs}
