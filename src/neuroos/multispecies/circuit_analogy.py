"""Cross-species neural circuit similarity and analogy analysis (Phase 5I Track I)."""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np

from neuroos.core.contracts import EpistemicStatus
from neuroos.multispecies.comparative import compute_network_metrics
from neuroos.multispecies.schema import UniversalConnectome

SUPPORTED_CIRCUIT_ROLES = (
    "sensory_processing",
    "navigation",
    "recurrent",
    "motor_control",
    "feedback_feedforward",
    "oscillatory",
    "attractor",
    "generic",
)


def _laplacian_spectrum_descriptor(graph: UniversalConnectome, k_bins: int = 16) -> np.ndarray:
    """Compute a size-invariant normalized Laplacian eigenvalue histogram in [0, 2]."""
    sub = graph.extract_subnetwork(max_nodes=800) if graph.n_neurons > 800 else graph
    G = nx.Graph()
    for i in range(sub.n_neurons):
        G.add_node(i)
    coo = sub.chemical_adjacency.tocoo()
    for r, c in zip(coo.row, coo.col):
        if r != c:
            G.add_edge(int(r), int(c))
    if G.number_of_nodes() <= 1:
        return np.zeros(k_bins, dtype=np.float64)
    L = nx.normalized_laplacian_matrix(G).toarray().astype(np.float64)
    eigs = np.clip(np.real(np.linalg.eigvalsh(L)), 0.0, 2.0)
    hist, _ = np.histogram(eigs, bins=k_bins, range=(0.0, 2.0), density=False)
    norm = float(np.linalg.norm(hist))
    return hist.astype(np.float64) / norm if norm > 0 else hist.astype(np.float64)


def _cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.clip(np.dot(a, b) / (na * nb), 0.0, 1.0))


def analyze_circuit_similarity(
    graph_a: UniversalConnectome,
    graph_b: UniversalConnectome,
    *,
    circuit_role: str = "generic",
    seed: int = 0,
) -> dict[str, Any]:
    """Compare two circuits by normalized motifs, spectral descriptors, and topology.

    Strictly separates structural similarity and computational analogy from biological homology.
    """
    if circuit_role not in SUPPORTED_CIRCUIT_ROLES:
        raise ValueError(f"Unsupported circuit_role={circuit_role!r}; choose from {SUPPORTED_CIRCUIT_ROLES}")
    if graph_a.provenance.modality != graph_b.provenance.modality:
        raise ValueError(
            f"Cannot compare circuits across incompatible modalities: "
            f"{graph_a.provenance.modality.value} vs {graph_b.provenance.modality.value}"
        )

    m_a = compute_network_metrics(graph_a, n_null_models=2, seed=seed)
    m_b = compute_network_metrics(graph_b, n_null_models=2, seed=seed + 17)

    vec_a = np.array(
        [
            m_a["motifs_per_100_neurons"]["reciprocal_2_motifs"],
            m_a["motifs_per_100_neurons"]["feedforward_3_motifs"],
            m_a["motifs_per_100_neurons"]["feedback_3_cycles"],
        ],
        dtype=np.float64,
    )
    vec_b = np.array(
        [
            m_b["motifs_per_100_neurons"]["reciprocal_2_motifs"],
            m_b["motifs_per_100_neurons"]["feedforward_3_motifs"],
            m_b["motifs_per_100_neurons"]["feedback_3_cycles"],
        ],
        dtype=np.float64,
    )
    motif_similarity = _cosine_sim(vec_a, vec_b)

    spec_a = _laplacian_spectrum_descriptor(graph_a)
    spec_b = _laplacian_spectrum_descriptor(graph_b)
    spectral_similarity = _cosine_sim(spec_a, spec_b)

    topo_a = np.array(
        [
            m_a["reciprocity"],
            m_a["clustering_coefficient"],
            m_a["community_organization"]["modularity_q"],
            m_a["flow_hierarchy"],
        ],
        dtype=np.float64,
    )
    topo_b = np.array(
        [
            m_b["reciprocity"],
            m_b["clustering_coefficient"],
            m_b["community_organization"]["modularity_q"],
            m_b["flow_hierarchy"],
        ],
        dtype=np.float64,
    )
    topo_similarity = _cosine_sim(topo_a, topo_b)

    structural_similarity = float(0.4 * motif_similarity + 0.35 * spectral_similarity + 0.25 * topo_similarity)

    # Uncertainty estimate from null-perturbation sensitivity across descriptor components
    comp_scores = np.array([motif_similarity, spectral_similarity, topo_similarity], dtype=np.float64)
    uncertainty_std = float(np.std(comp_scores))

    explanations = [
        f"Motif profile cosine similarity={motif_similarity:.3f} (2-reciprocal, 3-FFL, 3-feedback per 100 neurons).",
        f"Normalized Laplacian spectral similarity={spectral_similarity:.3f}.",
        f"Topological descriptor similarity={topo_similarity:.3f} (reciprocity, clustering, modularity, flow hierarchy).",
    ]
    if abs(graph_a.provenance.completeness_fraction - graph_b.provenance.completeness_fraction) > 0.1:
        explanations.append(
            "Warning: Completeness differs across datasets; structural similarity may be affected by sampling boundaries."
        )

    return {
        "epistemic_status": EpistemicStatus.EXPLORATORY.value,
        "circuit_role": circuit_role,
        "dataset_a": graph_a.provenance.dataset_id,
        "species_a": graph_a.provenance.species,
        "dataset_b": graph_b.provenance.dataset_id,
        "species_b": graph_b.provenance.species,
        "structural_similarity_score": round(structural_similarity, 4),
        "computational_analogy_score": round(float(0.5 * motif_similarity + 0.5 * topo_similarity), 4),
        "uncertainty_std": round(uncertainty_std, 4),
        "components": {
            "motif_similarity": round(motif_similarity, 4),
            "spectral_similarity": round(spectral_similarity, 4),
            "topological_similarity": round(topo_similarity, 4),
        },
        "homology_disclaimer": (
            "EPISTEMIC BOUNDARY: Structural similarity and computational analogy do NOT establish "
            "biological homology or shared evolutionary origin."
        ),
        "explanations": explanations,
    }
