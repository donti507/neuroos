import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { apiPost, downloadText } from "../../api/client";
import { useNeuroStore } from "../../store/useNeuroStore";
import { TimeSeriesPlot, UncertaintyDistributionPlot } from "../charts/ScientificCharts";

export const BioLabWorkspace: React.FC = () => {
  const { datasetVersion, selectedBodyId } = useNeuroStore();
  const [subTab, setSubTab] = useState<"electrophys" | "perturb" | "plasticity" | "dynamics" | "sensory">("electrophys");
  const [modelType, setModelType] = useState<"rate" | "lif" | "adex" | "izhikevich" | "hodgkin_huxley">("lif");
  const [solver, setSolver] = useState<"euler" | "exp_euler" | "rk4">("exp_euler");
  const [synMode, setSynMode] = useState<"current" | "conductance">("current");
  const [device, setDevice] = useState<"auto" | "cpu" | "cuda">("auto");
  const [ampNa, setAmpNa] = useState(2.0);
  const [durationMs, setDurationMs] = useState(100);
  const [perturbKind, setPerturbKind] = useState("silencing");

  const baseCfg = {
    dataset_version: datasetVersion,
    model_type: modelType,
    solver: modelType === "hodgkin_huxley" ? "rk4" : solver,
    synapse_mode: synMode,
    dt_ms: modelType === "hodgkin_huxley" ? 0.025 : 0.5,
    duration_ms: durationMs,
    device,
    stimulus: { kind: "constant", amplitude: ampNa, start_ms: 0, end_ms: durationMs },
  };

  const sim = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/biophys/simulate", baseCfg),
  });
  const fiCurve = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/biophys/fi-curve", { config: baseCfg }),
  });
  const vClamp = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/biophys/voltage-clamp", { v_hold_mv: -65, v_step_mv: -20 }),
  });
  const perturb = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/biophys/perturb", {
        config: baseCfg,
        kind: perturbKind,
        target_indices: [0, 1, 2, 3, 4],
        n_trials: 3,
        n_random_controls: 2,
      }),
  });
  const plasticity = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/biophys/plasticity", { duration_ms: 200, neuromodulator_gain: 1.0 }),
  });
  const dynamics = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/biophys/dynamics", baseCfg),
  });
  const sensory = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/biophys/closed-loop", { n_steps: 80, angular_velocity_deg_per_step: 3.0 }),
  });

  const firstTrace = (sim.data?.v_traces_mv as number[][] | undefined)?.map((row) => row[0]) ?? [];

  return (
    <div style={{ padding: 14, display: "grid", gridTemplateColumns: "310px 1fr", gap: 12, height: "100%", overflow: "auto" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title">
          <span>Virtual BioLab (5G)</span>
          <span className="badge warn">EXPLORATORY_BIOLOGICAL</span>
        </div>
        <div className="kv"><span>Connectome</span><span className="mono">{datasetVersion}</span></div>
        <div className="kv"><span>Selected 3D Neuron</span><span className="mono">{selectedBodyId ?? "Population"}</span></div>

        <label>Neuron Model
          <select value={modelType} onChange={(e) => setModelType(e.target.value as any)} style={{ width: "100%" }}>
            <option value="lif">Leaky Integrate-and-Fire (LIF)</option>
            <option value="adex">Adaptive Exponential (AdEx)</option>
            <option value="izhikevich">Izhikevich</option>
            <option value="hodgkin_huxley">Hodgkin-Huxley (RK4, dt=0.025)</option>
            <option value="rate">Rate-Based</option>
          </select>
        </label>
        <label>Solver
          <select value={solver} onChange={(e) => setSolver(e.target.value as any)} style={{ width: "100%" }}>
            <option value="exp_euler">Exponential Euler</option>
            <option value="euler">Forward Euler</option>
            <option value="rk4">Runge-Kutta 4 (HH)</option>
          </select>
        </label>
        <label>Synapses
          <select value={synMode} onChange={(e) => setSynMode(e.target.value as any)} style={{ width: "100%" }}>
            <option value="current">Current-Based</option>
            <option value="conductance">Conductance-Based</option>
          </select>
        </label>
        <label>Compute Device
          <select value={device} onChange={(e) => setDevice(e.target.value as any)} style={{ width: "100%" }}>
            <option value="auto">Auto (RTX 5070 CUDA / CPU)</option>
            <option value="cuda">CUDA GPU</option>
            <option value="cpu">CPU Reference</option>
          </select>
        </label>
        <label>Stimulus (nA) <input type="number" step={0.2} value={ampNa} onChange={(e) => setAmpNa(Number(e.target.value))} /></label>
        <label>Duration (ms) <input type="number" step={20} min={20} max={500} value={durationMs} onChange={(e) => setDurationMs(Number(e.target.value))} /></label>

        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          <button type="button" className={subTab === "electrophys" ? "active" : ""} onClick={() => setSubTab("electrophys")}>Electrophys</button>
          <button type="button" className={subTab === "perturb" ? "active" : ""} onClick={() => setSubTab("perturb")}>Perturb</button>
          <button type="button" className={subTab === "plasticity" ? "active" : ""} onClick={() => setSubTab("plasticity")}>Plasticity</button>
          <button type="button" className={subTab === "dynamics" ? "active" : ""} onClick={() => setSubTab("dynamics")}>Dynamics</button>
          <button type="button" className={subTab === "sensory" ? "active" : ""} onClick={() => setSubTab("sensory")}>Sensory</button>
        </div>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 10, overflow: "auto" }}>
        {subTab === "electrophys" && (
          <>
            <div style={{ display: "flex", gap: 6 }}>
              <button className="primary" type="button" onClick={() => sim.mutate()} disabled={sim.isPending}>
                {sim.isPending ? "Simulating..." : "Run Current-Clamp"}
              </button>
              <button type="button" onClick={() => fiCurve.mutate()} disabled={fiCurve.isPending}>Run F-I Curve</button>
              <button type="button" onClick={() => vClamp.mutate()} disabled={vClamp.isPending}>Run Voltage-Clamp</button>
              {sim.data && (
                <button type="button" onClick={() => downloadText(`biolab_${datasetVersion}_${modelType}.json`, JSON.stringify(sim.data, null, 2), "application/json")}>
                  Export JSON
                </button>
              )}
            </div>
            {sim.data && (
              <>
                <div className="card">
                  <div className="card-title">
                    <span>Biophysical Output ({String(sim.data.device_used)}) · {String(sim.data.capability_level)}</span>
                    <span className="badge pass">{String(sim.data.elapsed_ms)} ms</span>
                  </div>
                  <div className="kv"><span>Total Spikes / Mean Rate</span><span className="mono">{sim.data.total_spikes} / {Number(sim.data.mean_firing_rate_hz).toFixed(2)} Hz</span></div>
                  <div className="kv"><span>ISI Mean / CV / Synchrony</span><span className="mono">{sim.data.electrophysiology.isi_mean_ms} ms / {sim.data.electrophysiology.isi_cv} / {sim.data.electrophysiology.synchrony_chi}</span></div>
                  <div className="kv"><span>Dominant LFP-Proxy Freq</span><span className="mono">{sim.data.electrophysiology.dominant_oscillation_hz} Hz</span></div>
                  <p style={{ fontSize: 11, color: "var(--warn)", marginTop: 4 }}>{String(sim.data.epistemic_note)} {String(sim.data.lfp_proxy_note)}</p>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                  <TimeSeriesPlot title="Membrane Potential (Neuron 0)" unit="mV" values={firstTrace} epistemicTag="EXPLORATORY" />
                  <TimeSeriesPlot title="Simulated LFP Proxy (Mean V_m)" unit="mV" values={sim.data.lfp_proxy_mv} epistemicTag="EXPLORATORY" />
                </div>
              </>
            )}
            {fiCurve.data && (
              <TimeSeriesPlot title="Frequency-Current (F-I) Curve" unit="Hz" values={fiCurve.data.mean_firing_rates_hz} epistemicTag="EXPLORATORY" />
            )}
            {vClamp.data && (
              <TimeSeriesPlot title="Voltage-Clamp Current Trace" unit="nA" values={vClamp.data.i_clamp_na} epistemicTag="EXPLORATORY" />
            )}
          </>
        )}

        {subTab === "perturb" && (
          <>
            <div style={{ display: "flex", gap: 6 }}>
              <select value={perturbKind} onChange={(e) => setPerturbKind(e.target.value)}>
                <option value="silencing">Silencing</option>
                <option value="activation">Activation</option>
                <option value="optogenetic_pulse">Optogenetic Pulse</option>
                <option value="synaptic_blocking">Synaptic Blocking</option>
                <option value="weight_scaling">Weight Scaling</option>
                <option value="noise_injection">Noise Injection</option>
                <option value="delay_perturbation">Delay Perturbation</option>
              </select>
              <button className="primary" type="button" onClick={() => perturb.mutate()} disabled={perturb.isPending}>
                Run Perturbation Study
              </button>
            </div>
            {perturb.data && (
              <>
                <div className="card">
                  <div className="card-title"><span>Perturbation Summary</span><span className="badge warn">{String(perturb.data.epistemic_tag)}</span></div>
                  <div className="kv"><span>Mean Delta Rate / Cohen's d</span><span className="mono">{perturb.data.mean_delta_hz} Hz / {perturb.data.cohens_d}</span></div>
                  <p style={{ fontSize: 11, color: "var(--warn)", marginTop: 4 }}>{String(perturb.data.disclaimer)}</p>
                </div>
                <UncertaintyDistributionPlot
                  title="Baseline vs Perturbation vs Random Control (Hz)"
                  unit="Hz"
                  epistemicTag="IN_SILICO_CAUSAL"
                  data={[
                    { label: "Baseline", value: Number(perturb.data.baseline_rates_hz[0] ?? 0), color: "var(--pass)" },
                    { label: perturbKind, value: Number(perturb.data.perturbed_rates_hz[0] ?? 0), color: "var(--err)" },
                    { label: "RandCtrl", value: Number(perturb.data.random_control_rates_hz[0] ?? 0), color: "var(--warn)" },
                  ]}
                />
              </>
            )}
          </>
        )}

        {subTab === "plasticity" && (
          <>
            <button className="primary" type="button" onClick={() => plasticity.mutate()} disabled={plasticity.isPending}>
              Run STDP + STP + Homeostasis
            </button>
            {plasticity.data && (
              <>
                <div className="card">
                  <div className="kv"><span>Initial / Final Mean Weight</span><span className="mono">{plasticity.data.initial_mean_weight} / {plasticity.data.final_mean_weight}</span></div>
                  <div className="kv"><span>Bounded Within [0, 1.5]</span><span className="badge pass">{String(plasticity.data.bounded_within_limits)}</span></div>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                  <TimeSeriesPlot title="Synaptic Weight Evolution" unit="w" values={plasticity.data.mean_weight_trace} epistemicTag="EXPLORATORY" />
                  <TimeSeriesPlot title="STDP Window (dw vs dt)" unit="dw" values={plasticity.data.stdp_window.delta_w} epistemicTag="EXPLORATORY" />
                </div>
              </>
            )}
          </>
        )}

        {subTab === "dynamics" && (
          <>
            <button className="primary" type="button" onClick={() => dynamics.mutate()} disabled={dynamics.isPending}>
              Analyze Fixed-Point Stability &amp; PCA
            </button>
            {dynamics.data && (
              <div className="card">
                <div className="card-title"><span>Nonlinear Dynamics &amp; Stability</span><span className={`badge ${dynamics.data.locally_stable ? "pass" : "warn"}`}>{dynamics.data.locally_stable ? "LOCALLY_STABLE" : "UNSTABLE_MODES"}</span></div>
                <div className="kv"><span>Max Real Eigenvalue</span><span className="mono">{String(dynamics.data.jacobian_max_real_eig)}</span></div>
                <div className="kv"><span>E/I Balance Ratio</span><span className="mono">{String(dynamics.data.ei_balance_ratio)}</span></div>
                <div className="kv"><span>Structural-Functional Corr</span><span className="mono">{String(dynamics.data.structural_functional_corr)}</span></div>
                <div className="kv"><span>PCA Explained Var (Top 3)</span><span className="mono">{(dynamics.data.pca_explained_variance_ratio ?? []).slice(0, 3).join(", ")}</span></div>
              </div>
            )}
          </>
        )}

        {subTab === "sensory" && (
          <>
            <button className="primary" type="button" onClick={() => sensory.mutate()} disabled={sensory.isPending}>
              Run Closed-Loop Compass Landmark Env
            </button>
            {sensory.data && (
              <>
                <div className="card">
                  <div className="kv"><span>Mean / Final Tracking Error</span><span className="mono">{sensory.data.mean_tracking_error_deg} / {sensory.data.final_tracking_error_deg} deg</span></div>
                  <p style={{ fontSize: 11, color: "var(--warn)", marginTop: 4 }}>{String(sensory.data.embodiment_disclaimer)}</p>
                </div>
                <TimeSeriesPlot title="Closed-Loop Decoded Heading (deg)" unit="deg" values={sensory.data.decoded_heading_deg} epistemicTag="EXPLORATORY" />
              </>
            )}
          </>
        )}
      </div>
    </div>
  );
};
