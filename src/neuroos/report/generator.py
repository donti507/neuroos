"""NeuroOS robustness report generator (JSON + plain HTML) reusing parity-tested modules."""

from __future__ import annotations

import html
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.trust.distances import depth_matched_distance
from neuroos.trust.early_warning import (
    early_warning_label,
    load_frozen_x2b_model,
    score_p3_bump_loss,
)
from neuroos.trust.slow_subspace import predict_slow_subspace_drift
from neuroos.twin.simulator import (
    advance_microsteps,
    bump_lost_vs_settled_ring,
    settle_ring,
    wrap_angle,
)

DISCLAIMER = "In-silico result; not biological evidence."
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.json"
DEFAULT_REFERENCES_DIR = Path(__file__).resolve().parents[3] / "references"


def _resolve_references_dir(references_dir: str | Path | None) -> Path:
    if references_dir is not None:
        return Path(references_dir)
    env_dir = os.environ.get("NEUROOS_REFERENCES_DIR")
    if env_dir:
        return Path(env_dir)
    if (DEFAULT_REFERENCES_DIR / "chessfly").exists():
        return DEFAULT_REFERENCES_DIR
    user_refs = Path.home() / ".neuroos" / "references"
    if (user_refs / "chessfly").exists():
        return user_refs
    return DEFAULT_REFERENCES_DIR


def _git_commit_hash(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return os.environ.get("NEUROOS_COMMIT") or "unknown"


def _parse_source_network(source_network: str) -> tuple[str, str, int, float]:
    parts = source_network.split("|")
    if len(parts) != 4:
        raise ValueError(
            f"Expected source_network 'version|gain_type|seed|noise', got {source_network!r}"
        )
    return parts[0], parts[1], int(parts[2]), float(parts[3])


def _finite_or_none(value: float) -> float | None:
    v = float(value)
    return v if np.isfinite(v) else None


def _array_to_json_list(arr: np.ndarray) -> list[float | None]:
    return [_finite_or_none(v) for v in np.asarray(arr, dtype=np.float64).ravel()]


def validate_report_schema(report: dict[str, Any], schema: dict[str, Any] | None = None) -> None:
    """Validate a robustness report dict against src/neuroos/report/schema.json."""
    sch = schema if schema is not None else json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    _validate_node(report, sch, path="$")


def _validate_node(value: Any, schema: dict[str, Any], path: str) -> None:
    if "const" in schema and value != schema["const"]:
        raise ValueError(f"Schema mismatch at {path}: expected {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"Schema mismatch at {path}: {value!r} not in {schema['enum']!r}")

    expected_type = schema.get("type")
    if expected_type is not None:
        types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_matches_type(value, t) for t in types):
            raise ValueError(f"Schema type mismatch at {path}: expected {types}, got {type(value).__name__}")

    if isinstance(value, str) and "minLength" in schema:
        if len(value) < int(schema["minLength"]):
            raise ValueError(f"Schema minLength mismatch at {path}")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "minimum" in schema:
        if value < schema["minimum"]:
            raise ValueError(f"Schema minimum mismatch at {path}: {value} < {schema['minimum']}")

    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                raise ValueError(f"Schema missing required key at {path}: {req!r}")
        props = schema.get("properties", {})
        for key, subschema in props.items():
            if key in value:
                _validate_node(value[key], subschema, path=f"{path}.{key}")
    elif isinstance(value, list) and "items" in schema:
        for idx, item in enumerate(value):
            _validate_node(item, schema["items"], path=f"{path}[{idx}]")


def _matches_type(value: Any, json_type: str) -> bool:
    if json_type == "null":
        return value is None
    if json_type == "boolean":
        return isinstance(value, bool)
    if json_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if json_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if json_type == "string":
        return isinstance(value, str)
    if json_type == "array":
        return isinstance(value, list)
    if json_type == "object":
        return isinstance(value, dict)
    return True


def _endpoint_states_200(
    ring: np.ndarray,
    W_eff: np.ndarray,
    masks: dict[str, np.ndarray],
    params: Any,
    horizon: int = 200,
    alpha: float = 0.5,
    micro_steps: int = 2,
) -> tuple[np.ndarray, np.ndarray]:
    """Run 200-step rate evolution from settled ring and return endpoint theta and EPG norm ratio."""
    epg = masks["EPG"] > 0
    bias = params.bc * masks["ER"] + params.bv * masks["PEN"]
    h = np.array(ring, dtype=np.float64, copy=True)
    a0 = np.linalg.norm(np.maximum(h[:, epg], 0.0), axis=1)
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(horizon):
            h = advance_microsteps(h, W_eff, bias, alpha=alpha, micro_steps=micro_steps)
        act_end = np.maximum(h[:, epg], 0.0)
        a_end = np.linalg.norm(act_end, axis=1)
        ratio = np.divide(a_end, a0, out=np.full_like(a0, np.nan), where=a0 > 0)
        xy = act_end @ params.R[epg] + params.r
        theta_end = np.arctan2(xy[:, 1], xy[:, 0])
    return theta_end, ratio


def _fmt_sig3(val: Any) -> str:
    if isinstance(val, bool) or isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        return f"{val:.3g}" if np.isfinite(val) else "nan"
    return str(val)


def _fmt_data_versions(dv: dict[str, Any]) -> str:
    return f"{dv.get('source_version', '?')} {dv.get('source_release', '')} \u2192 {dv.get('target_version', '?')} {dv.get('target_release', '')}".strip()


def _fmt_array_summary(vals: list[Any]) -> str:
    finite = [float(v) for v in vals if v is not None and np.isfinite(v)]
    if not finite:
        return "n/a (0 finite)"
    arr = np.asarray(finite, dtype=np.float64)
    return f"{float(np.min(arr)):.3g} / {float(np.median(arr)):.3g} / {float(np.max(arr)):.3g} (min / median / max)"


def render_report_html(report: dict[str, Any]) -> str:
    """Render plain HTML with one table per section and no external JS."""
    secs = report["sections"]
    sections_meta = [
        ("1. Wiring Difference", secs["wiring_difference"]),
        ("2. Drift Prediction", secs["drift_prediction"]),
        ("3. Bump-Loss Early Warning", secs["bump_loss_early_warning"]),
        ("4. Failure Type (200-Step Simulation)", secs["failure_type_simulation"]),
    ]

    how_to_read_3_4 = (
        "Section 3 uses the paper's P3 bump-loss label (endpoint profile relative to cue offset; "
        "frozen model, pooled AUC 0.765, so false alarms are expected). "
        "Section 4 uses the settled-ring amplitude check. The two can disagree."
    )

    counts = secs["failure_type_simulation"]["counts"]
    dv_top = secs["wiring_difference"]["data_versions"]
    summary_line = (
        f"{_fmt_data_versions(dv_top)} (scale={_fmt_sig3(report['scale'])}): "
        f"excess distance {_fmt_sig3(secs['wiring_difference']['excess_mean'])}, "
        f"drift [{secs['drift_prediction']['label']}], "
        f"early warning [{secs['bump_loss_early_warning']['label']}], "
        f"200-step intact={counts['intact']}/{secs['failure_type_simulation']['n_starts']} "
        f"(drift={counts['drift']}, collapse={counts['collapse']}, runaway={counts['runaway']})."
    )

    blocks: list[str] = []
    for sec_idx, (title, sec) in enumerate(sections_meta, start=1):
        rows: list[tuple[str, Any]] = [
            ("Status Label", sec["label"]),
            ("Model Class", sec["model_class"]),
            ("Data Versions", _fmt_data_versions(sec["data_versions"])),
            ("Commit Hash", sec["commit_hash"]),
            ("Disclaimer", sec["disclaimer"]),
        ]
        for key, val in sec.items():
            if key in {"label", "model_class", "data_versions", "commit_hash", "disclaimer"}:
                continue
            if isinstance(val, list):
                rows.append((key, _fmt_array_summary(val)))
            elif isinstance(val, dict):
                rows.append((key, ", ".join(f"{k}={_fmt_sig3(v)}" for k, v in val.items())))
            else:
                rows.append((key, _fmt_sig3(val)))

        row_html = "\n".join(
            f"      <tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"
            for k, v in rows
        )
        note_html = ""
        if sec_idx == 2 and sec.get("label") == "EXPERIMENTAL" and sec.get("valid_fraction", 1.0) < 0.5:
            note_html = (
                '\n    <p class="note">Few starts have a valid slow subspace: '
                "this network is not a clean ring attractor, so drift predictions are not meaningful.</p>"
            )
        elif sec_idx in (3, 4):
            note_html = f'\n    <p class="note"><strong>How to read this:</strong> {html.escape(how_to_read_3_4)}</p>'
        blocks.append(
            f"  <section>\n    <h2>{html.escape(title)}</h2>\n    <table>\n{row_html}\n    </table>{note_html}\n  </section>"
        )

    body = "\n".join(blocks)
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\">\n"
        f"  <title>NeuroOS Robustness Report: {html.escape(report['source_network'])} -> {html.escape(report['target_version'])}</title>\n"
        "  <style>\n"
        "    body { font-family: sans-serif; margin: 2rem; color: #111; }\n"
        "    table { border-collapse: collapse; margin-bottom: 1.5rem; width: 100%; max-width: 900px; }\n"
        "    th, td { border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; }\n"
        "    th { background: #f4f4f4; width: 260px; }\n"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        f"  <h1>NeuroOS Robustness Report ({html.escape(report['source_network'])} &rarr; {html.escape(report['target_version'])}, scale={_fmt_sig3(report['scale'])})</h1>\n"
        f"  <p class=\"summary\"><strong>Summary:</strong> {html.escape(summary_line)}</p>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def robustness_report(
    source_network: str,
    target_version: str,
    scale: float = 0.02,
    *,
    out_dir: str | Path | None = None,
    references_dir: str | Path | None = None,
    hold_trained_compass_rate: bool = True,
    depth_matched_reps: int = 5,
    drift_threshold_rad: float = float(np.deg2rad(15.0)),
    pdf: bool = False,
) -> dict[str, Any]:
    """Generate the 4-section NeuroOS robustness report using parity-tested NeuroOS functions."""
    ref_dir = _resolve_references_dir(references_dir)
    repo_root = ref_dir.parent
    commit_hash = _git_commit_hash(repo_root)

    source_version, _gain_type, seed, noise_level = _parse_source_network(source_network)
    adapter = ChessFlyZipAdapter(ref_dir)
    g_src = adapter.load_graph(source_version)
    g_tgt = adapter.load_graph(target_version)
    params = adapter.load_stage4d_params(source_version, seed=seed, noise_level=noise_level)
    mapped = adapter.load_target_in_source_order(source_version, target_version)

    masks = g_src.family_masks()
    epg_mask = masks["EPG"] > 0
    er_mask = masks["ER"] > 0
    pen_mask = masks["PEN"] > 0

    W_base = g_src.signed_normalized_matrix() * np.exp(params.g)[:, None]
    W_tgt_mapped = g_tgt.signed_normalized_matrix()[np.ix_(mapped, mapped)] * np.exp(params.g)[:, None]
    W_pert = W_base + float(scale) * (W_tgt_mapped - W_base)

    model_class = "hold_trained_compass_rate" if hold_trained_compass_rate else "unverified_compass_rate"
    model_label = early_warning_label(hold_trained_compass_rate)
    data_versions = {
        "source_network": source_network,
        "source_version": source_version,
        "source_release": g_src.release,
        "target_version": target_version,
        "target_release": g_tgt.release,
    }
    common_meta = {
        "model_class": model_class,
        "data_versions": data_versions,
        "commit_hash": commit_hash,
        "disclaimer": DISCLAIMER,
    }

    # Section 1: Wiring difference (Fix A)
    fixa = depth_matched_distance(g_src, g_tgt, thresh=5, reps=depth_matched_reps, seed=0)
    sec1 = {
        "label": "VERIFIED",
        **common_meta,
        "raw_thinned_mean": float(fixa["raw_thinned_mean"]),
        "noise_floor_mean": float(fixa["noise_floor_mean"]),
        "excess_mean": float(fixa["excess_mean"]),
        "depth": float(fixa["depth"]),
        "threshold": float(fixa["threshold"]),
        "reps": float(fixa["reps"]),
    }

    # Section 2: Drift prediction (H1 slow-subspace theory)
    drift_verified = hold_trained_compass_rate and np.isclose(noise_level, 0.0) and float(scale) <= 0.02
    drift_label = "VERIFIED" if drift_verified else "EXPERIMENTAL"
    drift_reason = (
        None
        if drift_verified
        else f"Outside validated H1 range (requires noise_level == 0.0 and scale <= 0.02; got noise_level={noise_level}, scale={scale})."
    )

    ring, theta, _own_err = settle_ring(W_base, masks, params, n_headings=64)
    drift = predict_slow_subspace_drift(
        ring, theta, W_base, W_pert, masks["EPG"], params.R, params.r
    )
    pred_change = np.asarray(drift["predicted_change_200"], dtype=np.float64)
    abs_finite = np.abs(pred_change[np.isfinite(pred_change)])
    sec2: dict[str, Any] = {
        "label": drift_label,
        **({"reason": drift_reason} if drift_reason is not None else {}),
        **common_meta,
        "predicted_change_200": _array_to_json_list(pred_change),
        "median_abs_change_rad": float(np.median(abs_finite)) if len(abs_finite) else None,
        "max_abs_change_rad": float(np.max(abs_finite)) if len(abs_finite) else None,
        "valid_fraction": float(drift["valid_fraction"]),
    }

    # Section 3: Bump-loss early warning (Frozen X2b P3)
    in_p3_set_b = False
    p3_networks_path = ref_dir / "chessfly" / "new_study" / "results_v3" / "p3_networks.csv"
    if p3_networks_path.exists():
        import pandas as pd

        p3_df = pd.read_csv(p3_networks_path)
        in_p3_set_b = bool(
            ((p3_df["network"] == source_network) & (p3_df["set"] == "B")).any()
        )
    ew_verified = hold_trained_compass_rate and (np.isclose(noise_level, 0.5) or in_p3_set_b)
    ew_label = early_warning_label(ew_verified)
    ew_reason = (
        None
        if ew_verified
        else f"Outside validated P3 range (requires noise_level == 0.5 or p3_networks.csv set B; got noise_level={noise_level})."
    )

    norm32 = g_src.signed_normalized_matrix().astype(np.float32)
    gain32 = np.exp(params.g.astype(np.float32))[:, None]
    w32 = norm32 * gain32
    tgt_w32 = g_tgt.signed_normalized_matrix().astype(np.float32)[np.ix_(mapped, mapped)] * gain32
    delta32 = tgt_w32.astype(np.float64) - w32
    pert32 = (w32 + np.asarray([float(scale)])[:, None, None] * delta32).astype(w32.dtype)
    bias32 = (params.bc.astype(np.float32) * er_mask + params.bv.astype(np.float32) * pen_mask).astype(np.float32)
    frozen_model = load_frozen_x2b_model(
        ref_dir / "chessfly" / "new_study" / "results_v3" / "x2b_frozen_model.json"
    )
    ew = score_p3_bump_loss(
        weights=w32,
        perturbed=pert32,
        bias=bias32,
        cue_weights=params.Wc.astype(np.float32),
        er_mask=er_mask,
        epg_mask=epg_mask,
        readout=params.R[epg_mask].astype(np.float32),
        offset=params.r.astype(np.float32),
        scales=[float(scale)],
        frozen_model=frozen_model,
        hold_trained_compass_rate=ew_verified,
    )
    prob_any_loss = np.asarray(ew["prob_any_loss"], dtype=np.float64)
    prob_finite = prob_any_loss[np.isfinite(prob_any_loss)]
    sec3: dict[str, Any] = {
        "label": ew_label,
        **({"reason": ew_reason} if ew_reason is not None else {}),
        **common_meta,
        "prob_any_loss": _array_to_json_list(prob_any_loss),
        "median_prob_any_loss": float(np.median(prob_finite)) if len(prob_finite) else None,
        "fraction_gt_0_5": float(np.mean(prob_any_loss > 0.5)),
    }

    # Section 4: Failure type from 200-step simulation using bump_lost_vs_settled_ring
    horizon = 200
    lost_pert = bump_lost_vs_settled_ring(ring, W_pert, masks, params, horizon=horizon)
    lost_base = bump_lost_vs_settled_ring(ring, W_base, masks, params, horizon=horizon)
    theta_pert, ratio_pert = _endpoint_states_200(ring, W_pert, masks, params, horizon=horizon)
    theta_base, _ratio_base = _endpoint_states_200(ring, W_base, masks, params, horizon=horizon)
    heading_diff = np.abs(wrap_angle(theta_pert - theta_base))

    collapse_mask = lost_pert & np.isfinite(ratio_pert) & (ratio_pert < 1.0)
    runaway_mask = lost_pert & ~collapse_mask
    drift_mask = (~lost_pert) & (
        ~np.isfinite(heading_diff) | (heading_diff > drift_threshold_rad)
    )
    intact_mask = (~lost_pert) & ~drift_mask

    sec4 = {
        "label": "VERIFIED",
        **common_meta,
        "horizon": horizon,
        "n_starts": int(len(ring)),
        "counts": {
            "intact": int(np.sum(intact_mask)),
            "drift": int(np.sum(drift_mask)),
            "collapse": int(np.sum(collapse_mask)),
            "runaway": int(np.sum(runaway_mask)),
        },
        "baseline_lost_count": int(np.sum(lost_base)),
    }

    report: dict[str, Any] = {
        "source_network": source_network,
        "target_version": target_version,
        "scale": float(scale),
        "model_class": model_class,
        "commit_hash": commit_hash,
        "disclaimer": DISCLAIMER,
        "sections": {
            "wiring_difference": sec1,
            "drift_prediction": sec2,
            "bump_loss_early_warning": sec3,
            "failure_type_simulation": sec4,
        },
    }
    validate_report_schema(report)

    if out_dir is not None:
        out_path = Path(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        (out_path / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (out_path / "report.html").write_text(render_report_html(report), encoding="utf-8")
        if pdf:
            from neuroos.report.pdf import render_report_pdf, sha256_file

            x2b_path = ref_dir / "chessfly" / "new_study" / "results_v3" / "x2b_frozen_model.json"
            input_sha256s = {
                f"source ({source_version})": g_src.checksum or "unavailable",
                f"target ({target_version})": g_tgt.checksum or "unavailable",
            }
            if x2b_path.exists():
                input_sha256s["x2b_frozen_model.json"] = sha256_file(x2b_path)
            (out_path / "report.pdf").write_bytes(
                render_report_pdf(report, input_sha256s=input_sha256s)
            )

    return report
