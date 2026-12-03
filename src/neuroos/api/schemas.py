"""Strict Pydantic v2 schemas for the versioned NeuroOS REST API (/api/v1)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ValidationTier = Literal["validated_parity", "in_silico_causal", "exploratory"]
DeviceChoice = Literal["auto", "cpu", "cuda"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorEnvelope(BaseModel):
    error_code: str
    message: str
    detail: str | None = None
    epistemic_note: str | None = None


class DatasetSummary(BaseModel):
    version: str
    fly_id: str
    pipeline: str
    detector: str
    threshold: int
    release: str
    n_neurons: int
    n_edges: int
    total_synapses: int
    checksum: str


class DatasetDetail(DatasetSummary):
    family_counts: dict[str, int]
    epistemic_tag: str = "ESTABLISHED_V2"


class TwinRequest(StrictModel):
    version: str = Field(..., min_length=1)
    target_version: str | None = None
    seed: int = Field(0, ge=0)
    noise_level: float = Field(0.0, ge=0.0)
    steps: int = Field(40, gt=5, le=2000)
    n_headings: int = Field(64, ge=4, le=360)
    scale: float = Field(1.0, gt=0.0, le=5.0)
    use_sparse: bool = True
    device: DeviceChoice = "auto"
    include_trajectory: bool = False


class TwinResponse(BaseModel):
    version: str
    target_version: str | None
    error_40: float
    error_200: float | None
    bump_lost_fraction: float
    bump_lost_definition: str
    readout_amp_ratio_flag_fraction: float
    device_used: str
    epistemic_tag: str
    validation_tier: ValidationTier = "validated_parity"
    is_validated_capability: bool = True
    is_simulated_activity: bool = True
    trajectory: dict[str, Any] | None = None
    cache_hit: bool = False
    provenance: dict[str, Any]


class TrustRequest(StrictModel):
    source: str = Field(..., min_length=1)
    target: str = Field(..., min_length=1)
    s: float = Field(0.02, gt=0.0, le=1.0)
    seed: int = Field(0, ge=0)
    include_diagnostics: bool = False


class TrustResponse(BaseModel):
    source: str
    target: str
    wiring_map_distance: float
    h1_valid: bool
    m1_z_theta_mean: float
    m5_regimes: list[str]
    diagnostics: dict[str, Any] | None = None
    epistemic_tag: str = "EXPLORATORY"
    validation_tier: ValidationTier = "exploratory"
    is_validated_capability: bool = False
    capability_note: str = (
        "wiring_map_distance is ESTABLISHED_V2; H1/M1/M5 drift predictors are EXPLORATORY "
        "pending preregistered fresh-seed confirmation."
    )
    cache_hit: bool = False
    provenance: dict[str, Any]


class CausalRequest(StrictModel):
    version: str = Field(..., min_length=1)
    target_prefix: str = Field("Delta7", min_length=1)
    seed: int = Field(0, ge=0)
    steps: int = Field(40, gt=5, le=500)
    n_headings: int = Field(32, ge=4, le=180)
    n_random_controls: int = Field(0, ge=0, le=10)


class CausalResponse(BaseModel):
    version: str
    target_prefix: str
    n_silenced: int
    pre_error_40: float
    post_error_40: float
    pre_error_200: float | None
    post_error_200: float | None
    random_control_error_40_mean: float | None = None
    excess_error_40_vs_random: float | None = None
    pre_geometry: dict[str, Any]
    post_geometry: dict[str, Any]
    silenced_indices: list[int] | None = None
    epistemic_tag: str = "IN_SILICO_CAUSAL"
    validation_tier: ValidationTier = "in_silico_causal"
    is_validated_capability: bool = False
    disclaimer: str
    cache_hit: bool = False
    provenance: dict[str, Any]


class ProofRequest(StrictModel):
    version: str = Field(..., min_length=1)
    release_b: str | None = None
    seed: int = Field(0, ge=0)
    n_headings: int = Field(16, ge=4, le=64)


class ProofResponse(BaseModel):
    version: str
    top_edges: list[dict[str, Any]]
    release_diff: dict[str, Any] | None = None
    epistemic_tag: str = "EXPLORATORY"
    validation_tier: ValidationTier = "exploratory"
    is_validated_capability: bool = False
    capability_note: str = "Synapse drift sensitivity ranking is EXPLORATORY; release_diff is V3_AUDIT."
    cache_hit: bool = False
    provenance: dict[str, Any]


class ExperimentCandidate(StrictModel):
    name: str = Field(..., min_length=1)
    n_flies: int = Field(..., ge=1)
    networks_per_fly: int = Field(..., ge=1)
    tau_fly: float = Field(..., ge=0.0)
    sigma_net: float = Field(..., ge=0.0)
    prior_sd: float = Field(1.0, gt=0.0)


class ExperimentRequest(StrictModel):
    candidates: list[ExperimentCandidate] = Field(..., min_length=1)


class ExperimentResponse(BaseModel):
    ranked_designs: list[dict[str, Any]]
    epistemic_tag: str = "EXPLORATORY"
    validation_tier: ValidationTier = "exploratory"
    is_validated_capability: bool = False
    cache_hit: bool = False
    provenance: dict[str, Any]


class ReproduceResponse(BaseModel):
    parity: dict[str, Any]
    epistemic_tag: str = "ESTABLISHED_V2"
    validation_tier: ValidationTier = "validated_parity"
    is_validated_capability: bool = True
    provenance: dict[str, Any]


class JobSubmitRequest(StrictModel):
    module: Literal["twin", "trust", "causal", "proof", "experiment", "reproduce"]
    payload: dict[str, Any] = Field(default_factory=dict)


class JobStatusResponse(BaseModel):
    job_id: str
    module: str
    status: Literal["queued", "running", "succeeded", "failed"]
    created_at_utc: str
    completed_at_utc: str | None = None
    cache_hit: bool = False
    result: dict[str, Any] | None = None
    error: ErrorEnvelope | None = None
