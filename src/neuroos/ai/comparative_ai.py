"""Species-aware comparative AI assistant and hypothesis helpers (Phase 5I Track K)."""

from __future__ import annotations

from typing import Any

from neuroos.ai.evidence import detect_cross_species_overgeneralization
from neuroos.core.contracts import EpistemicStatus
from neuroos.multispecies.registry import SPECIES_DATASET_REGISTRY


def run_comparative_ai_query(
    *,
    query: str,
    dataset_ids: list[str],
    target_species: str | None = None,
) -> dict[str, Any]:
    """Answer a species-aware comparative neuroscience query with strict dataset provenance."""
    datasets_meta = []
    for ds_id in dataset_ids:
        prov = SPECIES_DATASET_REGISTRY.get(ds_id)
        if prov is None:
            raise KeyError(f"Unknown dataset_id={ds_id!r} in comparative AI query")
        datasets_meta.append(prov.to_dict())

    modalities = {d["modality"] for d in datasets_meta}
    species_list = [d["species"] for d in datasets_meta]
    overgen = detect_cross_species_overgeneralization(
        claim=query,
        source_species=species_list[0] if species_list else "unknown",
        target_species=target_species,
        cross_species_validated=False,
    )

    claims = [
        {
            "statement": f"Dataset '{d['dataset_id']}' ({d['species']}, specimen={d['specimen_id']}) uses modality '{d['modality']}' in coordinate space '{d['coordinate_system']}' ({d['coordinate_units']}).",
            "species": d["species"],
            "specimen_id": d["specimen_id"],
            "dataset_id": d["dataset_id"],
            "modality": d["modality"],
            "completeness_fraction": d["completeness_fraction"],
            "limitations": d["limitations"],
        }
        for d in datasets_meta
    ]

    warnings: list[str] = []
    if len(modalities) > 1:
        warnings.append(
            f"Cross-modality datasets selected ({', '.join(sorted(modalities))}): structural comparisons must not treat different modalities as interchangeable."
        )
    if overgen["overgeneralization_detected"]:
        warnings.extend(overgen["reasons"])

    return {
        "epistemic_status": EpistemicStatus.EXPLORATORY.value,
        "query": query,
        "claims": claims,
        "overgeneralization_audit": overgen,
        "warnings": warnings,
        "summary": (
            f"Evaluated {len(datasets_meta)} dataset(s) across {', '.join(sorted(set(species_list)))}. "
            "Every claim is scoped to its exact species, specimen, reconstruction version, and modality."
        ),
    }
