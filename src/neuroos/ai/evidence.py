"""Track J: NeuroEvidence scientific reliability, Holm-Bonferroni correction, and anti-promotion gates."""

from __future__ import annotations

from typing import Any

import numpy as np


def holm_bonferroni(p_values: list[float], alpha: float = 0.05) -> list[dict[str, Any]]:
    """Apply exact Holm-Bonferroni step-down multiple-comparison correction."""
    m = len(p_values)
    if m == 0:
        return []
    order = np.argsort(p_values)
    adjusted = np.zeros(m, dtype=np.float64)
    running_max = 0.0
    for rank, idx in enumerate(order):
        adj = min(1.0, float(p_values[int(idx)]) * (m - rank))
        running_max = max(running_max, adj)
        adjusted[int(idx)] = running_max
    return [
        {
            "index": i,
            "raw_p": float(p_values[i]),
            "holm_adjusted_p": round(float(adjusted[i]), 6),
            "reject_null": bool(adjusted[i] < alpha),
        }
        for i in range(m)
    ]


def evaluate_scientific_reliability(
    *,
    claim: str,
    epistemic_tag: str,
    n_animals: int | None = None,
    n_seeds: int = 1,
    effect_size: float | None = None,
    p_values: list[float] | None = None,
    has_negative_control: bool = False,
    cross_reconstruction_tested: bool = False,
    leakage_checked: bool = True,
) -> dict[str, Any]:
    """Audit a scientific claim against Phase 3 & Phase 5G/5H epistemic standards."""
    warnings: list[str] = []
    blockers: list[str] = []

    if n_animals is not None and n_animals < 8:
        warnings.append(
            f"n_animals={n_animals} (< 8): under Fix B exact animal-level sign-flip, K=4 has min achievable p=0.0625."
        )
    if n_animals is None and n_seeds > 1:
        warnings.append("Multiple simulation seeds do NOT constitute independent biological animals.")
    if not has_negative_control:
        warnings.append("No matched random/negative control reported.")
    if not cross_reconstruction_tested:
        warnings.append("Cross-reconstruction robustness not yet evaluated.")
    if not leakage_checked:
        blockers.append("Train/validation leakage check missing.")

    # Anti-promotion gate: never auto-promote exploratory / in-silico results to confirmatory
    allowed_strong = epistemic_tag in {"ESTABLISHED_V2", "CONFIRMATORY_PASSED"} and len(blockers) == 0
    if epistemic_tag in {"EXPLORATORY", "IN_SILICO_CAUSAL", "exploratory_biological_model"}:
        blockers.append(
            f"Epistemic status {epistemic_tag!r} cannot be promoted to confirmatory biological evidence; "
            "statistical significance does not imply biological importance."
        )

    holm = holm_bonferroni(p_values) if p_values else []
    return {
        "claim": claim,
        "epistemic_tag": epistemic_tag,
        "confirmatory_eligible": allowed_strong,
        "effect_size": effect_size,
        "holm_bonferroni": holm,
        "warnings": warnings,
        "promotion_blockers": blockers,
        "phase3_audit_reminder": "Preregistration v2 H2 & H3 failed confirmatory criteria; keep exploratory findings clearly separated.",
    }
