"""Track G: NeuroDiscover AI-assisted graph community, bottleneck, motif, and embedding analysis."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import networkx as nx
import numpy as np
from networkx.algorithms import community

if TYPE_CHECKING:
    from neuroos.api.contracts import NeuroOSBackend


def discover_circuit_structure(
    backend: NeuroOSBackend,
    *,
    dataset_version: str = "fafb",
    min_weight: float = 5.0,
) -> dict[str, Any]:
    """Run community detection, centrality/bottleneck ranking, and motif counts on verified connectome."""
    g = backend._load_graph(dataset_version)
    adj = g.adjacency.toarray()
    n = adj.shape[0]
    body_ids = g.neurons["bodyId"].to_numpy()
    types = g.neurons["type"].astype(str).to_numpy()

    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i, bodyId=str(int(body_ids[i])), type=str(types[i]))
    rows, cols = np.nonzero(adj >= min_weight)
    for u, v in zip(rows, cols):
        G.add_edge(int(u), int(v), weight=float(adj[u, v]))

    edge_cov = G.number_of_edges() / max(n * (n - 1), 1)
    comms = list(community.greedy_modularity_communities(G.to_undirected()))
    bet = nx.betweenness_centrality(G, k=min(64, n), seed=0)
    top_bottlenecks = sorted(bet.items(), key=lambda kv: -kv[1])[:8]
    reciprocal = sum(1 for u, v in G.edges() if u < v and G.has_edge(v, u))

    return {
        "dataset_version": dataset_version,
        "n_nodes": n,
        "n_edges_above_threshold": G.number_of_edges(),
        "edge_coverage": round(edge_cov, 5),
        "n_communities": len(comms),
        "community_sizes": sorted([len(c) for c in comms], reverse=True)[:8],
        "reciprocal_2_motifs": reciprocal,
        "top_bottlenecks": [
            {"index": int(idx), "bodyId": str(int(body_ids[idx])), "type": str(types[idx]), "betweenness": round(float(val), 5)}
            for idx, val in top_bottlenecks
        ],
        "epistemic_note": "Graph-theoretic structural associations only; does NOT establish biological causality without controlled perturbation.",
    }
