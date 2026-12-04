"""Track C: Structured, falsifiable Hypothesis Engine with transparent multi-criteria ranking."""

from __future__ import annotations

from typing import Any

HYPOTHESIS_TEMPLATES: list[dict[str, Any]] = [
    {
        "hypothesis_id": "H_COMPASS_DELTA7_GAIN",
        "domain": "circuit_functionality",
        "scientific_question": "Does Delta7 inhibitory feedback stabilize heading bump amplitude against excitatory PEN_b drive?",
        "supporting_evidence": ["FAFB v783 433-neuron compass connectome", "Phase 5D Delta7 silencing increases 40-step hold error to 69.59 deg"],
        "proposed_mechanism": "Global Delta7 inhibition normalizes EPG ring activity and suppresses off-bump drift.",
        "null_hypothesis": "Targeted Delta7 silencing produces no excess heading error beyond matched-count random neuron silencing.",
        "alternative_hypothesis": "Targeted Delta7 silencing causes structured bump collapse or excess drift relative to matched random controls.",
        "testable_prediction": "Delta7 silencing increases 40-step hold error and reduces Ripser H1 ring persistence relative to baseline.",
        "required_experiment": {"tool": "run_causal", "params": {"version": "fafb", "target_prefix": "Delta7", "n_random_controls": 3}},
        "expected_outcome_metric": "post_error_40 - pre_error_40 (deg) and Ripser H1 pass",
        "potential_confounders": ["Neuron count imbalance", "Uncalibrated global weight scale"],
        "falsification_criteria": "If Delta7 silencing error <= matched random control mean across seeds/reconstructions, reject specificity.",
        "scientific_limitations": "In-silico ablation in rate model; not experimentally confirmed biological causality.",
        "scores": {"evidence_support": 0.88, "falsifiability": 0.92, "compute_feasibility": 0.95, "novelty": 0.65},
    },
    {
        "hypothesis_id": "H_CROSS_RECON_DRIFT",
        "domain": "cross_reconstruction_discrepancy",
        "scientific_question": "Do wiring map differences between FAFB v783 and mCNS alter slow-subspace Jacobian stability?",
        "supporting_evidence": ["NeuroTrust FAFB vs mCNS wiring_map_distance = 0.136616", "Phase 3 Fix A depth-matched excess"],
        "proposed_mechanism": "Reconstruction-specific ER->EPG and Delta7 weight shifts perturb non-normal transient amplification.",
        "null_hypothesis": "FAFB and mCNS exhibit identical Jacobian spectral radii and 40-step hold errors.",
        "alternative_hypothesis": "FAFB and mCNS differ in non-normal transient amplification and slow-subspace drift.",
        "testable_prediction": "Non-normal Henrici metric and |lambda_1| differ between FAFB and mCNS.",
        "required_experiment": {"tool": "run_trust", "params": {"source": "fafb", "target": "mcns", "s": 0.02}},
        "expected_outcome_metric": "wiring_map_distance, |lambda_1|, henrici_relative",
        "potential_confounders": ["K=4 archived fly limit", "Different proofreading completeness"],
        "falsification_criteria": "If |lambda_1| and hold error match within 0.05 deg across both reconstructions, reject divergence.",
        "scientific_limitations": "H1/M1/M5 drift predictors remain EXPLORATORY pending K>=8 fresh animals.",
        "scores": {"evidence_support": 0.80, "falsifiability": 0.88, "compute_feasibility": 0.85, "novelty": 0.78},
    },
    {
        "hypothesis_id": "H_EI_OSCILLATION_BALANCE",
        "domain": "neural_oscillations",
        "scientific_question": "Does increasing synaptic weight scale in an E/I LIF compass network shift dominant LFP-proxy oscillation frequency?",
        "supporting_evidence": ["Phase 5G BioLab LIF simulation produces 31.25 Hz LFP-proxy oscillation"],
        "proposed_mechanism": "Stronger recurrent E-I feedback loops accelerate membrane-potential oscillation cycles.",
        "null_hypothesis": "Dominant Welch PSD frequency is invariant to recurrent weight_scale.",
        "alternative_hypothesis": "Dominant PSD frequency and population synchrony chi shift monotonically with weight_scale.",
        "testable_prediction": "Varying weight_scale from 0.02 to 0.15 changes dominant_oscillation_hz and synchrony_chi.",
        "required_experiment": {"tool": "biophys_simulate", "params": {"dataset_version": "fafb", "model_type": "lif", "duration_ms": 100.0}},
        "expected_outcome_metric": "dominant_oscillation_hz, synchrony_chi",
        "potential_confounders": ["Generic textbook LIF parameters", "LFP proxy != biological LFP"],
        "falsification_criteria": "If PSD peak remains flat across weight_scale sweep, reject recurrent-loop hypothesis.",
        "scientific_limitations": "Exploratory biophysical model; not calibrated to fly intracellular recordings.",
        "scores": {"evidence_support": 0.70, "falsifiability": 0.90, "compute_feasibility": 0.98, "novelty": 0.82},
    },
    {
        "hypothesis_id": "H_STDP_RATE_HOMEOSTASIS",
        "domain": "synaptic_plasticity",
        "scientific_question": "Does homeostatic synaptic scaling prevent runaway LTP under elevated presynaptic firing rates?",
        "supporting_evidence": ["Phase 5G Notebook 8 bounded STDP + STP + homeostasis (0.5 -> 0.5306)"],
        "proposed_mechanism": "Multiplicative rate-target scaling counteracts Hebbian potentiation when post rate exceeds target_rate_hz.",
        "null_hypothesis": "Mean synaptic weight saturates at w_max regardless of homeostatic scaling.",
        "alternative_hypothesis": "Homeostatic scaling stabilizes mean synaptic weight strictly below w_max.",
        "testable_prediction": "Mean weight converges inside (w_min, w_max) over 200 ms.",
        "required_experiment": {"tool": "biophys_plasticity", "params": {"duration_ms": 200.0, "neuromodulator_gain": 1.0}},
        "expected_outcome_metric": "final_mean_weight, bounded_within_limits",
        "potential_confounders": ["Short 200 ms horizon", "Hard weight clipping"],
        "falsification_criteria": "If weights hit w_max without stabilization, reject homeostatic regulation claim.",
        "scientific_limitations": "Generic plasticity rule; does not reproduce specific mushroom-body learning.",
        "scores": {"evidence_support": 0.72, "falsifiability": 0.85, "compute_feasibility": 0.99, "novelty": 0.68},
    },
]


def generate_and_rank_hypotheses(
    *,
    domain: str = "",
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Return structured, falsifiable hypotheses ranked by transparent weighted criteria."""
    w = weights or {"evidence_support": 0.35, "falsifiability": 0.30, "compute_feasibility": 0.20, "novelty": 0.15}
    items = [h for h in HYPOTHESIS_TEMPLATES if not domain or h["domain"] == domain]
    ranked = []
    for h in items:
        sc = sum(float(w.get(k, 0.0)) * float(h["scores"].get(k, 0.0)) for k in w)
        ranked.append({**h, "ranking_score": round(sc, 4)})
    ranked.sort(key=lambda x: -x["ranking_score"])
    return {
        "count": len(ranked),
        "weights_used": w,
        "ranking_disclaimer": "Ranking scores are transparent heuristic prioritization criteria, NOT calibrated probabilities of biological truth.",
        "hypotheses": ranked,
    }
