"""Track L: Independent numerical verification for NeuroOS Phase 5G biological simulation."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.experimental
import torch
from fastapi.testclient import TestClient

from neuroos.api import create_app
from neuroos.biophys import SimulationConfig, StimulusSpec, run_biological_simulation
from neuroos.biophys.dynamics import analyze_network_dynamics
from neuroos.biophys.electrophysiology import analyze_electrophysiology, compute_fi_curve, run_voltage_clamp
from neuroos.biophys.environments import run_closed_loop_environment
from neuroos.biophys.perturbations import run_perturbation_experiment
from neuroos.biophys.plasticity import compute_stdp_window, run_plasticity_protocol
from neuroos.sdk import NeuroOSClient


@pytest.fixture(autouse=True)
def _enable_experimental(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEUROOS_EXPERIMENTAL", "1")


def test_analytical_passive_rc_membrane_and_dt_convergence() -> None:
    """Verify LIF subthreshold passive charging against analytical V(t) = V_rest + R*I*(1 - exp(-t/tau))."""
    tau_m = 20.0
    r_m = 10.0
    v_rest = -65.0
    i_amp = 1.0  # R*I = +10 mV -> asymptote -55 mV (below -50 mV threshold)
    errors = []
    for dt in [0.5, 0.1]:
        cfg = SimulationConfig(
            n_neurons=4,
            model_type="lif",
            solver="euler",
            dt_ms=dt,
            duration_ms=40.0,
            weight_scale=0.0,
            device="cpu",
            stimulus=StimulusSpec(kind="constant", amplitude=i_amp, start_ms=0.0, end_ms=40.0),
        )
        res = run_biological_simulation(cfg)
        v_sim = np.array(res["v_traces_mv"])[-1, 0]
        # Last step is at t = (n_steps - 1) * dt
        t_last = (res["n_steps"] - 1) * dt + dt  # Euler integrates t_last + dt after n_steps
        v_exact = v_rest + r_m * i_amp * (1.0 - np.exp(-40.0 / tau_m))
        errors.append(abs(v_sim - v_exact))
    assert errors[1] < errors[0] < 0.25


def test_analytical_lif_firing_rate_and_exp_euler() -> None:
    """Verify suprathreshold LIF firing rate against analytical 1 / (t_ref + tau_m * ln((R*I)/(R*I - (V_th - V_rest))))."""
    tau_m, r_m, t_ref = 20.0, 10.0, 2.0
    v_th_delta = 15.0  # -50 - (-65)
    i_amp = 3.0  # R*I = 30 mV
    cfg = SimulationConfig(
        n_neurons=4,
        model_type="lif",
        solver="exp_euler",
        dt_ms=0.1,
        duration_ms=500.0,
        weight_scale=0.0,
        device="cpu",
        stimulus=StimulusSpec(kind="constant", amplitude=i_amp, start_ms=0.0, end_ms=500.0),
    )
    res = run_biological_simulation(cfg)
    t_isi = t_ref + tau_m * np.log((r_m * i_amp) / (r_m * i_amp - v_th_delta))
    expected_hz = 1000.0 / t_isi
    assert abs(res["mean_firing_rate_hz"] - expected_hz) < 3.0


def test_all_five_models_and_hh_stability_guard() -> None:
    for mtype, dt in [("rate", 0.5), ("lif", 0.5), ("adex", 0.5), ("izhikevich", 0.5), ("hodgkin_huxley", 0.025)]:
        res = run_biological_simulation(
            SimulationConfig(
                n_neurons=8,
                model_type=mtype,  # type: ignore[arg-type]
                solver="rk4" if mtype == "hodgkin_huxley" else "euler",
                dt_ms=dt,
                duration_ms=60.0,
                device="cpu",
                stimulus=StimulusSpec(kind="constant", amplitude=2.5, start_ms=0.0, end_ms=60.0),
            )
        )
        assert res["numerical_stable"] is True
        if mtype != "rate":
            assert res["total_spikes"] > 0

    # Negative test: HH with large dt must be rejected
    with pytest.raises(ValueError, match="dt_ms <= 0.05"):
        run_biological_simulation(SimulationConfig(n_neurons=8, model_type="hodgkin_huxley", dt_ms=0.5, duration_ms=10.0))


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA GPU not available")
def test_cpu_gpu_numerical_equivalence_rtx5070() -> None:
    for mtype in ["rate", "lif", "adex", "izhikevich"]:
        cfg_cpu = SimulationConfig(
            n_neurons=68,
            model_type=mtype,  # type: ignore[arg-type]
            solver="exp_euler" if mtype == "lif" else "euler",
            dt_ms=0.5,
            duration_ms=40.0,
            precision="float64",
            device="cpu",
            seed=7,
            stimulus=StimulusSpec(kind="constant", amplitude=2.2, start_ms=0.0, end_ms=40.0),
        )
        cfg_gpu = cfg_cpu.model_copy(update={"device": "cuda"})
        r_cpu = run_biological_simulation(cfg_cpu)
        r_gpu = run_biological_simulation(cfg_gpu)
        max_diff = float(np.max(np.abs(np.array(r_cpu["v_traces_mv"]) - np.array(r_gpu["v_traces_mv"]))))
        assert max_diff < 1e-6, f"{mtype} CPU vs GPU mismatch: {max_diff}"
        assert r_cpu["total_spikes"] == r_gpu["total_spikes"]


def test_stdp_window_bounded_plasticity_and_modules() -> None:
    win = compute_stdp_window()
    dts = np.array(win["delta_t_ms"])
    dws = np.array(win["delta_w"])
    assert np.all(dws[dts > 0] > 0)
    assert np.all(dws[dts < 0] < 0)

    pl = run_plasticity_protocol(duration_ms=150.0, seed=0)
    assert pl["bounded_within_limits"] is True

    vc = run_voltage_clamp(v_hold_mv=-65.0, v_step_mv=-15.0)
    assert abs(vc["i_steady_na"] - 0.5) < 1e-6

    cl = run_closed_loop_environment(n_steps=60, sensory_noise_deg=0.0)
    assert cl["final_tracking_error_deg"] < 5.0


def test_phase5g_api_sdk_and_root_route(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/v1/ready").status_code == 200
        if (Path("frontend/dist/index.html")).exists():
            assert client.get("/").status_code == 200

    with NeuroOSClient(app=app) as sdk:
        sim = sdk.biophys_simulate(dataset_version="fafb", model_type="lif", duration_ms=50.0, device="auto")
        assert sim["n_neurons"] == 433
        assert sim["capability_level"] == "exploratory_biological_model"
        assert "electrophysiology" in sim

        pert = sdk.biophys_perturb(kind="silencing", target_indices=[0, 1, 2], config={"dataset_version": "fafb", "duration_ms": 40.0})
        assert pert["epistemic_tag"] == "IN_SILICO_CAUSAL"

        dyn = sdk.biophys_dynamics(dataset_version="fafb", duration_ms=40.0)
        assert "jacobian_max_real_eig" in dyn
        assert "pca_explained_variance_ratio" in dyn
