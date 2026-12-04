"""Universal multi-species biological simulation supporting chemical + gap-junction coupling (Track J)."""

from __future__ import annotations

from typing import Any

import numpy as np

from neuroos.biophys.models import CapabilityLevel
from neuroos.core.contracts import EpistemicStatus
from neuroos.multispecies.schema import ModalityType, UniversalConnectome

SPECIES_SIM_PRESETS: dict[str, dict[str, Any]] = {
    "drosophila_lif": {
        "species": "Drosophila melanogaster",
        "tau_m_ms": 20.0,
        "v_rest_mv": -55.0,
        "v_thresh_mv": -40.0,
        "v_reset_mv": -55.0,
        "r_m_mohm": 40.0,
        "gap_junction_conductance": 0.0,
        "capability_level": CapabilityLevel.EXPLORATORY_BIOLOGICAL_MODEL.value,
        "calibration_note": "Generic Drosophila LIF parameters; NOT experimentally calibrated unless using ChessFly rate-model parity.",
    },
    "celegans_gap_lif": {
        "species": "Caenorhabditis elegans",
        "tau_m_ms": 25.0,
        "v_rest_mv": -60.0,
        "v_thresh_mv": -42.0,
        "v_reset_mv": -58.0,
        "r_m_mohm": 80.0,
        "gap_junction_conductance": 0.08,
        "capability_level": CapabilityLevel.EXPLORATORY_BIOLOGICAL_MODEL.value,
        "calibration_note": "Exploratory C. elegans LIF + electrical gap-junction model; NOT patch-clamp calibrated.",
    },
    "mouse_cortex_lif": {
        "species": "Mus musculus",
        "tau_m_ms": 18.0,
        "v_rest_mv": -70.0,
        "v_thresh_mv": -50.0,
        "v_reset_mv": -65.0,
        "r_m_mohm": 25.0,
        "gap_junction_conductance": 0.01,
        "capability_level": CapabilityLevel.EXPLORATORY_BIOLOGICAL_MODEL.value,
        "calibration_note": "Generic cortical LIF parameters; requires Allen Cell Types fitting for specimen calibration.",
    },
    "human_cortex_lif": {
        "species": "Homo sapiens",
        "tau_m_ms": 22.0,
        "v_rest_mv": -70.0,
        "v_thresh_mv": -50.0,
        "v_reset_mv": -65.0,
        "r_m_mohm": 30.0,
        "gap_junction_conductance": 0.01,
        "capability_level": CapabilityLevel.EXPLORATORY_BIOLOGICAL_MODEL.value,
        "calibration_note": "Generic human cortical LIF parameters; partial H01 volume cannot represent whole-brain dynamics.",
    },
}


def run_multispecies_simulation(
    graph: UniversalConnectome,
    *,
    duration_ms: float = 100.0,
    dt_ms: float = 0.5,
    delay_ms: float = 1.0,
    weight_scale: float = 0.05,
    gap_junction_conductance: float | None = None,
    stimulus_amplitude_na: float = 0.8,
    stimulus_indices: list[int] | None = None,
    ablation_indices: list[int] | None = None,
    species_preset: str | None = None,
    seed: int = 0,
) -> dict[str, Any]:
    """Simulate a UniversalConnectome with directed chemical synapses and electrical gap junctions."""
    if graph.provenance.modality != ModalityType.MICROSCOPIC_SYNAPTIC:
        raise ValueError(
            f"Cannot run synaptic network simulation on modality '{graph.provenance.modality.value}'. "
            "Requires MICROSCOPIC_SYNAPTIC connectivity."
        )

    preset_cfg = SPECIES_SIM_PRESETS.get(species_preset or "", {})
    tau_m = float(preset_cfg.get("tau_m_ms", 20.0))
    v_rest = float(preset_cfg.get("v_rest_mv", -65.0))
    v_thresh = float(preset_cfg.get("v_thresh_mv", -50.0))
    v_reset = float(preset_cfg.get("v_reset_mv", -65.0))
    r_m = float(preset_cfg.get("r_m_mohm", 20.0))
    g_gap = float(
        gap_junction_conductance
        if gap_junction_conductance is not None
        else preset_cfg.get("gap_junction_conductance", 0.05 if graph.n_electrical_edges > 0 else 0.0)
    )

    n = graph.n_neurons
    n_steps = max(2, int(round(duration_ms / dt_ms)))
    delay_steps = max(1, int(round(delay_ms / dt_ms)))

    signs = graph.neurons["nt_sign"].to_numpy(np.float64)
    signs = np.where(signs == 0.0, 1.0, signs)
    chem_w = graph.chemical_adjacency.multiply(signs[:, None]).T.tocsr() * weight_scale
    elec_w = graph.electrical_adjacency.tocsr()

    active_mask = np.ones(n, dtype=bool)
    if ablation_indices:
        for idx in ablation_indices:
            if 0 <= idx < n:
                active_mask[idx] = False

    I_ext = np.zeros((n_steps, n), dtype=np.float64)
    if stimulus_indices is None:
        I_ext[:] = stimulus_amplitude_na
    else:
        valid = [i for i in stimulus_indices if 0 <= i < n]
        if valid:
            I_ext[:, valid] = stimulus_amplitude_na

    rng = np.random.default_rng(seed)
    V = np.full(n, v_rest, dtype=np.float64) + rng.normal(0.0, 0.2, size=n)
    spike_buf = np.zeros((delay_steps + 1, n), dtype=np.float64)
    spike_counts = np.zeros(n, dtype=np.int64)
    rec_idx = np.arange(min(n, 32), dtype=np.int64)
    v_trace = np.zeros((n_steps, rec_idx.size), dtype=np.float64)

    deg_elec = np.asarray(elec_w.sum(axis=1)).ravel()

    for t in range(n_steps):
        delayed = spike_buf[t % (delay_steps + 1)]
        I_chem = chem_w @ delayed
        # Electrical gap junction: I_gap_i = g_gap * sum_j E_ij (V_j - V_i)
        if g_gap > 0.0 and elec_w.nnz > 0:
            I_gap = g_gap * ((elec_w @ V) - deg_elec * V)
        else:
            I_gap = 0.0

        I_tot = I_ext[t] + I_chem + I_gap
        dV = (-(V - v_rest) + r_m * I_tot) / tau_m
        V = V + dt_ms * dV
        V[~active_mask] = v_rest

        spiked = (V >= v_thresh) & active_mask
        if np.any(spiked):
            V[spiked] = v_reset
            spike_counts[spiked] += 1
        spike_buf[(t + delay_steps) % (delay_steps + 1)] = spiked.astype(np.float64)
        v_trace[t] = V[rec_idx]

    dur_s = (n_steps * dt_ms) / 1000.0
    rates_hz = spike_counts / max(dur_s, 1e-6)
    return {
        "epistemic_status": EpistemicStatus.IN_SILICO_CAUSAL.value if ablation_indices else EpistemicStatus.EXPLORATORY.value,
        "capability_level": preset_cfg.get("capability_level", CapabilityLevel.COMPUTATIONALLY_SIMULATABLE.value),
        "calibration_note": preset_cfg.get(
            "calibration_note",
            "Generic exploratory LIF + gap-junction simulation; not experimentally calibrated.",
        ),
        "dataset_id": graph.provenance.dataset_id,
        "species": graph.provenance.species,
        "n_neurons": n,
        "n_steps": n_steps,
        "dt_ms": dt_ms,
        "gap_junction_conductance": g_gap,
        "total_spikes": int(np.sum(spike_counts)),
        "mean_firing_rate_hz": round(float(np.mean(rates_hz)), 4),
        "max_firing_rate_hz": round(float(np.max(rates_hz)) if rates_hz.size else 0.0, 4),
        "ablation_count": len(ablation_indices or []),
        "time_ms": [round(t * dt_ms, 2) for t in range(n_steps)],
        "sample_voltages_mv": np.round(v_trace, 3).tolist(),
    }


def get_multispecies_capability_matrix() -> list[dict[str, Any]]:
    """Return strict separation of anatomical, connectivity, simulation, and validation status."""
    return [
        {
            "species": "Drosophila melanogaster",
            "dataset_id": "fafb",
            "anatomy": "Verified (433 CTSK skeletons + 78 FAFB14 meshes)",
            "connectivity": "Verified (433-neuron CX + 139,255 neuropil index)",
            "simulation": "ChessFly rate parity (ESTABLISHED_V2) + 5 BioLab models",
            "biological_validation": "46-case ConnectomeTwin parity + Fix A/B v3",
        },
        {
            "species": "Caenorhabditis elegans",
            "dataset_id": "celegans_cook2019_hermaphrodite",
            "anatomy": "WormAtlas coordinates / NemaNode 3D (when cached)",
            "connectivity": "Chemical + electrical gap junctions (requires local Cook2019/OpenWorm files)",
            "simulation": "Exploratory LIF + electrical gap-junction coupling",
            "biological_validation": "Unvalidated biophysically (generic parameters)",
        },
        {
            "species": "Danio rerio",
            "dataset_id": "zebrafish_zbrain_6dpf",
            "anatomy": "Z-Brain 6 dpf mesoscopic region atlas (when cached)",
            "connectivity": "Not single-synapse EM (mesoscopic / functional only)",
            "simulation": "Blocked for synaptic simulation (wrong modality)",
            "biological_validation": "Blocked",
        },
        {
            "species": "Mus musculus",
            "dataset_id": "mouse_microns_minnie65",
            "anatomy": "Bounded cortical subnetwork + Allen SWC (when cached)",
            "connectivity": "Partial V1/LM/RL cortical volume only (requires local cache)",
            "simulation": "Exploratory bounded subnetwork LIF",
            "biological_validation": "Unvalidated at circuit level",
        },
        {
            "species": "Homo sapiens",
            "dataset_id": "human_h01_temporal_cortex",
            "anatomy": "Bounded 1 mm3 temporal cortex (when cached)",
            "connectivity": "Partial surgical temporal cortex only (NEVER whole-brain)",
            "simulation": "Exploratory bounded cortical subnetwork LIF",
            "biological_validation": "Unvalidated",
        },
    ]
