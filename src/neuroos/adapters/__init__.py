"""neuroos.adapters: Non-vendored external model adapters."""

from neuroos.adapters.lif_shiu import (
    DEFAULT_SHIU_DIR,
    SHIU_PINNED_COMMIT,
    SHIU_REPO_URL,
    ShiuCircuitSpec,
    fetch_shiu,
    filter_stim_ids_for_completeness,
    load_stimulus_ids,
    resolve_shiu_dir,
    simulate_shiu_lif,
)

__all__ = [
    "DEFAULT_SHIU_DIR",
    "SHIU_PINNED_COMMIT",
    "SHIU_REPO_URL",
    "ShiuCircuitSpec",
    "fetch_shiu",
    "filter_stim_ids_for_completeness",
    "load_stimulus_ids",
    "resolve_shiu_dir",
    "simulate_shiu_lif",
]
