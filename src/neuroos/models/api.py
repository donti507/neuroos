"""Generic lab model robustness check across two connectome versions."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, spearmanr

from neuroos.report.pdf import DOI, build_pdf_bytes, neuroos_version

DISCLAIMER = "In-silico result; not biological evidence."
ALLOWED_STATUSES = {"EXPERIMENTAL", "SYNTHETIC_DEMO"}
LIF_EXPERIMENTAL_REASON = (
    "No validated robustness range exists for spiking LIF or arbitrary user models yet."
)


def _load_id_mapping(mapping: dict[str, str] | str | Path) -> dict[str, str]:
    if isinstance(mapping, dict):
        return {str(k): str(v) for k, v in mapping.items()}
    mpath = Path(mapping)
    if not mpath.exists():
        raise FileNotFoundError(f"Mapping file not found: {mpath}")
    df = pd.read_csv(mpath, dtype=str)
    if {"a_id", "b_id"}.issubset(df.columns):
        ca, cb = "a_id", "b_id"
    elif {"id_a", "id_b"}.issubset(df.columns):
        ca, cb = "id_a", "id_b"
    elif {"source_id", "target_id"}.issubset(df.columns):
        ca, cb = "source_id", "target_id"
    else:
        raise KeyError(
            f"Mapping file {mpath} must have columns ('a_id','b_id'), ('id_a','id_b'), or ('source_id','target_id')"
        )
    if df[ca].isna().any() or df[cb].isna().any():
        raise ValueError(f"Mapping file {mpath} contains null identifiers")
    if df[ca].duplicated().any() or df[cb].duplicated().any():
        raise ValueError(f"Mapping file {mpath} must be 1-to-1 (no duplicate IDs)")
    return dict(zip(df[ca].astype(str).str.strip(), df[cb].astype(str).str.strip()))


def _pearson(x: np.ndarray, y: np.ndarray) -> float | None:
    if x.size < 2:
        return None
    xc = x - x.mean()
    yc = y - y.mean()
    denom = float(np.sqrt(np.dot(xc, xc) * np.dot(yc, yc)))
    if denom <= 0.0:
        return None
    return float(np.dot(xc, yc) / denom)


def _spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if x.size < 2 or np.all(x == x[0]) or np.all(y == y[0]):
        return None
    rho, _ = spearmanr(x, y)
    return float(rho) if np.isfinite(rho) else None


def _possible_relabels(
    unmatched_a: list[str],
    unmatched_b: list[str],
    trials_a: dict[str, list[float]],
    trials_b: dict[str, list[float]],
    mean_a: dict[str, float],
    mean_b: dict[str, float],
    *,
    max_rate_diff_hz: float = 5.0,
) -> list[dict[str, Any]]:
    """EXPERIMENTAL sorted-rate matching + KS test between unmatched neurons in A and B."""
    if not unmatched_a or not unmatched_b:
        return []
    sorted_a = sorted(unmatched_a, key=lambda nid: mean_a[nid])
    sorted_b = sorted(unmatched_b, key=lambda nid: mean_b[nid])
    k = min(len(sorted_a), len(sorted_b))
    rows: list[dict[str, Any]] = []
    for idx in range(k):
        aid = sorted_a[idx]
        bid = sorted_b[idx]
        ra = float(mean_a[aid])
        rb = float(mean_b[bid])
        diff = abs(ra - rb)
        if diff <= max_rate_diff_hz:
            ks_res = ks_2samp(trials_a[aid], trials_b[bid])
            rows.append(
                {
                    "id_a": aid,
                    "id_b": bid,
                    "rate_a_hz": ra,
                    "rate_b_hz": rb,
                    "abs_diff_hz": diff,
                    "ks_stat": float(ks_res.statistic),
                    "ks_pvalue": float(ks_res.pvalue),
                    "status": "EXPERIMENTAL",
                }
            )
    return rows


def check(
    simulate: Callable[[Any, int], dict[str, float]],
    circuit_a: Any,
    circuit_b: Any,
    *,
    mapping: dict[str, str] | str | Path | None = None,
    n_trials: int = 1,
    seeds: Sequence[int] | None = None,
    key_neurons: dict[str, str] | None = None,
    active_threshold_hz: float = 1.0,
    status: str = "EXPERIMENTAL",
    out_dir: str | Path | None = None,
    pdf: bool = False,
    commit_hash: str = "unknown",
    input_sha256s: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run a user simulate(circuit, seed) -> {neuron_id: rate_Hz} across two connectomes."""
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Status must be one of {sorted(ALLOWED_STATUSES)}, got {status!r}")
    if n_trials < 1:
        raise ValueError(f"n_trials must be >= 1, got {n_trials!r}")

    seed_list = list(seeds) if seeds is not None else list(range(n_trials))
    if len(seed_list) != n_trials:
        raise ValueError(f"Expected {n_trials} seeds, got {len(seed_list)}")

    trials_a: dict[str, list[float]] = {}
    trials_b: dict[str, list[float]] = {}

    for s in seed_list:
        out_a = simulate(circuit_a, int(s))
        out_b = simulate(circuit_b, int(s))
        if not isinstance(out_a, dict) or not isinstance(out_b, dict):
            raise TypeError("simulate(circuit, seed) must return a dict {neuron_id: rate_Hz}")
        for nid, rate in out_a.items():
            trials_a.setdefault(str(nid), []).append(float(rate))
        for nid, rate in out_b.items():
            trials_b.setdefault(str(nid), []).append(float(rate))

    ids_a = sorted(trials_a.keys())
    ids_b = sorted(trials_b.keys())
    set_a = set(ids_a)
    set_b = set(ids_b)

    mean_a = {nid: float(np.mean(trials_a[nid])) for nid in ids_a}
    mean_b = {nid: float(np.mean(trials_b[nid])) for nid in ids_b}

    # Required identity mapping step: never treat unmatched neurons as changed behaviour
    if mapping is not None:
        raw_map = _load_id_mapping(mapping)
        matched_pairs = [
            (aid, bid) for aid, bid in sorted(raw_map.items()) if aid in set_a and bid in set_b
        ]
        mapping_method = "map"
    else:
        common = sorted(set_a & set_b)
        matched_pairs = [(nid, nid) for nid in common]
        mapping_method = "id"

    matched_a_set = {aid for aid, _ in matched_pairs}
    matched_b_set = {bid for _, bid in matched_pairs}
    unmatched_a = sorted(set_a - matched_a_set)
    unmatched_b = sorted(set_b - matched_b_set)

    vec_a = np.array([mean_a[aid] for aid, _ in matched_pairs], dtype=np.float64)
    vec_b = np.array([mean_b[bid] for _, bid in matched_pairs], dtype=np.float64)

    active_a = {i for i, v in enumerate(vec_a) if v > active_threshold_hz}
    active_b = {i for i, v in enumerate(vec_b) if v > active_threshold_hz}
    union_ab = active_a | active_b
    active_jaccard = float(len(active_a & active_b) / len(union_ab)) if union_ab else 1.0

    map_lookup = dict(matched_pairs)
    key_report: dict[str, dict[str, Any]] = {}
    for label, nid in (key_neurons or {}).items():
        nid_str = str(nid)
        bid_str = map_lookup.get(nid_str, nid_str)
        ra = mean_a.get(nid_str)
        rb = mean_b.get(bid_str)
        key_report[str(label)] = {
            "id_a": nid_str,
            "id_b": bid_str,
            "matched": nid_str in matched_a_set and bid_str in matched_b_set,
            "rate_a_hz": ra,
            "rate_b_hz": rb,
            "diff_hz": (rb - ra) if (ra is not None and rb is not None) else None,
        }

    relabels = _possible_relabels(unmatched_a, unmatched_b, trials_a, trials_b, mean_a, mean_b)

    report: dict[str, Any] = {
        "schema_version": "1.0",
        "status": status,
        "status_reason": LIF_EXPERIMENTAL_REASON,
        "disclaimer": DISCLAIMER,
        "n_trials": n_trials,
        "seeds": seed_list,
        "active_threshold_hz": float(active_threshold_hz),
        "identity_mapping": {
            "method": mapping_method,
            "matched_count": len(matched_pairs),
            "unmatched_a_count": len(unmatched_a),
            "unmatched_b_count": len(unmatched_b),
            "unmatched_a": unmatched_a,
            "unmatched_b": unmatched_b,
        },
        "matched_metrics": {
            "rate_pearson_r": _pearson(vec_a, vec_b),
            "rate_spearman_rho": _spearman(vec_a, vec_b),
            "active_set_jaccard": active_jaccard,
        },
        "key_neurons": key_report,
        "possible_relabels": {
            "status": "EXPERIMENTAL",
            "method": "sorted_rate_match_and_ks_2samp",
            "candidates": relabels,
        },
        "commit_hash": commit_hash,
    }

    if out_dir is not None:
        dest = Path(out_dir)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (dest / "report.html").write_text(render_model_check_html(report), encoding="utf-8")
        if pdf:
            (dest / "report.pdf").write_bytes(
                render_model_check_pdf(report, input_sha256s=input_sha256s)
            )
    return report


def render_model_check_html(report: dict[str, Any]) -> str:
    """Render plain self-contained HTML for neuroos.models.api.check."""
    im = report["identity_mapping"]
    mm = report["matched_metrics"]
    r_p = f"{mm['rate_pearson_r']:.4g}" if mm["rate_pearson_r"] is not None else "n/a"
    r_s = f"{mm['rate_spearman_rho']:.4g}" if mm["rate_spearman_rho"] is not None else "n/a"

    key_rows = "\n".join(
        f"<tr><td>{html.escape(k)}</td><td>{html.escape(v['id_a'])}</td>"
        f"<td>{v['rate_a_hz']}</td><td>{v['rate_b_hz']}</td><td>{v['diff_hz']}</td></tr>"
        for k, v in report["key_neurons"].items()
    )
    relabel_rows = "\n".join(
        f"<tr><td>{html.escape(c['id_a'])}</td><td>{html.escape(c['id_b'])}</td>"
        f"<td>{c['rate_a_hz']:.3f}</td><td>{c['rate_b_hz']:.3f}</td>"
        f"<td>{c['ks_stat']:.3f} (p={c['ks_pvalue']:.3g})</td></tr>"
        for c in report["possible_relabels"]["candidates"]
    )

    return (
        "<!doctype html>\n<html lang=\"en\">\n<head><meta charset=\"utf-8\">"
        "<title>NeuroOS Model Comparison</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;"
        "color:#0f172a;background:#f8fafc}table{border-collapse:collapse;width:100%;margin:12px 0;"
        "background:#fff}th,td{border:1px solid #cbd5e1;padding:8px 10px;text-align:left;font-size:14px}"
        "th{background:#f1f5f9}.badge{display:inline-block;padding:2px 8px;border-radius:999px;"
        "font-weight:700;font-size:12px;background:#fef3c7;color:#92400e}</style></head>\n<body>\n"
        "<h1>NeuroOS Model Comparison Report</h1>\n"
        f'<p><span class="badge">{html.escape(report["status"])}</span> '
        f"{html.escape(report['status_reason'])}</p>\n"
        f"<p><em>{html.escape(report['disclaimer'])}</em></p>\n"
        "<h2>Matched Neurons &amp; Identity Mapping</h2>\n<table>\n"
        f"<tr><th>Metric</th><th>Value</th></tr>\n"
        f"<tr><td>Mapping method</td><td>{html.escape(im['method'])}</td></tr>\n"
        f"<tr><td>Matched / Unmatched (A / B)</td><td>{im['matched_count']} / ({im['unmatched_a_count']}, {im['unmatched_b_count']})</td></tr>\n"
        f"<tr><td>Rate Pearson r</td><td>{r_p}</td></tr>\n"
        f"<tr><td>Rate Spearman rho</td><td>{r_s}</td></tr>\n"
        f"<tr><td>Active-set Jaccard (&gt;{report['active_threshold_hz']} Hz)</td><td>{mm['active_set_jaccard']:.4g}</td></tr>\n"
        "</table>\n"
        "<h2>Key Neurons</h2>\n<table>\n"
        "<tr><th>Label</th><th>ID</th><th>Rate A (Hz)</th><th>Rate B (Hz)</th><th>Diff (Hz)</th></tr>\n"
        f"{key_rows}\n</table>\n"
        "<h2>Possible Relabels [EXPERIMENTAL]</h2>\n<table>\n"
        "<tr><th>Unmatched A</th><th>Unmatched B</th><th>Rate A</th><th>Rate B</th><th>KS Test</th></tr>\n"
        f"{relabel_rows}\n</table>\n</body>\n</html>\n"
    )


def render_model_check_pdf(
    report: dict[str, Any],
    *,
    input_sha256s: dict[str, str] | None = None,
    generated_utc: str | None = None,
) -> bytes:
    """Render citable PDF for neuroos.models.api.check."""
    date_str = generated_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ver = neuroos_version()
    im = report["identity_mapping"]
    mm = report["matched_metrics"]

    lines: list[tuple[str, int, str]] = [
        ("F2", 15, "NeuroOS Model Comparison Report"),
        ("F1", 10, f"Status: {report['status']} -- {report['status_reason']}"),
        ("F1", 10, f"NeuroOS version: {ver} | Git commit: {report.get('commit_hash', 'unknown')}"),
        ("F1", 10, f"DOI: {DOI} | Date (UTC): {date_str}"),
        ("F1", 10, f"Trials: {report['n_trials']} | Disclaimer: {report['disclaimer']}"),
        ("F1", 10, ""),
        ("F2", 11, "Input SHA-256 Checksums"),
    ]
    for label, digest in sorted((input_sha256s or {}).items()):
        lines.append(("F3", 9, f"{label}: {digest}"))

    lines.extend(
        [
            ("F1", 10, ""),
            ("F2", 12, "Identity Mapping & Matched Metrics"),
            ("F3", 9, f"matched_count = {im['matched_count']}"),
            ("F3", 9, f"unmatched_a_count = {im['unmatched_a_count']}"),
            ("F3", 9, f"unmatched_b_count = {im['unmatched_b_count']}"),
            ("F3", 9, f"rate_pearson_r = {repr(mm['rate_pearson_r'])}"),
            ("F3", 9, f"rate_spearman_rho = {repr(mm['rate_spearman_rho'])}"),
            ("F3", 9, f"active_set_jaccard = {repr(mm['active_set_jaccard'])}"),
        ]
    )
    return build_pdf_bytes(lines)
