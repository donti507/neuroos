"""Connectome-error perturbation models returning perturbed CircuitData + provenance."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from neuroos.core.circuit import CircuitData, NeuronMatchResult, match_neurons

DISCLAIMER = "In-silico result; not biological evidence."
PARAMS_PATH = Path(__file__).resolve().parent / "perturb_params.json"


def load_perturb_params(path: str | Path | None = None) -> dict[str, Any]:
    """Load cited perturbation parameter table from perturb_params.json."""
    p = Path(path) if path is not None else PARAMS_PATH
    if not p.exists():
        raise FileNotFoundError(f"Perturbation parameter table not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class PerturbationProvenance:
    """Provenance record for a connectome-error perturbation."""

    name: str
    parameters: dict[str, Any]
    seed: int | None
    status: str = "EXPERIMENTAL"
    citation: str | None = None
    disclaimer: str = DISCLAIMER

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _resolve_swap_mapping(
    a: CircuitData,
    b: CircuitData,
    mapping: NeuronMatchResult | dict[str, str] | str | Path | None,
    *,
    default_by: str,
) -> tuple[dict[str, str], dict[str, Any]]:
    if mapping is None:
        res = match_neurons(a, b, by=default_by)  # type: ignore[arg-type]
        return dict(res.pairs), {
            "matching_method": res.method,
            "matched_count": res.n_matched,
            "unmatched_a_count": len(res.unmatched_a),
            "unmatched_b_count": len(res.unmatched_b),
        }
    if isinstance(mapping, NeuronMatchResult):
        return dict(mapping.pairs), {
            "matching_method": mapping.method,
            "matched_count": mapping.n_matched,
            "unmatched_a_count": len(mapping.unmatched_a),
            "unmatched_b_count": len(mapping.unmatched_b),
        }
    if isinstance(mapping, (str, Path)):
        res = match_neurons(a, b, map_path=mapping)
        return dict(res.pairs), {
            "matching_method": res.method,
            "matched_count": res.n_matched,
            "unmatched_a_count": len(res.unmatched_a),
            "unmatched_b_count": len(res.unmatched_b),
        }
    if isinstance(mapping, dict):
        set_a = set(a.neurons["id"])
        set_b = set(b.neurons["id"])
        for ka, vb in mapping.items():
            if ka not in set_a:
                raise KeyError(f"Mapped neuron {ka!r} not found in circuit A ({a.name})")
            if vb not in set_b:
                raise KeyError(f"Mapped neuron {vb!r} not found in circuit B ({b.name})")
        return dict(mapping), {
            "matching_method": "dict",
            "matched_count": len(mapping),
            "unmatched_a_count": len(set_a - set(mapping.keys())),
            "unmatched_b_count": len(set_b - set(mapping.values())),
        }
    raise TypeError(f"Unsupported mapping type: {type(mapping).__name__}")


def _swap_circuits(
    a: CircuitData,
    b: CircuitData,
    mapping: NeuronMatchResult | dict[str, str] | str | Path | None,
    *,
    name: str,
    default_by: str,
) -> tuple[CircuitData, PerturbationProvenance]:
    a_to_b, match_meta = _resolve_swap_mapping(a, b, mapping, default_by=default_by)
    b_to_a = {vb: ka for ka, vb in a_to_b.items()}
    matched_a = set(a_to_b.keys())
    matched_b = set(b_to_a.keys())

    # Keep edges of A that touch at least one unmatched neuron in A
    keep_a = a.edges[~(a.edges["pre"].isin(matched_a) & a.edges["post"].isin(matched_a))].copy()

    # Take edges of B inside the matched subgraph and map their IDs back to A
    sub_b = b.edges[b.edges["pre"].isin(matched_b) & b.edges["post"].isin(matched_b)].copy()
    sub_b["pre"] = sub_b["pre"].map(b_to_a)
    sub_b["post"] = sub_b["post"].map(b_to_a)

    # Align columns to A's schema
    for col in a.edges.columns:
        if col not in sub_b.columns:
            sub_b[col] = 1.0 if col == "sign" else ""
    sub_b = sub_b[a.edges.columns]

    new_edges = pd.concat([keep_a, sub_b], ignore_index=True)
    new_circuit = CircuitData(
        edges=new_edges,
        neurons=a.neurons.copy(),
        name=f"{a.name}_{name}",
    )
    prov = PerturbationProvenance(
        name=name,
        parameters={
            "source": a.name,
            "target": b.name,
            **match_meta,
            "edges_before": a.n_edges,
            "edges_after": new_circuit.n_edges,
        },
        seed=None,
    )
    return new_circuit, prov


def version_swap(
    a: CircuitData,
    b: CircuitData,
    mapping: NeuronMatchResult | dict[str, str] | str | Path | None = None,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Swap wiring between two versions of the same connectome."""
    return _swap_circuits(a, b, mapping, name="version_swap", default_by="auto")


def cross_fly_swap(
    a: CircuitData,
    b: CircuitData,
    mapping: NeuronMatchResult | dict[str, str] | str | Path | None = None,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Swap wiring from another individual fly connectome onto circuit A."""
    return _swap_circuits(a, b, mapping, name="cross_fly_swap", default_by="type_instance")


def synapse_threshold(
    circuit: CircuitData,
    k: float,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Keep only edges with weight >= k."""
    if not np.isfinite(k) or k < 0.0:
        raise ValueError(f"Threshold k must be finite and >= 0, got {k!r}")
    kept = circuit.edges[circuit.edges["weight"] >= float(k)].reset_index(drop=True)
    new_circuit = CircuitData(
        edges=kept,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_thresh_{k}",
    )
    prov = PerturbationProvenance(
        name="synapse_threshold",
        parameters={
            "k": float(k),
            "edges_before": circuit.n_edges,
            "edges_after": new_circuit.n_edges,
        },
        seed=None,
    )
    return new_circuit, prov


def edge_dropout(
    circuit: CircuitData,
    p: float,
    seed: int,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Independently drop each edge with probability p."""
    if not np.isfinite(p) or p < 0.0 or p > 1.0:
        raise ValueError(f"Dropout probability p must be in [0, 1], got {p!r}")
    rng = np.random.default_rng(seed)
    mask = rng.random(circuit.n_edges) >= float(p)
    kept = circuit.edges.loc[mask].reset_index(drop=True)
    new_circuit = CircuitData(
        edges=kept,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_dropout_{p}",
    )
    prov = PerturbationProvenance(
        name="edge_dropout",
        parameters={
            "p": float(p),
            "edges_before": circuit.n_edges,
            "edges_after": new_circuit.n_edges,
        },
        seed=int(seed),
    )
    return new_circuit, prov


def false_edges(
    circuit: CircuitData,
    p: float,
    seed: int,
    *,
    weight: float = 1.0,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Add random false-positive edges among absent non-self pairs with probability p."""
    if not np.isfinite(p) or p < 0.0 or p > 1.0:
        raise ValueError(f"False-edge probability p must be in [0, 1], got {p!r}")
    if not np.isfinite(weight) or weight <= 0.0:
        raise ValueError(f"False-edge weight must be finite and > 0, got {weight!r}")

    ids = circuit.neurons["id"].tolist()
    n = len(ids)
    existing = set(zip(circuit.edges["pre"], circuit.edges["post"]))
    existing_non_self = sum(1 for u, v in existing if u != v)
    n_possible = max(0, n * (n - 1) - existing_non_self)

    rng = np.random.default_rng(seed)
    n_add = int(rng.binomial(n_possible, float(p))) if n_possible > 0 and p > 0.0 else 0

    added_pairs: list[tuple[str, str]] = []
    if n_add > 0:
        if n_possible <= 200_000:
            absent = [
                (u, v)
                for u in ids
                for v in ids
                if u != v and (u, v) not in existing
            ]
            chosen_idx = rng.choice(len(absent), size=min(n_add, len(absent)), replace=False)
            added_pairs = [absent[int(i)] for i in chosen_idx]
        else:
            seen_new: set[tuple[str, str]] = set()
            while len(added_pairs) < n_add:
                u = ids[int(rng.integers(0, n))]
                v = ids[int(rng.integers(0, n))]
                if u != v and (u, v) not in existing and (u, v) not in seen_new:
                    seen_new.add((u, v))
                    added_pairs.append((u, v))

    if added_pairs:
        extra = pd.DataFrame(
            {
                "pre": [u for u, _ in added_pairs],
                "post": [v for _, v in added_pairs],
                "weight": [float(weight)] * len(added_pairs),
            }
        )
        if "sign" in circuit.edges.columns:
            extra["sign"] = 1.0
        if "neurotransmitter" in circuit.edges.columns:
            extra["neurotransmitter"] = ""
        extra = extra[circuit.edges.columns]
        new_edges = pd.concat([circuit.edges, extra], ignore_index=True)
    else:
        new_edges = circuit.edges.copy()

    new_circuit = CircuitData(
        edges=new_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_false_edges_{p}",
    )
    prov = PerturbationProvenance(
        name="false_edges",
        parameters={
            "p": float(p),
            "weight": float(weight),
            "edges_before": circuit.n_edges,
            "edges_added": len(added_pairs),
            "edges_after": new_circuit.n_edges,
        },
        seed=int(seed),
    )
    return new_circuit, prov


def weight_noise(
    circuit: CircuitData,
    sigma: float,
    seed: int,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Apply multiplicative lognormal noise exp(N(0, sigma^2)) to edge weights."""
    if not np.isfinite(sigma) or sigma < 0.0:
        raise ValueError(f"sigma must be finite and >= 0, got {sigma!r}")
    rng = np.random.default_rng(seed)
    new_edges = circuit.edges.copy()
    if sigma > 0.0 and not new_edges.empty:
        factors = np.exp(rng.normal(0.0, float(sigma), size=len(new_edges)))
        new_edges["weight"] = new_edges["weight"].to_numpy(dtype=np.float64) * factors
    new_circuit = CircuitData(
        edges=new_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_weight_noise_{sigma}",
    )
    prov = PerturbationProvenance(
        name="weight_noise",
        parameters={
            "sigma": float(sigma),
            "n_edges": new_circuit.n_edges,
        },
        seed=int(seed),
    )
    return new_circuit, prov


def missing_neurons(
    circuit: CircuitData,
    frac: float,
    seed: int,
    types: Iterable[str] | None = None,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Drop a fraction of neurons (optionally restricted to given types) and their incident edges."""
    if not np.isfinite(frac) or frac < 0.0 or frac > 1.0:
        raise ValueError(f"frac must be in [0, 1], got {frac!r}")
    type_list = sorted(set(str(t) for t in types)) if types is not None else None
    if type_list is not None:
        eligible = circuit.neurons.loc[circuit.neurons["type"].isin(type_list), "id"].tolist()
    else:
        eligible = circuit.neurons["id"].tolist()

    n_drop = int(round(float(frac) * len(eligible)))
    rng = np.random.default_rng(seed)
    dropped = (
        set(rng.choice(eligible, size=n_drop, replace=False).tolist())
        if n_drop > 0
        else set()
    )

    new_neurons = circuit.neurons[~circuit.neurons["id"].isin(dropped)].reset_index(drop=True)
    new_edges = circuit.edges[
        ~(circuit.edges["pre"].isin(dropped) | circuit.edges["post"].isin(dropped))
    ].reset_index(drop=True)

    new_circuit = CircuitData(
        edges=new_edges,
        neurons=new_neurons,
        name=f"{circuit.name}_missing_neurons_{frac}",
    )
    prov = PerturbationProvenance(
        name="missing_neurons",
        parameters={
            "frac": float(frac),
            "types": type_list,
            "neurons_before": circuit.n_neurons,
            "neurons_dropped": len(dropped),
            "neurons_after": new_circuit.n_neurons,
            "edges_before": circuit.n_edges,
            "edges_after": new_circuit.n_edges,
        },
        seed=int(seed),
    )
    return new_circuit, prov


def _load_circuit_dir(circuit_dir: Path) -> CircuitData:
    from neuroos.core.circuit import load_circuit

    if not circuit_dir.exists():
        raise FileNotFoundError(f"Circuit directory not found: {circuit_dir}")
    edges_path = next(
        (circuit_dir / name for name in ("edges.csv", "edges.parquet", "edges.pq") if (circuit_dir / name).exists()),
        None,
    )
    if edges_path is None:
        raise FileNotFoundError(f"No edges.csv or edges.parquet found in {circuit_dir}")
    neurons_path = next(
        (circuit_dir / name for name in ("neurons.csv", "neurons.parquet", "neurons.pq") if (circuit_dir / name).exists()),
        None,
    )
    return load_circuit(edges_path, neurons_path, name=circuit_dir.name)


def run_perturb(
    *,
    circuit_dir: str | Path,
    model: str,
    out_dir: str | Path,
    p: float | None = None,
    k: float | None = None,
    sigma: float | None = None,
    frac: float | None = None,
    seed: int = 0,
    types: list[str] | None = None,
    target_dir: str | Path | None = None,
    map_path: str | Path | None = None,
    weight: float = 1.0,
) -> dict[str, Any]:
    """Load a circuit directory, apply a perturbation model, and write perturbed circuit + EXPERIMENTAL report."""
    import json

    from neuroos.report.compare import compute_wiring_difference, render_compare_html

    cdir = Path(circuit_dir)
    odir = Path(out_dir)
    circuit = _load_circuit_dir(cdir)

    if model == "edge_dropout":
        if p is None:
            raise ValueError("--p is required for model 'edge_dropout'")
        perturbed, prov = edge_dropout(circuit, p=p, seed=seed)
    elif model == "false_edges":
        if p is None:
            raise ValueError("--p is required for model 'false_edges'")
        perturbed, prov = false_edges(circuit, p=p, seed=seed, weight=weight)
    elif model == "synapse_threshold":
        if k is None:
            raise ValueError("--k is required for model 'synapse_threshold'")
        perturbed, prov = synapse_threshold(circuit, k=k)
    elif model == "weight_noise":
        if sigma is None:
            raise ValueError("--sigma is required for model 'weight_noise'")
        perturbed, prov = weight_noise(circuit, sigma=sigma, seed=seed)
    elif model == "missing_neurons":
        if frac is None:
            raise ValueError("--frac is required for model 'missing_neurons'")
        perturbed, prov = missing_neurons(circuit, frac=frac, seed=seed, types=types)
    elif model in {"version_swap", "cross_fly_swap"}:
        if target_dir is None:
            raise ValueError(f"--target is required for model {model!r}")
        target = _load_circuit_dir(Path(target_dir))
        fn = version_swap if model == "version_swap" else cross_fly_swap
        perturbed, prov = fn(circuit, target, mapping=map_path)
    elif model == "weight_dependent_dropout":
        perturbed, prov = weight_dependent_dropout(circuit, seed=seed)
    elif model == "transmitter_sign_flip":
        perturbed, prov = transmitter_sign_flip(circuit, seed=seed)
    elif model == "asymmetric_input_loss":
        perturbed, prov = asymmetric_input_loss(circuit, seed=seed)
    elif model == "degree_preserving_shuffle":
        perturbed, prov = degree_preserving_shuffle(circuit, seed=seed)
    elif model == "cell_type_block_shuffle":
        perturbed, prov = cell_type_block_shuffle(circuit, seed=seed)
    else:
        raise ValueError(f"Unknown perturbation model: {model!r}")

    odir.mkdir(parents=True, exist_ok=True)
    perturbed.edges.to_csv(odir / "edges.csv", index=False)
    perturbed.neurons.to_csv(odir / "neurons.csv", index=False)

    report = compute_wiring_difference(circuit, perturbed, status="EXPERIMENTAL")
    report["perturbation"] = prov.to_dict()
    (odir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    base_html = render_compare_html(report)
    param_json = json.dumps(prov.to_dict(), indent=2)
    extra_block = (
        "<h2>Perturbation Provenance</h2>\n"
        f"<pre>{param_json}</pre>\n"
        "</body>"
    )
    (odir / "report.html").write_text(base_html.replace("</body>", extra_block), encoding="utf-8")
    return report


def edge_survival_probability(weights: np.ndarray, *, preset: str = "cross_individual") -> np.ndarray:
    """Compute Schlegel et al. (2024) weight-dependent edge survival probability."""
    table = load_perturb_params()["weight_dependent_dropout"]
    presets = table["presets"]
    if preset not in presets:
        raise ValueError(f"Unknown preset {preset!r}; expected one of {sorted(presets)}")
    cfg = presets[preset]
    p_min = float(cfg["p_min"])
    p_max = float(cfg["p_max"])
    w50 = float(cfg["w50"])
    hill_k = float(cfg["hill_k"])
    w = np.maximum(np.asarray(weights, dtype=np.float64), 0.0)
    wk = np.power(w, hill_k)
    denom = wk + (w50 ** hill_k)
    return p_min + (p_max - p_min) * np.where(denom > 0.0, wk / denom, 0.0)


def _survival_probs_from_curve(weights: np.ndarray, curve: dict[str, Any]) -> tuple[np.ndarray, int]:
    bins = curve.get("bins")
    if not bins:
        raise ValueError("Empirical curve must contain a non-empty 'bins' list")
    w = np.asarray(weights, dtype=np.float64)
    probs = np.ones(len(w), dtype=np.float64)
    covered = np.zeros(len(w), dtype=bool)
    for b in bins:
        w_min = float(b["w_min"])
        w_max = float(b["w_max"]) if b["w_max"] is not None else float("inf")
        surv = b.get("survival_fraction")
        if surv is None:
            continue
        mask = (w >= w_min) & (w <= w_max)
        probs[mask] = float(surv)
        covered |= mask
    outside_count = int(np.sum(~covered))
    return np.clip(probs, 0.0, 1.0), outside_count


def weight_dependent_dropout(
    circuit: CircuitData,
    seed: int,
    *,
    preset: str = "cross_individual",
    curve: dict[str, Any] | None = None,
    apply_weight_noise: bool | None = None,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Drop edges by synapse-count survival curve (Schlegel et al. 2024, Nature 634, 139-152) or empirical curve."""
    table = load_perturb_params()["weight_dependent_dropout"]
    presets = table["presets"]
    rng = np.random.default_rng(seed)
    weights_arr = circuit.edges["weight"].to_numpy(dtype=np.float64)

    if preset == "empirical":
        if curve is None:
            raise ValueError("curve must be provided when preset='empirical'")
        probs, outside_count = _survival_probs_from_curve(weights_arr, curve)
        keep = rng.random(circuit.n_edges) < probs
        kept = circuit.edges.loc[keep].reset_index(drop=True)
        new_circuit = CircuitData(
            edges=kept,
            neurons=circuit.neurons.copy(),
            name=f"{circuit.name}_wdrop_empirical",
        )
        prov = PerturbationProvenance(
            name="weight_dependent_dropout",
            parameters={
                "preset": "empirical",
                "curve_source": f"{curve.get('circuit_a', 'A')} -> {curve.get('circuit_b', 'B')}",
                "edges_before": circuit.n_edges,
                "edges_outside_curve_bins": outside_count,
                "edges_after": new_circuit.n_edges,
            },
            seed=int(seed),
            citation=str(curve.get("citation", "Empirical connectome survival curve")),
        )
        return new_circuit, prov

    if preset not in presets:
        raise ValueError(f"Unknown preset {preset!r}; expected one of {sorted(list(presets) + ['empirical'])}")
    cfg = presets[preset]
    citation = str(table["citation"])

    probs = edge_survival_probability(weights_arr, preset=preset)
    keep = rng.random(circuit.n_edges) < probs
    kept = circuit.edges.loc[keep].reset_index(drop=True)

    sigma = float(cfg["weight_sigma"])
    do_noise = (preset == "technical") if apply_weight_noise is None else bool(apply_weight_noise)
    if do_noise and sigma > 0.0 and not kept.empty:
        kept["weight"] = kept["weight"].to_numpy(dtype=np.float64) * np.exp(
            rng.normal(0.0, sigma, size=len(kept))
        )

    new_circuit = CircuitData(
        edges=kept,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_wdrop_{preset}",
    )
    prov = PerturbationProvenance(
        name="weight_dependent_dropout",
        parameters={
            "preset": preset,
            "fit_method": str(table["fit_method"]),
            "p_min": float(cfg["p_min"]),
            "p_max": float(cfg["p_max"]),
            "w50": float(cfg["w50"]),
            "hill_k": float(cfg["hill_k"]),
            "weight_sigma": sigma if do_noise else 0.0,
            "edges_before": circuit.n_edges,
            "edges_after": new_circuit.n_edges,
        },
        seed=int(seed),
        citation=citation,
    )
    return new_circuit, prov


NT_ALIASES = {
    "ACETYLCHOLINE": "ACH", "GLUTAMATE": "GLUT", "DOPAMINE": "DA",
    "SEROTONIN": "SER", "OCTOPAMINE": "OCT",
}


def normalize_nt(value: str) -> str:
    label = value.strip().upper()
    return NT_ALIASES.get(label, label)


def transmitter_sign_flip(
    circuit: CircuitData,
    seed: int,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Draw a single label error per presynaptic neuron, then broadcast to its outputs."""
    table = load_perturb_params()["transmitter_sign_flip"]
    citation = str(table["citation"])
    default_p = float(table["default_flip_prob"])
    rng = np.random.default_rng(seed)
    new_edges = circuit.edges.copy()
    if "sign" not in new_edges:
        new_edges["sign"] = 1.0
    sources = new_edges.drop_duplicates("pre").set_index("pre").sort_index()
    labels = pd.Series("", index=sources.index, dtype=str)
    if "neurotransmitter" in sources:
        labels = sources["neurotransmitter"].fillna("").astype(str).map(normalize_nt)
    probabilities = labels.map(table["nt_flip_probs"])
    wrong = rng.random(len(labels)) < probabilities.fillna(default_p).to_numpy()
    # Shiu's fast transmitter convention. For other labels retain the model's
    # actual signed connectivity as the source class.
    excitatory = labels.map({"ACH": True, "GLUT": False, "GABA": False})
    excitatory = excitatory.where(excitatory.notna(), sources["sign"] > 0).astype(bool)
    updated = labels.copy()
    targets = table["confusion_targets"]
    groups = labels.where(probabilities.notna(), np.where(excitatory, "default_exc", "default_inh"))
    for source, weights in targets.items():
        mask = wrong & groups.eq(source)
        if mask.any():
            updated.loc[mask] = rng.choice(list(weights), size=int(mask.sum()), p=list(weights.values()))
    changed = wrong & (excitatory != updated.eq("ACH"))
    affected = new_edges["pre"].isin(labels.index[changed])
    new_edges["sign"] = new_edges["sign"].astype(float)
    new_edges.loc[affected, "sign"] *= -1.0
    new_edges["neurotransmitter"] = new_edges["pre"].map(updated)

    new_circuit = CircuitData(
        edges=new_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_tx_sign_flip",
    )
    prov = PerturbationProvenance(
        name="transmitter_sign_flip",
        parameters={
            "per_neuron_accuracy": float(table["per_neuron_accuracy"]),
            "default_flip_prob": default_p,
            "assumption": bool(table["assumption"]),
            "high_uncertainty_types": table["high_uncertainty_types"],
            "edges_total": len(new_edges),
            "edges_flipped": int(affected.sum()),
            "n_neurons_default": int(probabilities.isna().sum()),
            "n_neurons_relabelled": int(wrong.sum()),
            "n_sign_changed": int(changed.sum()),
            "n_edges_affected": int(affected.sum()),
            "confusion_source": table["confusion_source"],
        },
        seed=int(seed),
        citation=citation,
    )
    return new_circuit, prov


def asymmetric_input_loss(
    circuit: CircuitData,
    seed: int,
    *,
    severity: float = 1.0,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Drop postsynaptic inputs more than outputs (Dorkenwald et al. 2024, Nature 634, 124-138)."""
    if not np.isfinite(severity) or severity < 0.0:
        raise ValueError(f"severity must be finite and >= 0, got {severity!r}")
    table = load_perturb_params()["asymmetric_input_loss"]
    citation = str(table["citation"])
    p_pre_loss = min(1.0, float(severity) * (1.0 - float(table["presynapse_attached_rate"])))
    p_post_loss = min(1.0, float(severity) * (1.0 - float(table["postsynapse_attached_rate"])))

    rng = np.random.default_rng(seed)
    ids = circuit.neurons["id"].tolist()
    post_lost = {nid for nid, u in zip(ids, rng.random(len(ids))) if u < p_post_loss}
    pre_lost = {nid for nid, u in zip(ids, rng.random(len(ids))) if u < p_pre_loss}

    keep = ~(circuit.edges["post"].isin(post_lost) | circuit.edges["pre"].isin(pre_lost))
    new_edges = circuit.edges.loc[keep].reset_index(drop=True)
    new_circuit = CircuitData(
        edges=new_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_asym_loss",
    )
    prov = PerturbationProvenance(
        name="asymmetric_input_loss",
        parameters={
            "severity": float(severity),
            "presynapse_attached_rate": float(table["presynapse_attached_rate"]),
            "postsynapse_attached_rate": float(table["postsynapse_attached_rate"]),
            "p_pre_loss": p_pre_loss,
            "p_post_loss": p_post_loss,
            "pre_affected_count": len(pre_lost),
            "post_affected_count": len(post_lost),
            "edges_before": circuit.n_edges,
            "edges_after": new_circuit.n_edges,
        },
        seed=int(seed),
        citation=citation,
    )
    return new_circuit, prov


def degree_preserving_shuffle(
    circuit: CircuitData,
    seed: int,
    *,
    n_swaps: int | None = None,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Null baseline: directed Maslov-Sneppen edge swap preserving in- and out-degrees."""
    rng = np.random.default_rng(seed)
    new_edges = circuit.edges.copy().reset_index(drop=True)
    m = len(new_edges)
    if m < 2:
        return (
            CircuitData(edges=new_edges, neurons=circuit.neurons.copy(), name=f"{circuit.name}_deg_null"),
            PerturbationProvenance(
                name="degree_preserving_shuffle",
                parameters={"n_swaps_requested": 0, "n_swaps_accepted": 0},
                seed=int(seed),
                citation="Maslov & Sneppen (2002), Science 296, 910-913.",
            ),
        )

    pre = new_edges["pre"].tolist()
    post = new_edges["post"].tolist()
    edge_set = set(zip(pre, post))
    target_swaps = int(n_swaps) if n_swaps is not None else 4 * m
    accepted = 0

    for _ in range(target_swaps):
        i = int(rng.integers(0, m))
        j = int(rng.integers(0, m))
        if i == j:
            continue
        u1, v1 = pre[i], post[i]
        u2, v2 = pre[j], post[j]
        if u1 == u2 or v1 == v2 or u1 == v2 or u2 == v1:
            continue
        if (u1, v2) in edge_set or (u2, v1) in edge_set:
            continue
        edge_set.remove((u1, v1))
        edge_set.remove((u2, v2))
        edge_set.add((u1, v2))
        edge_set.add((u2, v1))
        post[i], post[j] = v2, v1
        accepted += 1

    new_edges["post"] = post
    new_circuit = CircuitData(
        edges=new_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_deg_null",
    )
    prov = PerturbationProvenance(
        name="degree_preserving_shuffle",
        parameters={"n_swaps_requested": target_swaps, "n_swaps_accepted": accepted},
        seed=int(seed),
        citation="Maslov & Sneppen (2002), Science 296, 910-913.",
    )
    return new_circuit, prov


def cell_type_block_shuffle(
    circuit: CircuitData,
    seed: int,
) -> tuple[CircuitData, PerturbationProvenance]:
    """Null baseline: permute target assignments within each (pre_type, post_type) block."""
    rng = np.random.default_rng(seed)
    type_map = dict(zip(circuit.neurons["id"], circuit.neurons["type"]))
    new_edges = circuit.edges.copy().reset_index(drop=True)
    if new_edges.empty:
        return (
            CircuitData(edges=new_edges, neurons=circuit.neurons.copy(), name=f"{circuit.name}_block_null"),
            PerturbationProvenance(
                name="cell_type_block_shuffle",
                parameters={"n_blocks": 0, "edges": 0},
                seed=int(seed),
                citation="Stochastic block model null preserving (pre_type, post_type) block totals.",
            ),
        )

    pre_types = [type_map.get(u, "") for u in new_edges["pre"]]
    post_types = [type_map.get(v, "") for v in new_edges["post"]]
    blocks: dict[tuple[str, str], list[int]] = {}
    for idx, key in enumerate(zip(pre_types, post_types)):
        blocks.setdefault(key, []).append(idx)

    post_vals = new_edges["post"].to_numpy().copy()
    for idxs in blocks.values():
        if len(idxs) > 1:
            perm = rng.permutation(post_vals[idxs])
            post_vals[idxs] = perm
    new_edges["post"] = post_vals

    new_circuit = CircuitData(
        edges=new_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_block_null",
    )
    prov = PerturbationProvenance(
        name="cell_type_block_shuffle",
        parameters={"n_blocks": len(blocks), "edges": len(new_edges)},
        seed=int(seed),
        citation="Stochastic block model null preserving (pre_type, post_type) block totals.",
    )
    return new_circuit, prov


def calibration_check_cross_individual(
    circuit: CircuitData,
    *,
    seed: int = 0,
    thresholded: bool | None = None,
) -> dict[str, Any]:
    """Apply cross_individual preset to a circuit and report surviving fraction vs published 53%."""
    table = load_perturb_params()["weight_dependent_dropout"]
    published = float(table["published_overall_survival"])
    weights = circuit.edges["weight"].to_numpy(dtype=np.float64)
    min_w = float(np.min(weights)) if len(weights) else 0.0
    med_w = float(np.median(weights)) if len(weights) else 0.0
    is_thresh = bool(min_w >= 5.0) if thresholded is None else bool(thresholded)

    perturbed, prov = weight_dependent_dropout(circuit, seed=seed, preset="cross_individual")
    before = circuit.n_edges
    after = perturbed.n_edges
    surviving = float(after / before) if before > 0 else 0.0
    return {
        "circuit": circuit.name,
        "preset": "cross_individual",
        "edges_before": before,
        "edges_after": after,
        "min_weight": min_w,
        "median_weight": med_w,
        "thresholded": is_thresh,
        "surviving_fraction": surviving,
        "published_fraction": published,
        "diff_from_published": surviving - published,
        "note": (
            "0.53 is a whole-brain figure dominated by weak edges; "
            "pre-thresholded subcircuits (e.g. >= 5 synapses) have higher edge survival."
        ),
        "fit_method": str(table["fit_method"]),
        "citation": str(table["citation"]),
        "seed": int(seed),
        "status": "EXPERIMENTAL",
        "disclaimer": DISCLAIMER,
        "provenance": prov.to_dict(),
    }


DEFAULT_SURVIVAL_BINS: tuple[tuple[float, float | None, str], ...] = (
    (1.0, 2.0, "1-2"),
    (3.0, 5.0, "3-5"),
    (6.0, 10.0, "6-10"),
    (11.0, 20.0, "11-20"),
    (21.0, 40.0, "21-40"),
    (41.0, None, ">40"),
)


def _bin_survival_rows(
    weights: np.ndarray,
    survives: np.ndarray,
    bins: Sequence[tuple[float, float | None, str]],
    *,
    effective_threshold: float,
) -> list[dict[str, Any]]:
    from scipy.stats import binomtest

    rows: list[dict[str, Any]] = []
    for w_min, w_max, label in bins:
        hi = float("inf") if w_max is None else float(w_max)
        mask = (weights >= float(w_min)) & (weights <= hi)
        n_total = int(np.sum(mask))
        n_kept = int(np.sum(survives[mask])) if n_total > 0 else 0
        if n_total > 0:
            ci = binomtest(n_kept, n_total).proportion_ci(confidence_level=0.95, method="wilson")
            surv = float(n_kept / n_total)
            ci_lo, ci_hi = float(ci.low), float(ci.high)
        else:
            surv, ci_lo, ci_hi = None, None, None
        rows.append(
            {
                "bin_label": label,
                "w_min": float(w_min),
                "w_max": float(w_max) if w_max is not None else None,
                "n_edges_a": n_total,
                "n_present_b": n_kept,
                "survival_fraction": surv,
                "survival_any_weight": surv,
                "ci95_low": ci_lo,
                "ci95_high": ci_hi,
                "threshold_affected": bool(float(w_min) <= 2.0 * effective_threshold),
            }
        )
    return rows


def _load_type_map(type_map: dict[str, str] | str | Path) -> dict[str, str]:
    if isinstance(type_map, dict):
        return {str(k).strip(): str(v).strip() for k, v in type_map.items()}
    p = Path(type_map)
    if not p.exists():
        raise FileNotFoundError(f"Type map file not found: {p}")
    df = pd.read_csv(p, dtype=str) if p.suffix.lower() == ".csv" else pd.read_parquet(p)
    for ca, cb in (("a_type", "b_type"), ("type_a", "type_b"), ("source_type", "target_type")):
        if {ca, cb}.issubset(df.columns):
            if df[ca].isna().any() or df[cb].isna().any():
                raise ValueError(f"Type map {p} contains null type labels")
            return dict(zip(df[ca].astype(str).str.strip(), df[cb].astype(str).str.strip()))
    raise KeyError(
        f"Type map {p} must have columns ('a_type','b_type'), ('type_a','type_b'), or ('source_type','target_type')"
    )


def empirical_survival_curve(
    circuit_a: CircuitData,
    circuit_b: CircuitData,
    mapping: NeuronMatchResult | dict[str, str] | str | Path | None = None,
    *,
    type_map: dict[str, str] | str | Path | None = None,
    bins: Sequence[tuple[float, float | None, str]] = DEFAULT_SURVIVAL_BINS,
    threshold_a: float | None = None,
    threshold_b: float | None = None,
) -> dict[str, Any]:
    """Compute neuron-level and cell-type-pair-level edge survival curves with Wilson 95% CIs."""
    thresh_a = (
        float(threshold_a)
        if threshold_a is not None
        else (float(circuit_a.edges["weight"].min()) if not circuit_a.edges.empty else 0.0)
    )
    thresh_b = (
        float(threshold_b)
        if threshold_b is not None
        else (float(circuit_b.edges["weight"].min()) if not circuit_b.edges.empty else 0.0)
    )
    eff_thresh = max(thresh_a, thresh_b)

    a_to_b, match_meta = _resolve_swap_mapping(circuit_a, circuit_b, mapping, default_by="auto")
    b_to_a = {v: k for k, v in a_to_b.items()}
    matched_a = set(a_to_b.keys())
    matched_b = set(a_to_b.values())

    # 1. Neuron-level edges between matched neurons
    sub_a = circuit_a.edges[
        circuit_a.edges["pre"].isin(matched_a) & circuit_a.edges["post"].isin(matched_a)
    ]
    edges_a: dict[tuple[str, str], float] = {}
    for row in sub_a.itertuples(index=False):
        key = (str(row.pre), str(row.post))
        edges_a[key] = edges_a.get(key, 0.0) + float(row.weight)

    sub_b = circuit_b.edges[
        circuit_b.edges["pre"].isin(matched_b) & circuit_b.edges["post"].isin(matched_b)
    ]
    present_b = {
        (str(row.pre), str(row.post))
        for row in sub_b.itertuples(index=False)
        if float(row.weight) >= 1.0
    }

    a_pairs = list(edges_a.keys())
    a_weights = np.array([edges_a[k] for k in a_pairs], dtype=np.float64)
    a_survives = np.array([(a_to_b[u], a_to_b[v]) in present_b for u, v in a_pairs], dtype=bool)
    bin_rows = _bin_survival_rows(a_weights, a_survives, bins, effective_threshold=eff_thresh)

    # 2. Cell-type-pair level
    raw_type_a = {
        str(r.id): (str(r.type).strip() or "UNSPECIFIED")
        for r in circuit_a.neurons.itertuples(index=False)
    }
    raw_type_b = {
        str(r.id): (str(r.type).strip() or "UNSPECIFIED")
        for r in circuit_b.neurons.itertuples(index=False)
    }

    unmatched_b_ids = sorted(set(raw_type_b.keys()) - matched_b)
    unmatched_b_set = set(unmatched_b_ids)
    unmatched_b_edges_count = int(
        (circuit_b.edges["pre"].isin(unmatched_b_set) | circuit_b.edges["post"].isin(unmatched_b_set)).sum()
    )

    if type_map is not None:
        tmap = _load_type_map(type_map)
        all_a_types = sorted(set(raw_type_a.values()))
        all_b_types = sorted(set(raw_type_b.values()))
        matched_a_types = [t for t in all_a_types if t in tmap]
        mapped_targets = {tmap[t] for t in matched_a_types}
        unmatched_a_types = [t for t in all_a_types if t not in tmap]
        unmatched_b_types = [t for t in all_b_types if t not in mapped_targets]

        type_a_map = {nid: tmap.get(t, "unmatched") for nid, t in raw_type_a.items()}
        type_b_map = {nid: (t if t in mapped_targets else "unmatched") for nid, t in raw_type_b.items()}
        type_label_stats: dict[str, Any] = {
            "mode": "harmonized_type_map",
            "matched_type_labels": len(matched_a_types),
            "merged_type_labels": len(matched_a_types) - len(mapped_targets),
            "unmatched_type_labels_a": unmatched_a_types,
            "unmatched_type_labels_b": unmatched_b_types,
        }
    else:
        # Transfer A's cell-type labels onto B through the neuron mapping; unmatched B -> "unmatched"
        type_a_map = raw_type_a
        type_b_map = {
            nid: (raw_type_a[b_to_a[nid]] if nid in b_to_a else "unmatched")
            for nid in raw_type_b
        }
        transferred_types = sorted({type_a_map[aid] for aid in matched_a if aid in type_a_map})
        type_label_stats = {
            "mode": "transferred_via_mapping",
            "matched_type_labels": len(transferred_types),
            "merged_type_labels": 0,
            "unmatched_type_labels_a": [],
            "unmatched_type_labels_b": ["unmatched"] if unmatched_b_ids else [],
        }

    type_edges_a: dict[tuple[str, str], float] = {}
    for row in sub_a.itertuples(index=False):
        ta = type_a_map.get(str(row.pre), "unmatched")
        tb = type_a_map.get(str(row.post), "unmatched")
        if ta == "unmatched" or tb == "unmatched":
            continue
        tkey = (ta, tb)
        type_edges_a[tkey] = type_edges_a.get(tkey, 0.0) + float(row.weight)

    type_edges_b: dict[tuple[str, str], float] = {}
    for row in sub_b.itertuples(index=False):
        ta = type_b_map.get(str(row.pre), "unmatched")
        tb = type_b_map.get(str(row.post), "unmatched")
        if ta == "unmatched" or tb == "unmatched":
            continue
        tkey = (ta, tb)
        type_edges_b[tkey] = type_edges_b.get(tkey, 0.0) + float(row.weight)

    ta_pairs = list(type_edges_a.keys())
    ta_weights = np.array([type_edges_a[k] for k in ta_pairs], dtype=np.float64)
    ta_survives = np.array([type_edges_b.get(k, 0.0) > 0.0 for k in ta_pairs], dtype=bool)
    type_bin_rows = _bin_survival_rows(ta_weights, ta_survives, bins, effective_threshold=eff_thresh)

    n_all = len(a_pairs)
    n_all_kept = int(np.sum(a_survives)) if n_all > 0 else 0
    neuron_overall = float(n_all_kept / n_all) if n_all > 0 else 0.0

    tn_all = len(ta_pairs)
    tn_all_kept = int(np.sum(ta_survives)) if tn_all > 0 else 0
    type_overall = float(tn_all_kept / tn_all) if tn_all > 0 else 0.0

    if type_map is None and type_overall + 1e-12 < neuron_overall:
        raise RuntimeError(
            f"Type-level survival ({type_overall:.4f}) cannot be lower than neuron-level survival "
            f"({neuron_overall:.4f}) when labels are transferred through the neuron mapping."
        )

    interpretation = (
        f"Neuron-level survival is {neuron_overall:.1%} vs {type_overall:.1%} at the cell-type-pair level "
        f"({type_label_stats['mode']}, thresholds A>={thresh_a:g}, B>={thresh_b:g}); "
        f"note: {circuit_a.name} vs {circuit_b.name} also includes male vs female differences when comparing mcns and fafb."
    )

    return {
        "circuit_a": circuit_a.name,
        "circuit_b": circuit_b.name,
        "matching": match_meta,
        "threshold_a": thresh_a,
        "threshold_b": thresh_b,
        "effective_threshold": eff_thresh,
        "present_definition": f"present in B at >= 1 synapse (subject to B threshold >= {thresh_b:g})",
        "n_edges_a": n_all,
        "n_present_b": n_all_kept,
        "overall_survival": neuron_overall,
        "bins": bin_rows,
        "type_n_pairs_a": tn_all,
        "type_n_present_b": tn_all_kept,
        "type_overall_survival": type_overall,
        "type_bins": type_bin_rows,
        "type_label_stats": type_label_stats,
        "unmatched_b_bucket": {
            "label": "unmatched",
            "neurons_count": len(unmatched_b_ids),
            "edges_count": unmatched_b_edges_count,
        },
        "interpretation": interpretation,
        "citation": f"Empirical edge survival curve: {circuit_a.name} -> {circuit_b.name}",
        "status": "EXPERIMENTAL",
        "disclaimer": DISCLAIMER,
    }




