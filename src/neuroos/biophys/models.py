"""Standardized biological simulation schemas, units, capability levels, and solver enums."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CapabilityLevel(str, Enum):
    ANATOMICALLY_INDEXED = "anatomically_indexed"
    CONNECTIVITY_AVAILABLE = "connectivity_available"
    COMPUTATIONALLY_SIMULATABLE = "computationally_simulatable"
    EXPLORATORY_BIOLOGICAL_MODEL = "exploratory_biological_model"
    EXPERIMENTALLY_CALIBRATED = "experimentally_calibrated"
    INDEPENDENTLY_VALIDATED = "independently_validated"


NeuronModelType = Literal["rate", "lif", "adex", "izhikevich", "hodgkin_huxley"]
SolverType = Literal["euler", "exp_euler", "rk4"]
SynapseMode = Literal["current", "conductance"]


class StimulusSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["constant", "pulse", "ramp", "sinusoid"] = "constant"
    amplitude: float = 1.5  # nA (or dimensionless drive for rate)
    start_ms: float = 0.0
    end_ms: float = 1000.0
    freq_hz: float = 10.0
    target_indices: list[int] | None = None


class SimulationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_version: str = "fafb"
    n_neurons: int | None = None  # None -> use connectome size; int -> synthetic/subset
    model_type: NeuronModelType = "lif"
    solver: SolverType = "euler"
    synapse_mode: SynapseMode = "current"
    dt_ms: float = Field(0.5, gt=0.005, le=5.0)
    duration_ms: float = Field(100.0, gt=0.5, le=5000.0)
    delay_ms: float = Field(1.0, ge=0.0, le=25.0)
    weight_scale: float = Field(0.05, ge=0.0, le=50.0)
    noise_std: float = Field(0.0, ge=0.0, le=10.0)
    seed: int = Field(0, ge=0)
    device: Literal["auto", "cpu", "cuda"] = "auto"
    precision: Literal["float32", "float64"] = "float64"
    record_indices: list[int] | None = None
    max_record_neurons: int = Field(32, ge=1, le=512)
    chunk_steps: int = Field(200, ge=10, le=10000)
    round_traces: bool = True
    stimulus: StimulusSpec = Field(default_factory=StimulusSpec)
    # Biophysical parameters (standard textbook defaults; NOT fly-calibrated)
    tau_m_ms: float = Field(20.0, gt=0.1, le=200.0)
    v_rest_mv: float = -65.0
    v_reset_mv: float = -65.0
    v_thresh_mv: float = -50.0
    r_m_mohm: float = Field(10.0, gt=0.1, le=500.0)
    t_ref_ms: float = Field(2.0, ge=0.0, le=20.0)
    tau_syn_ms: float = Field(5.0, gt=0.1, le=100.0)
    e_exc_mv: float = 0.0
    e_inh_mv: float = -80.0
    # AdEx extras
    delta_t_mv: float = 2.0
    v_peak_mv: float = 0.0
    a_adapt: float = 0.01
    b_adapt: float = 0.5
    tau_w_ms: float = 100.0


def estimate_simulation_resources(
    *,
    n_neurons: int,
    n_edges: int,
    n_steps: int,
    delay_steps: int,
    precision: str = "float64",
    n_recorded: int = 32,
) -> dict[str, Any]:
    """Estimate RAM/VRAM requirements before launching large-scale simulations."""
    bytes_per_float = 8 if precision == "float64" else 4
    state_bytes = n_neurons * 6 * bytes_per_float
    delay_bytes = n_neurons * max(1, delay_steps + 1) * bytes_per_float
    sparse_bytes = n_edges * (bytes_per_float + 8)
    trace_bytes = min(n_neurons, n_recorded) * n_steps * bytes_per_float
    total_mb = (state_bytes + delay_bytes + sparse_bytes + trace_bytes) / (1024 * 1024)
    return {
        "n_neurons": n_neurons,
        "n_edges": n_edges,
        "n_steps": n_steps,
        "estimated_memory_mb": round(total_mb, 3),
        "vram_budget_mb": 8192.0,
        "fits_rtx5070_8gb": total_mb < 6144.0,
    }
