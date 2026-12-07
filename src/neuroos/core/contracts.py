"""Shared data contracts and epistemic provenance types for NeuroOS."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

import numpy as np
import pandas as pd
import scipy.sparse as sp


class EpistemicStatus(str, Enum):
    """Explicit scientific status tag required on all NeuroOS outputs."""

    ESTABLISHED_V2 = "ESTABLISHED_V2"
    V3_AUDIT = "V3_AUDIT"
    CONFIRMATORY_PASSED = "CONFIRMATORY_PASSED"
    CONFIRMATORY_FAILED = "CONFIRMATORY_FAILED"
    EXPLORATORY = "EXPLORATORY"
    IN_SILICO_CAUSAL = "IN_SILICO_CAUSAL"


@dataclass(frozen=True)
class ConnectomeGraph:
    """Standardized connectome subnetwork representation across all six modules."""

    version: str
    fly_id: str
    pipeline: str
    detector: str
    threshold: int
    release: str
    neurons: pd.DataFrame
    adjacency: sp.csr_matrix
    signs: np.ndarray
    spectral_radius: float = 0.9
    angles: np.ndarray | None = None
    concentration: np.ndarray | None = None
    checksum: str = ""

    @property
    def n_neurons(self) -> int:
        return int(self.neurons.shape[0])

    @property
    def n_edges(self) -> int:
        return int(self.adjacency.nnz)

    def family_masks(self) -> dict[str, np.ndarray]:
        """Return boolean masks for the ER, PEN, and EPG model ports (EPG includes EPGt, matching ChessFly)."""
        types = self.neurons["type"].astype(str)
        grp = types.str.extract(r"^(EPG|PEN|PEG|Delta7|ER)")[0].fillna("OTHER").to_numpy()
        return {
            "ER": (grp == "ER").astype(np.float64),
            "PEN": (grp == "PEN").astype(np.float64),
            "EPG": (grp == "EPG").astype(np.float64),
        }

    def type_ids(self) -> tuple[np.ndarray, list[str]]:
        """Return integer cell-type indices and ordered unique type names."""
        types = self.neurons["type"].astype(str).tolist()
        unique_types = sorted(set(types))
        lookup = {t: i for i, t in enumerate(unique_types)}
        return np.array([lookup[t] for t in types], dtype=np.int64), unique_types

    def signed_normalized_matrix(self) -> np.ndarray:
        """Compute W0 = kappa * diag(s) * C scaled to target spectral radius."""
        counts = self.adjacency.toarray().astype(np.float64)
        signed = counts * self.signs[:, None]
        max_eig = float(np.abs(np.linalg.eigvals(signed)).max())
        if max_eig <= 0:
            return signed
        return signed * (self.spectral_radius / max_eig)


@dataclass(frozen=True)
class CircuitParams:
    """Trained or refitted parameters for a connectome rate network."""

    source_version: str
    gain_type: str
    seed: int
    noise_level: float
    g: np.ndarray
    Wc: np.ndarray
    bc: np.ndarray
    bv: np.ndarray
    R: np.ndarray
    r: np.ndarray
    epistemic_tag: EpistemicStatus = EpistemicStatus.EXPLORATORY


@dataclass(frozen=True)
class SimResult:
    """Simulation output across headings and time steps."""

    headings: np.ndarray
    decoded_theta: np.ndarray
    epg_activity: np.ndarray
    bump_amplitude_ratio: np.ndarray
    error_40: float
    error_200: float | None
    readout_amp_ratio_flag: np.ndarray
    diverged_mask: np.ndarray
    bump_lost_mask: np.ndarray | None = None
    bump_lost_definition: str = "chessfly_epg_norm_vs_settled_ring"
    epistemic_tag: EpistemicStatus = EpistemicStatus.EXPLORATORY


@dataclass(frozen=True)
class ProvenanceManifest:
    """Immutable provenance record for reproducible NeuroOS execution."""

    run_id: str
    module: str
    epistemic_status: EpistemicStatus
    git_sha: str
    inputs: dict[str, str]
    seeds: dict[str, int]
    hyperparameters: dict[str, Any]
    metrics: dict[str, Any]
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    git_dirty: bool = False
    python_version: str = ""
    platform: str = ""
    package_versions: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["epistemic_status"] = self.epistemic_status.value
        return payload
