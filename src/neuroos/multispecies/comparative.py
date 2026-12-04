"""Comparative Connectomics Engine across datasets and species (Phase 5I Track H)."""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np
import scipy.sparse as sp

from neuroos.core.contracts import EpistemicStatus
from neuroos.multispecies.schema import UniversalConnectome


def _gini(values: np.ndarray) -> float:
    arr = np.sort(np.asarray(values, dtype=np.float64))
    n = arr.size
    if n == 0 or np.sum(arr) == 0:
        return 0.0
    idx = np.arange(1, n + 1, dtype=np.float64)
    return float((2.0 * np.sum(idx * arr) / (n * np.sum(arr))) - (n + 1.0) / n)


def _to_nx_digraph(graph: UniversalConnectome) -> nx.DiGraph:
    G = nx.DiGraph()
    ids = graph.neurons["neuron_id"].astype(str).tolist()
    for i, nid in enumerate(ids):
        G.add_node(nid, idx=i)
    coo = graph.chemical_adjacency.tocoo()
    for r, c, w in zip(coo.row, coo.col, coo.data):
        if r != c:
            G.add_edge(ids[int(r)], ids[int(c)], weight=float(w))
    return G


def _count_3node_motifs(adj_bin: np.ndarray) -> dict[str, int]:
    """Count exact 3-node feedforward (FFL) and 3-cycle feedback motifs in O(N * k^2) via matrix powers."""
    A = adj_bin.astype(np.int64)
    A2 = A @ A
    # Feedforward loop (i->j, j->k, i->k) excluding self-loops
    ffl = int(np.sum(A2 * A) - np.trace(A2 * A))
    # Directed 3-cycle (i->j->k->i)
    feedback_3 = int(np.trace(A2 @ A) // 3)
    reciprocal_2 = int(np.sum(A * A.T) // 2)
    return {
        "reciprocal_2_motifs": max(0, reciprocal_2),
        "feedforward_3_motifs": max(0, ffl),
        "feedback_3_cycles": max(0, feedback_3),
    }


def _resilience_curve(G_undir: nx.Graph, *, seed: int = 0) -> dict[str, float]:
    """Measure largest connected component retention after 20% targeted hub vs random removal."""
    n = G_undir.number_of_nodes()
    if n <= 2:
        return {"hub_attack_lcc_retention_20pct": 1.0, "random_failure_lcc_retention_20pct": 1.0}
    k_remove = max(1, int(round(0.2 * n)))
    deg_sorted = [node for node, _ in sorted(G_undir.degree(), key=lambda x: -x[1])]

    G_hub = G_undir.copy()
    G_hub.remove_nodes_from(deg_sorted[:k_remove])
    lcc_hub = max((len(c) for c in nx.connected_components(G_hub)), default=0) / max(1, n - k_remove)

    rng = np.random.default_rng(seed)
    nodes = list(G_undir.nodes())
    rand_drop = rng.choice(nodes, size=min(k_remove, len(nodes)), replace=False).tolist()
    G_rand = G_undir.copy()
    G_rand.remove_nodes_from(rand_drop)
    lcc_rand = max((len(c) for c in nx.connected_components(G_rand)), default=0) / max(1, n - k_remove)

    return {
        "hub_attack_lcc_retention_20pct": round(float(lcc_hub), 4),
        "random_failure_lcc_retention_20pct": round(float(lcc_rand), 4),
    }


def compute_network_metrics(
    graph: UniversalConnectome,
    *,
    n_null_models: int = 3,
    seed: int = 0,
) -> dict[str, Any]:
    """Compute comprehensive size-normalized graph metrics + null-model controls."""
    n = graph.n_neurons
    G = _to_nx_digraph(graph)
    G_u = G.to_undirected()
    n_edges = G.number_of_edges()

    in_deg = np.array([d for _, d in G.in_degree()], dtype=np.float64)
    out_deg = np.array([d for _, d in G.out_degree()], dtype=np.float64)
    tot_deg = in_deg + out_deg

    density = float(nx.density(G)) if n > 1 else 0.0
    sparsity = 1.0 - density
    reciprocity = float(nx.reciprocity(G)) if n_edges > 0 else 0.0
    clustering = float(nx.average_clustering(G_u)) if n > 2 else 0.0
    transitivity = float(nx.transitivity(G_u)) if n > 2 else 0.0

    # Community organization
    if G_u.number_of_edges() > 0:
        comms = list(nx.algorithms.community.greedy_modularity_communities(G_u))
        modularity_q = float(nx.algorithms.community.modularity(G_u, comms))
        n_communities = len(comms)
    else:
        modularity_q = 0.0
        n_communities = n

    # Centrality & bottlenecks (sampled when N > 500 for speed)
    k_sample = min(n, 128) if n > 500 else None
    bet = nx.betweenness_centrality(G, k=k_sample, seed=seed)
    top_bottlenecks = [
        {"neuron_id": nid, "betweenness": round(float(score), 5)}
        for nid, score in sorted(bet.items(), key=lambda x: -x[1])[:5]
    ]
    pr = nx.pagerank(G, max_iter=100) if n_edges > 0 else {nid: 1.0 / max(1, n) for nid in G.nodes()}
    top_hubs = [
        {"neuron_id": nid, "pagerank": round(float(score), 5)}
        for nid, score in sorted(pr.items(), key=lambda x: -x[1])[:5]
    ]

    # Motifs (exact on adjacency binary matrix up to 2000 nodes; bounded otherwise)
    if n <= 2000:
        adj_bin = (graph.chemical_adjacency > 0).astype(np.int64).toarray()
        np.fill_diagonal(adj_bin, 0)
        motifs = _count_3node_motifs(adj_bin)
    else:
        sub = graph.extract_subnetwork(max_nodes=1000)
        adj_bin = (sub.chemical_adjacency > 0).astype(np.int64).toarray()
        np.fill_diagonal(adj_bin, 0)
        motifs = _count_3node_motifs(adj_bin)

    # Small-world vs Erdős-Rényi null control
    if G_u.number_of_edges() > 0 and n >= 4:
        lcc_nodes = max(nx.connected_components(G_u), key=len)
        G_lcc = G_u.subgraph(lcc_nodes)
        L_obs = float(nx.average_shortest_path_length(G_lcc)) if len(lcc_nodes) > 1 else 1.0
        C_rand_list, L_rand_list = [], []
        p_er = min(1.0, max(0.0, (2.0 * G_u.number_of_edges()) / max(1, n * (n - 1))))
        for r_i in range(max(1, n_null_models)):
            G_er = nx.erdos_renyi_graph(n, p_er, seed=seed + r_i)
            C_rand_list.append(float(nx.average_clustering(G_er)))
            if G_er.number_of_edges() > 0:
                er_lcc = max(nx.connected_components(G_er), key=len)
                if len(er_lcc) > 1 and len(er_lcc) <= 800:
                    L_rand_list.append(float(nx.average_shortest_path_length(G_er.subgraph(er_lcc))))
        C_rand = max(1e-6, float(np.mean(C_rand_list)))
        L_rand = max(1e-6, float(np.mean(L_rand_list))) if L_rand_list else L_obs
        small_world_sigma = (clustering / C_rand) / max(1e-6, (L_obs / L_rand))
    else:
        L_obs = 0.0
        small_world_sigma = 0.0

    # Structural hierarchy (flow hierarchy: fraction of edges not in any strongly connected cycle)
    flow_hierarchy = float(nx.flow_hierarchy(G)) if n_edges > 0 and n <= 2000 else 0.0

    # Spectral analysis on normalized Laplacian & directed adjacency
    if n <= 1500 and n > 1:
        L_norm = nx.normalized_laplacian_matrix(G_u).toarray().astype(np.float64)
        lap_eigs = np.sort(np.real(np.linalg.eigvalsh(L_norm)))
        algebraic_connectivity = float(lap_eigs[1]) if lap_eigs.size > 1 else 0.0
        spectral_gap = float(lap_eigs[1] - lap_eigs[0]) if lap_eigs.size > 1 else 0.0
        adj_dense = graph.chemical_adjacency.toarray().astype(np.float64)
        adj_eigs = np.sort(np.abs(np.linalg.eigvals(adj_dense)))[::-1]
        spectral_radius = float(adj_eigs[0]) if adj_eigs.size else 0.0
    else:
        algebraic_connectivity = 0.0
        spectral_gap = 0.0
        spectral_radius = 0.0

    # E/I organization
    signs = graph.neurons["nt_sign"].to_numpy(np.int64)
    n_exc = int(np.sum(signs > 0))
    n_inh = int(np.sum(signs < 0))
    n_unk = int(np.sum(signs == 0))

    return {
        "epistemic_status": EpistemicStatus.EXPLORATORY.value,
        "dataset_id": graph.provenance.dataset_id,
        "species": graph.provenance.species,
        "modality": graph.provenance.modality.value,
        "completeness_fraction": graph.provenance.completeness_fraction,
        "n_neurons": n,
        "n_chemical_edges": graph.n_chemical_edges,
        "n_electrical_edges": graph.n_electrical_edges,
        "degree_stats": {
            "in_mean": round(float(np.mean(in_deg)), 4),
            "out_mean": round(float(np.mean(out_deg)), 4),
            "total_max": int(np.max(tot_deg)) if tot_deg.size else 0,
            "degree_gini": round(_gini(tot_deg), 4),
        },
        "density": round(density, 6),
        "sparsity": round(sparsity, 6),
        "reciprocity": round(reciprocity, 4),
        "clustering_coefficient": round(clustering, 4),
        "transitivity": round(transitivity, 4),
        "mean_path_length_lcc": round(L_obs, 4),
        "small_world_sigma_vs_er": round(float(small_world_sigma), 4),
        "community_organization": {
            "n_communities": n_communities,
            "modularity_q": round(modularity_q, 4),
        },
        "motifs": motifs,
        "motifs_per_100_neurons": {
            k: round(v * (100.0 / max(1, n)), 3) for k, v in motifs.items()
        },
        "flow_hierarchy": round(flow_hierarchy, 4),
        "spectral": {
            "spectral_radius_raw": round(spectral_radius, 4),
            "algebraic_connectivity": round(algebraic_connectivity, 4),
            "laplacian_spectral_gap": round(spectral_gap, 4),
        },
        "ei_organization": {
            "excitatory_fraction": round(n_exc / max(1, n), 4),
            "inhibitory_fraction": round(n_inh / max(1, n), 4),
            "unannotated_fraction": round(n_unk / max(1, n), 4),
        },
        "resilience": _resilience_curve(G_u, seed=seed),
        "top_bottlenecks": top_bottlenecks,
        "top_hubs": top_hubs,
    }


def compare_connectomes(
    graphs: list[UniversalConnectome],
    *,
    allow_cross_modality: bool = False,
    seed: int = 0,
) -> dict[str, Any]:
    """Compare multiple connectomes with strict modality checks and coverage-bias warnings."""
    if len(graphs) < 2:
        raise ValueError("compare_connectomes requires at least 2 UniversalConnectome instances")

    modalities = {g.provenance.modality for g in graphs}
    if len(modalities) > 1 and not allow_cross_modality:
        mods_str = ", ".join(sorted(m.value for m in modalities))
        raise ValueError(
            f"Invalid cross-modality comparison blocked ({mods_str}). "
            "Microscopic synaptic, mesoscopic anatomical, tractography, and functional datasets are not interchangeable."
        )

    per_dataset = [compute_network_metrics(g, seed=seed) for g in graphs]
    warnings: list[str] = []
    comp_vals = [g.provenance.completeness_fraction for g in graphs]
    if max(comp_vals) - min(comp_vals) > 0.1:
        warnings.append(
            "COVERAGE_BIAS_WARNING: Dataset completeness differs substantially "
            f"({min(comp_vals):.4f} to {max(comp_vals):.4f}). Differences may reflect sampling/reconstruction coverage rather than biology."
        )
    sizes = [g.n_neurons for g in graphs]
    if max(sizes) / max(1, min(sizes)) > 3.0:
        warnings.append(
            f"SIZE_SCALING_WARNING: Network sizes span {min(sizes)} to {max(sizes)} neurons; compare size-normalized metrics (motifs_per_100_neurons, density, sigma) rather than raw edge counts."
        )
    if len(modalities) > 1:
        warnings.append("CROSS_MODALITY_WARNING: Modalities differ; interpret comparisons as structural/statistical summaries only.")

    return {
        "epistemic_status": EpistemicStatus.EXPLORATORY.value,
        "n_datasets": len(graphs),
        "warnings": warnings,
        "datasets": per_dataset,
    }
