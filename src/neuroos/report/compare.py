"""Generic cross-connectome wiring comparison report for user-supplied circuits."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Literal

import numpy as np

from neuroos.core.circuit import CircuitData, load_circuit, match_neurons

DISCLAIMER = "In-silico result; not biological evidence."
ALLOWED_STATUSES = {"EXPERIMENTAL", "SYNTHETIC_DEMO"}
EXPERIMENTAL_REASON = (
    "No validated noise floor or robustness threshold exists for arbitrary user-supplied circuits."
)


def _auto_neurons_path(edges_path: Path, explicit: str | Path | None) -> Path | None:
    if explicit is not None:
        return Path(explicit)
    for candidate in ("neurons.csv", "neurons.parquet", "neurons.pq"):
        p = edges_path.parent / candidate
        if p.exists():
            return p
    return None


def _pearson_corr(a: np.ndarray, b: np.ndarray) -> float | None:
    x = a.ravel().astype(np.float64)
    y = b.ravel().astype(np.float64)
    if x.size < 2:
        return None
    xc = x - x.mean()
    yc = y - y.mean()
    denom = float(np.sqrt(np.dot(xc, xc) * np.dot(yc, yc)))
    if denom <= 0.0:
        return None
    return float(np.dot(xc, yc) / denom)


def _edge_jaccard(a: np.ndarray, b: np.ndarray) -> float:
    mask_a = a != 0.0
    mask_b = b != 0.0
    union_count = int(np.count_nonzero(mask_a | mask_b))
    if union_count == 0:
        return 1.0
    inter_count = int(np.count_nonzero(mask_a & mask_b))
    return float(inter_count / union_count)


def _normalized_frobenius_diff(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = float(np.linalg.norm(a, ord="fro"))
    norm_b = float(np.linalg.norm(b, ord="fro"))
    denom = max(norm_a, norm_b)
    if denom == 0.0:
        return 0.0
    return float(np.linalg.norm(a - b, ord="fro") / denom)


def compute_wiring_difference(
    circuit_a: CircuitData,
    circuit_b: CircuitData,
    *,
    map_path: str | Path | None = None,
    match_by: Literal["auto", "id", "type_instance"] = "auto",
    status: str = "EXPERIMENTAL",
) -> dict[str, Any]:
    """Compute generic wiring difference metrics between two circuits."""
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Status must be one of {sorted(ALLOWED_STATUSES)}, got {status!r}")

    match = match_neurons(circuit_a, circuit_b, map_path=map_path, by=match_by)
    ids_a = [a for a, _ in match.pairs]
    ids_b = [b for _, b in match.pairs]

    w_a = circuit_a.adjacency_for(ids_a)
    w_b = circuit_b.adjacency_for(ids_b)

    types_a = dict(zip(circuit_a.neurons["id"], circuit_a.neurons["type"]))
    types_b = dict(zip(circuit_b.neurons["id"], circuit_b.neurons["type"]))
    matched_types = [
        types_a.get(a_id) or types_b.get(b_id) or "UNSPECIFIED"
        for a_id, b_id in match.pairs
    ]

    per_type: list[dict[str, Any]] = []
    for tname in sorted(set(matched_types)):
        idx = [i for i, t in enumerate(matched_types) if t == tname]
        out_a = float(w_a[idx, :].sum())
        out_b = float(w_b[idx, :].sum())
        in_a = float(w_a[:, idx].sum())
        in_b = float(w_b[:, idx].sum())
        abs_diff = float(np.abs(w_a[idx, :] - w_b[idx, :]).sum())
        per_type.append(
            {
                "type": tname,
                "matched_neurons": len(idx),
                "out_weight_a": out_a,
                "out_weight_b": out_b,
                "in_weight_a": in_a,
                "in_weight_b": in_b,
                "abs_out_diff_sum": abs_diff,
            }
        )

    return {
        "schema_version": "1.0",
        "circuit_a": circuit_a.name,
        "circuit_b": circuit_b.name,
        "status": status,
        "status_reason": EXPERIMENTAL_REASON,
        "disclaimer": DISCLAIMER,
        "wiring_difference": {
            "status": status,
            "status_reason": EXPERIMENTAL_REASON,
            "matching_method": match.method,
            "matched_count": match.n_matched,
            "unmatched_a_count": len(match.unmatched_a),
            "unmatched_b_count": len(match.unmatched_b),
            "unmatched_a": match.unmatched_a,
            "unmatched_b": match.unmatched_b,
            "weight_correlation": _pearson_corr(w_a, w_b),
            "edge_jaccard": _edge_jaccard(w_a, w_b),
            "normalized_frobenius_diff": _normalized_frobenius_diff(w_a, w_b),
            "per_type_changes": per_type,
        },
    }


def render_compare_html(report: dict[str, Any]) -> str:
    """Render plain, self-contained HTML for a circuit comparison report."""
    wd = report["wiring_difference"]
    corr = wd["weight_correlation"]
    corr_str = f"{corr:.4g}" if corr is not None else "n/a"

    type_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(str(r['type']))}</td>"
        f"<td>{r['matched_neurons']}</td>"
        f"<td>{r['out_weight_a']:.4g}</td>"
        f"<td>{r['out_weight_b']:.4g}</td>"
        f"<td>{r['in_weight_a']:.4g}</td>"
        f"<td>{r['in_weight_b']:.4g}</td>"
        f"<td>{r['abs_out_diff_sum']:.4g}</td>"
        "</tr>"
        for r in wd["per_type_changes"]
    )

    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head><meta charset="utf-8">'
        "<title>NeuroOS Circuit Comparison</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;"
        "color:#0f172a;background:#f8fafc}table{border-collapse:collapse;width:100%;margin:12px 0;"
        "background:#fff}th,td{border:1px solid #cbd5e1;padding:8px 10px;text-align:left;font-size:14px}"
        "th{background:#f1f5f9}.badge{display:inline-block;padding:2px 8px;border-radius:999px;"
        "font-weight:700;font-size:12px;background:#fef3c7;color:#92400e}</style>"
        "</head>\n<body>\n"
        f"<h1>Wiring Difference: {html.escape(report['circuit_a'])} vs {html.escape(report['circuit_b'])}</h1>\n"
        f'<p><span class="badge">{html.escape(report["status"])}</span> '
        f"{html.escape(report['status_reason'])}</p>\n"
        f"<p><em>{html.escape(report['disclaimer'])}</em></p>\n"
        "<h2>Summary Metrics</h2>\n"
        "<table>\n"
        "<tr><th>Metric</th><th>Value</th></tr>\n"
        f"<tr><td>Matching method</td><td>{html.escape(wd['matching_method'])}</td></tr>\n"
        f"<tr><td>Matched neurons</td><td>{wd['matched_count']}</td></tr>\n"
        f"<tr><td>Unmatched (A / B)</td><td>{wd['unmatched_a_count']} / {wd['unmatched_b_count']}</td></tr>\n"
        f"<tr><td>Weight correlation (Pearson r)</td><td>{corr_str}</td></tr>\n"
        f"<tr><td>Edge Jaccard</td><td>{wd['edge_jaccard']:.4g}</td></tr>\n"
        f"<tr><td>Normalised Frobenius difference</td><td>{wd['normalized_frobenius_diff']:.4g}</td></tr>\n"
        "</table>\n"
        "<h2>Per-Type Changes</h2>\n"
        "<table>\n"
        "<tr><th>Type</th><th>Matched</th><th>Out A</th><th>Out B</th><th>In A</th><th>In B</th><th>Abs Out Diff</th></tr>\n"
        f"{type_rows}\n"
        "</table>\n"
        "</body>\n</html>\n"
    )


def compare_circuits(
    edges_a: str | Path,
    edges_b: str | Path,
    *,
    neurons_a: str | Path | None = None,
    neurons_b: str | Path | None = None,
    map_path: str | Path | None = None,
    match_by: Literal["auto", "id", "type_instance"] = "auto",
    out_dir: str | Path | None = None,
    status: str = "EXPERIMENTAL",
    pdf: bool = False,
) -> dict[str, Any]:
    """Load two user circuits, compare wiring, and optionally write report.json, report.html, and report.pdf."""
    path_a = Path(edges_a)
    path_b = Path(edges_b)
    na = _auto_neurons_path(path_a, neurons_a)
    nb = _auto_neurons_path(path_b, neurons_b)

    circuit_a = load_circuit(path_a, na, name=path_a.parent.name or path_a.stem)
    circuit_b = load_circuit(path_b, nb, name=path_b.parent.name or path_b.stem)
    report = compute_wiring_difference(
        circuit_a,
        circuit_b,
        map_path=map_path,
        match_by=match_by,
        status=status,
    )
    if out_dir is not None:
        dest = Path(out_dir)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (dest / "report.html").write_text(render_compare_html(report), encoding="utf-8")
        if pdf:
            from neuroos.report.generator import _git_commit_hash
            from neuroos.report.pdf import render_compare_pdf, sha256_file

            input_sha256s = {
                "edges_a": sha256_file(path_a),
                "edges_b": sha256_file(path_b),
            }
            if na is not None:
                input_sha256s["neurons_a"] = sha256_file(na)
            if nb is not None:
                input_sha256s["neurons_b"] = sha256_file(nb)
            if map_path is not None:
                input_sha256s["map"] = sha256_file(map_path)
            commit_hash = _git_commit_hash(Path(__file__).resolve().parents[3])
            (dest / "report.pdf").write_bytes(
                render_compare_pdf(report, commit_hash=commit_hash, input_sha256s=input_sha256s)
            )
    return report
