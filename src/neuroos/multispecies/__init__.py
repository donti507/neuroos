"""NeuroOS Phase 5I Multi-Species Connectome & Comparative Neuroscience Package."""

from neuroos.multispecies.adapters import (
    CElegansAdapter,
    DrosophilaAdapter,
    HumanCorticalAdapter,
    MouseCorticalAdapter,
    MultiSpeciesAdapter,
    ZebrafishAdapter,
    load_species_dataset,
)
from neuroos.multispecies.circuit_analogy import SUPPORTED_CIRCUIT_ROLES, analyze_circuit_similarity
from neuroos.multispecies.comparative import compare_connectomes, compute_network_metrics
from neuroos.multispecies.large_data import (
    DatasetCacheManager,
    ResourceBudgetConfig,
    load_mmap_array,
    save_mmap_array,
    stream_tabular_chunks,
    verify_sha256,
)
from neuroos.multispecies.registry import SPECIES_DATASET_REGISTRY, list_registered_datasets
from neuroos.multispecies.schema import (
    ModalityType,
    SpeciesProvenance,
    UniversalConnectome,
    convert_coordinates,
    normalize_neuron_table,
    parse_swc_text,
)
from neuroos.multispecies.simulation import (
    SPECIES_SIM_PRESETS,
    get_multispecies_capability_matrix,
    run_multispecies_simulation,
)

__all__ = [
    "CElegansAdapter",
    "DatasetCacheManager",
    "DrosophilaAdapter",
    "HumanCorticalAdapter",
    "ModalityType",
    "MouseCorticalAdapter",
    "MultiSpeciesAdapter",
    "ResourceBudgetConfig",
    "SPECIES_DATASET_REGISTRY",
    "SPECIES_SIM_PRESETS",
    "SUPPORTED_CIRCUIT_ROLES",
    "SpeciesProvenance",
    "UniversalConnectome",
    "ZebrafishAdapter",
    "analyze_circuit_similarity",
    "compare_connectomes",
    "compute_network_metrics",
    "convert_coordinates",
    "get_multispecies_capability_matrix",
    "list_registered_datasets",
    "load_mmap_array",
    "load_species_dataset",
    "normalize_neuron_table",
    "parse_swc_text",
    "run_multispecies_simulation",
    "save_mmap_array",
    "stream_tabular_chunks",
    "verify_sha256",
]
