"""Tests for neuroos.report.robustness_report and `neuroos report` CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from neuroos.report import robustness_report, validate_report_schema
from neuroos.trust.early_warning import score_p3_bump_loss
from neuroos.trust.slow_subspace import predict_slow_subspace_drift
from neuroos.twin.simulator import settle_ring


def test_robustness_report_exact_parity_and_schema(chessfly_adapter, references_dir, tmp_path):
    source_network = "mcns|neuron|0|0.0"
    target_version = "fafb"
    scale = 0.02

    out_dir = tmp_path / "out"
    report = robustness_report(
        source_network,
        target_version,
        scale=scale,
        out_dir=out_dir,
        references_dir=references_dir,
    )

    json_path = out_dir / "report.json"
    html_path = out_dir / "report.html"
    assert json_path.exists()
    assert html_path.exists()

    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    schema = json.loads((Path(__file__).resolve().parents[1] / "src" / "neuroos" / "report" / "schema.json").read_text(encoding="utf-8"))
    validate_report_schema(loaded, schema)

    # Independent direct calls to verify Section 2 and Section 3 match exactly
    g_src = chessfly_adapter.load_graph("mcns")
    g_tgt = chessfly_adapter.load_graph("fafb")
    params = chessfly_adapter.load_stage4d_params("mcns", seed=0, noise_level=0.0)
    mapped = chessfly_adapter.load_target_in_source_order("mcns", "fafb")
    masks = g_src.family_masks()

    W_base = g_src.signed_normalized_matrix() * np.exp(params.g)[:, None]
    W_tgt = g_tgt.signed_normalized_matrix()[np.ix_(mapped, mapped)] * np.exp(params.g)[:, None]
    W_pert = W_base + scale * (W_tgt - W_base)

    ring, theta, _ = settle_ring(W_base, masks, params, n_headings=64)
    expected_drift = predict_slow_subspace_drift(
        ring, theta, W_base, W_pert, masks["EPG"], params.R, params.r
    )
    sec2_vals = np.array(
        [np.nan if v is None else v for v in loaded["sections"]["drift_prediction"]["predicted_change_200"]],
        dtype=np.float64,
    )
    np.testing.assert_array_equal(sec2_vals, expected_drift["predicted_change_200"])

    epg_mask = masks["EPG"] > 0
    er_mask = masks["ER"] > 0
    pen_mask = masks["PEN"] > 0
    norm32 = g_src.signed_normalized_matrix().astype(np.float32)
    gain32 = np.exp(params.g.astype(np.float32))[:, None]
    w32 = norm32 * gain32
    tgt_w32 = g_tgt.signed_normalized_matrix().astype(np.float32)[np.ix_(mapped, mapped)] * gain32
    delta32 = tgt_w32.astype(np.float64) - w32
    pert32 = (w32 + np.asarray([scale])[:, None, None] * delta32).astype(w32.dtype)
    bias32 = (params.bc.astype(np.float32) * er_mask + params.bv.astype(np.float32) * pen_mask).astype(np.float32)
    expected_ew = score_p3_bump_loss(
        weights=w32,
        perturbed=pert32,
        bias=bias32,
        cue_weights=params.Wc.astype(np.float32),
        er_mask=er_mask,
        epg_mask=epg_mask,
        readout=params.R[epg_mask].astype(np.float32),
        offset=params.r.astype(np.float32),
        scales=[scale],
        hold_trained_compass_rate=True,
    )
    sec3_vals = np.array(
        [np.nan if v is None else v for v in loaded["sections"]["bump_loss_early_warning"]["prob_any_loss"]],
        dtype=np.float64,
    )
    np.testing.assert_array_equal(sec3_vals, expected_ew["prob_any_loss"])

    # Verify section labels, metadata, and plain HTML requirements
    secs = loaded["sections"]
    assert secs["wiring_difference"]["label"] == "VERIFIED"
    assert secs["drift_prediction"]["label"] == "VERIFIED"
    assert "reason" not in secs["drift_prediction"]
    assert secs["bump_loss_early_warning"]["label"] == "EXPERIMENTAL"
    assert secs["bump_loss_early_warning"]["reason"]
    assert secs["failure_type_simulation"]["label"] == "VERIFIED"

    for sec in secs.values():
        assert sec["disclaimer"] == "In-silico result; not biological evidence."
        assert sec["commit_hash"] == loaded["commit_hash"]
        assert sec["model_class"] == loaded["model_class"]
        assert "source_version" in sec["data_versions"]
        assert "target_version" in sec["data_versions"]

    counts = loaded["sections"]["failure_type_simulation"]["counts"]
    assert sum(counts.values()) == loaded["sections"]["failure_type_simulation"]["n_starts"] == 64

    html_text = html_path.read_text(encoding="utf-8")
    assert html_text.count("<table>") == 4
    assert "<script" not in html_text.lower()
    assert "In-silico result; not biological evidence." in html_text
    assert "Summary:" in html_text
    assert "mcns v1.0 → fafb v783" in html_text
    assert "min / median / max" in html_text
    assert "How to read this:" in html_text
    assert "pooled AUC 0.765" in html_text


def test_robustness_report_noise_0_5_labels(references_dir, tmp_path):
    out_dir = tmp_path / "out_05"
    report = robustness_report(
        "mcns|neuron|0|0.5",
        "fafb",
        scale=0.02,
        out_dir=out_dir,
        references_dir=references_dir,
    )
    secs = report["sections"]
    assert secs["wiring_difference"]["label"] == "VERIFIED"
    assert secs["drift_prediction"]["label"] == "EXPERIMENTAL"
    assert secs["drift_prediction"]["reason"]
    assert secs["bump_loss_early_warning"]["label"] == "VERIFIED"
    assert "reason" not in secs["bump_loss_early_warning"]
    assert secs["failure_type_simulation"]["label"] == "VERIFIED"
    if secs["drift_prediction"]["valid_fraction"] < 0.5:
        html_text = (out_dir / "report.html").read_text(encoding="utf-8")
        assert "Few starts have a valid slow subspace" in html_text


def test_git_commit_hash_fallback(monkeypatch, tmp_path):
    from neuroos.report.generator import _git_commit_hash

    monkeypatch.setenv("NEUROOS_COMMIT", "deadbeef1234")
    assert _git_commit_hash(tmp_path) == "deadbeef1234"
    monkeypatch.delenv("NEUROOS_COMMIT", raising=False)
    assert _git_commit_hash(tmp_path) == "unknown"


def test_neuroos_report_cli(references_dir, tmp_path):
    cli_out = tmp_path / "cli_out"
    neuroos_bin = Path(sys.executable).parent / "neuroos"
    cmd = [
        str(neuroos_bin),
        "report",
        "--source",
        "mcns|neuron|0|0.0",
        "--target",
        "fafb",
        "--scale",
        "0.02",
        "--out",
        str(cli_out),
        "--references-dir",
        str(references_dir),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert f"Report written to {cli_out}" in proc.stdout
    assert (cli_out / "report.json").exists()
    assert (cli_out / "report.html").exists()


def test_fetch_data_cli_help_and_resolve_references_dir(monkeypatch, tmp_path):
    from neuroos.report.generator import _resolve_references_dir

    neuroos_bin = Path(sys.executable).parent / "neuroos"
    proc = subprocess.run([str(neuroos_bin), "fetch-data", "--help"], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "c33db9f" in proc.stdout

    monkeypatch.setenv("NEUROOS_REFERENCES_DIR", str(tmp_path / "env_refs"))
    assert _resolve_references_dir(None) == tmp_path / "env_refs"
