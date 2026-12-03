import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { apiPost } from "../../api/client";
import { useNeuroStore } from "../../store/useNeuroStore";
import { PolarHeadingPlot, UncertaintyDistributionPlot } from "../charts/ScientificCharts";

export const TwinWorkspace: React.FC = () => {
  const { datasetVersion, targetVersion } = useNeuroStore();
  const [steps, setSteps] = useState(40);
  const [scale, setScale] = useState(1.0);
  const [seed, setSeed] = useState(0);
  const [useTransplant, setUseTransplant] = useState(false);

  const sim = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, unknown>>("/api/v1/twin/simulate", {
        version: datasetVersion,
        target_version: useTransplant ? targetVersion : null,
        steps,
        scale,
        seed,
        n_headings: 16,
        device: "auto",
      }),
  });

  return (
    <div style={{ padding: 16, display: "grid", gridTemplateColumns: "300px 1fr", gap: 12, height: "100%", overflow: "auto" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title"><span>NeuroTwin Configuration</span><span className="badge pass">ESTABLISHED_V2</span></div>
        <label>Source: <span className="mono">{datasetVersion}</span></label>
        <label><input type="checkbox" checked={useTransplant} onChange={(e) => setUseTransplant(e.target.checked)} /> Transplant to <span className="mono">{targetVersion}</span></label>
        <label>Steps <input type="number" value={steps} min={10} max={400} onChange={(e) => setSteps(Number(e.target.value))} /></label>
        <label>Weight Scale <input type="number" step={0.01} value={scale} min={0.5} max={1.5} onChange={(e) => setScale(Number(e.target.value))} /></label>
        <label>Seed <input type="number" value={seed} min={0} max={10} onChange={(e) => setSeed(Number(e.target.value))} /></label>
        <button className="primary" type="button" onClick={() => sim.mutate()} disabled={sim.isPending}>
          {sim.isPending ? "Running Simulation..." : "Run NeuroTwin"}
        </button>
        {sim.isError && <span className="badge err">{(sim.error as Error).message}</span>}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {sim.data ? (
          <>
            <div className="card">
              <div className="card-title">
                <span>Simulation Output ({String(sim.data.device_used)})</span>
                <span className="badge pass">{String(sim.data.epistemic_tag)} · Validated Parity</span>
              </div>
              <div className="kv"><span>Hold Error (40 steps)</span><span className="mono">{Number(sim.data.error_40).toFixed(4)} deg</span></div>
              <div className="kv"><span>Hold Error (200 steps)</span><span className="mono">{sim.data.error_200 !== null ? `${Number(sim.data.error_200).toFixed(4)} deg` : "N/A (<200 steps)"}</span></div>
              <div className="kv"><span>Bump Lost ({String(sim.data.bump_lost_definition)})</span><span className="mono">{(Number(sim.data.bump_lost_fraction) * 100).toFixed(1)} %</span></div>
              <div className="kv"><span>Readout Amp Flag</span><span className="mono">{(Number(sim.data.readout_amp_ratio_flag_fraction) * 100).toFixed(1)} %</span></div>
              <div className="kv"><span>Cache Hit</span><span className="mono">{String(sim.data.cache_hit)}</span></div>
            </div>
            <PolarHeadingPlot
              title="Mean Error Vector"
              valuesDeg={[Number(sim.data.error_40)]}
              epistemicTag={String(sim.data.epistemic_tag)}
            />
          </>
        ) : (
          <div className="card" style={{ color: "var(--muted)" }}>Configure parameters and run NeuroTwin to inspect real backend telemetry.</div>
        )}
      </div>
    </div>
  );
};

export const TrustWorkspace: React.FC = () => {
  const { datasetVersion, targetVersion } = useNeuroStore();
  const [s, setS] = useState(0.02);
  const trust = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, unknown>>("/api/v1/trust/analyze", { source: datasetVersion, target: targetVersion, s }),
  });
  return (
    <div style={{ padding: 16, display: "grid", gridTemplateColumns: "300px 1fr", gap: 12 }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title"><span>NeuroTrust Analysis</span><span className="badge warn">EXPLORATORY</span></div>
        <div className="kv"><span>Source</span><span className="mono">{datasetVersion}</span></div>
        <div className="kv"><span>Target</span><span className="mono">{targetVersion}</span></div>
        <label>Perturbation s <input type="number" step={0.01} value={s} min={0.01} max={1} onChange={(e) => setS(Number(e.target.value))} /></label>
        <button className="primary" type="button" onClick={() => trust.mutate()} disabled={trust.isPending}>
          {trust.isPending ? "Analyzing..." : "Run NeuroTrust"}
        </button>
      </div>
      <div className="card">
        <div className="card-title"><span>Distance &amp; Drift Diagnostics</span><span className="badge warn">H1/M1/M5 EXPLORATORY</span></div>
        {trust.data ? (
          <>
            <div className="kv"><span>Wiring Map Distance (ESTABLISHED_V2)</span><span className="mono">{Number(trust.data.wiring_map_distance).toFixed(6)}</span></div>
            <div className="kv"><span>H1 Slow-Subspace Valid</span><span className="mono">{String(trust.data.h1_valid)}</span></div>
            <div className="kv"><span>M1 z_theta Mean (EXPLORATORY)</span><span className="mono">{Number(trust.data.m1_z_theta_mean).toFixed(4)}</span></div>
            <div className="kv"><span>M5 Regimes</span><span className="mono">{(trust.data.m5_regimes as string[]).join(", ")}</span></div>
            <p style={{ fontSize: 11, color: "var(--warn)", marginTop: 8 }}>{String(trust.data.capability_note)}</p>
          </>
        ) : (
          <span style={{ color: "var(--muted)" }}>Run NeuroTrust to compute cross-connectome distance and exploratory drift predictors.</span>
        )}
      </div>
    </div>
  );
};

export const CausalWorkspace: React.FC = () => {
  const { datasetVersion } = useNeuroStore();
  const [prefix, setPrefix] = useState("Delta7");
  const [nCtrl, setNCtrl] = useState(1);
  const causal = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, unknown>>("/api/v1/causal/intervene", {
        version: datasetVersion,
        target_prefix: prefix,
        n_headings: 16,
        n_random_controls: nCtrl,
      }),
  });
  return (
    <div style={{ padding: 16, display: "grid", gridTemplateColumns: "300px 1fr", gap: 12 }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title"><span>In-Silico Silencing</span><span className="badge warn">IN_SILICO_CAUSAL</span></div>
        <label>Target Prefix <input type="text" value={prefix} onChange={(e) => setPrefix(e.target.value)} /></label>
        <label>Matched Random Controls <input type="number" min={0} max={5} value={nCtrl} onChange={(e) => setNCtrl(Number(e.target.value))} /></label>
        <button className="primary" type="button" onClick={() => causal.mutate()} disabled={causal.isPending}>
          {causal.isPending ? "Running Ablation..." : "Run Silencing"}
        </button>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {causal.data ? (
          <>
            <div className="card">
              <div className="card-title"><span>Ablation Results</span><span className="badge warn">IN_SILICO_CAUSAL</span></div>
              <p style={{ fontSize: 11, color: "var(--warn)", marginBottom: 6 }}>{String(causal.data.disclaimer)}</p>
              <div className="kv"><span>Neurons Silenced</span><span className="mono">{String(causal.data.n_silenced)}</span></div>
              <div className="kv"><span>Pre-Ablation Error (40 steps)</span><span className="mono">{Number(causal.data.pre_error_40).toFixed(3)} deg</span></div>
              <div className="kv"><span>Post-Ablation Error (40 steps)</span><span className="mono">{Number(causal.data.post_error_40).toFixed(3)} deg</span></div>
              <div className="kv"><span>Matched Random Control Mean</span><span className="mono">{causal.data.random_control_error_40_mean !== null ? `${Number(causal.data.random_control_error_40_mean).toFixed(3)} deg` : "N/A"}</span></div>
            </div>
            <UncertaintyDistributionPlot
              title="In-Silico Ablation vs Random Control"
              unit="deg"
              epistemicTag="IN_SILICO_CAUSAL"
              data={[
                { label: "Pre", value: Number(causal.data.pre_error_40), color: "var(--pass)" },
                { label: prefix, value: Number(causal.data.post_error_40), color: "var(--err)" },
                ...(causal.data.random_control_error_40_mean !== null
                  ? [{ label: "RandCtrl", value: Number(causal.data.random_control_error_40_mean), color: "var(--warn)" }]
                  : []),
              ]}
            />
          </>
        ) : (
          <div className="card" style={{ color: "var(--muted)" }}>Configure target cell prefix and matched random controls.</div>
        )}
      </div>
    </div>
  );
};

export const ProofWorkspace: React.FC = () => {
  const { datasetVersion } = useNeuroStore();
  const proof = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, unknown>>("/api/v1/proof/prioritize", { version: datasetVersion, n_headings: 8 }),
  });
  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12, overflow: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><strong>NeuroProof Prioritization</strong> <span className="badge warn">EXPLORATORY</span></span>
        <button className="primary" type="button" onClick={() => proof.mutate()} disabled={proof.isPending}>
          {proof.isPending ? "Scoring Edges..." : "Rank Sensitive Synapses"}
        </button>
      </div>
      {proof.data && (
        <div className="card" style={{ overflow: "auto" }}>
          <table className="sci-table mono">
            <thead><tr><th>pre_id</th><th>post_id</th><th>pre_type</th><th>post_type</th><th>syn_count</th><th>drift_sensitivity</th><th>per_synapse</th></tr></thead>
            <tbody>
              {(proof.data.top_edges as Array<Record<string, unknown>>).map((r, i) => (
                <tr key={i}>
                  <td>{String(r.pre_id)}</td><td>{String(r.post_id)}</td><td>{String(r.pre_type)}</td><td>{String(r.post_type)}</td>
                  <td>{String(r.syn_count)}</td><td>{Number(r.drift_sensitivity).toExponential(3)}</td><td>{Number(r.sensitivity_per_synapse).toExponential(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export const ExperimentWorkspace: React.FC = () => {
  const exp = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, unknown>>("/api/v1/experiment/design", {
        candidates: [
          { name: "K=4_low_tau", n_flies: 4, networks_per_fly: 3, tau_fly: 0.3, sigma_net: 0.2 },
          { name: "K=8_fresh_flies", n_flies: 8, networks_per_fly: 3, tau_fly: 0.3, sigma_net: 0.2 },
          { name: "K=4_high_tau", n_flies: 4, networks_per_fly: 3, tau_fly: 1.0, sigma_net: 0.2 },
        ],
      }),
  });
  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><strong>NeuroExperiment Hierarchical EIG</strong> <span className="badge warn">EXPLORATORY</span></span>
        <button className="primary" type="button" onClick={() => exp.mutate()} disabled={exp.isPending}>Rank Candidate Designs</button>
      </div>
      {exp.data && (
        <UncertaintyDistributionPlot
          title="Hierarchical Fly Expected Information Gain"
          unit="nats"
          epistemicTag="EXPLORATORY"
          data={(exp.data.ranked_designs as Array<Record<string, unknown>>).map((d) => ({
            label: String(d.name),
            value: Number(d.eig_nats),
          }))}
        />
      )}
    </div>
  );
};

export const ReproduceWorkspace: React.FC = () => {
  const rep = useMutation<Record<string, any>>({ mutationFn: () => apiPost<Record<string, any>>("/api/v1/reproduce/verify") });
  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12, overflow: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><strong>NeuroReproduce 46-Case Parity Gate</strong> <span className="badge pass">ESTABLISHED_V2</span></span>
        <button className="primary" type="button" onClick={() => rep.mutate()} disabled={rep.isPending}>
          {rep.isPending ? "Verifying 46 Cases..." : "Run 46-Case Parity Gate"}
        </button>
      </div>
      {rep.data && (
        <div className="card">
          <div className="kv"><span>Cases Checked</span><span className="mono">{String((rep.data.parity as Record<string, unknown>).cases_checked)}</span></div>
          <div className="kv"><span>Max Abs Diff</span><span className="mono">{Number((rep.data.parity as Record<string, unknown>).max_abs_diff_deg).toFixed(6)} deg</span></div>
          <div className="kv"><span>Passed (&lt;= 0.05 deg)</span><span className="badge pass">{String((rep.data.parity as Record<string, unknown>).passed)}</span></div>
          <div className="kv"><span>Git SHA</span><span className="mono">{String((rep.data.provenance as Record<string, unknown>).git_sha)}</span></div>
        </div>
      )}
    </div>
  );
};
