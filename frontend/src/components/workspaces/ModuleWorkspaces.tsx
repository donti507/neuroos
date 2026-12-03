import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost, downloadText } from "../../api/client";
import { useNeuroStore } from "../../store/useNeuroStore";
import {
  ActivityHeatmap,
  ConnectivityMatrixChart,
  EigenvalueSpectrumPlot,
  PolarHeadingPlot,
  TimeSeriesPlot,
  UncertaintyDistributionPlot,
} from "../charts/ScientificCharts";

export const TwinWorkspace: React.FC = () => {
  const { datasetVersion, targetVersion, setTargetVersion } = useNeuroStore();
  const [steps, setSteps] = useState(40);
  const [scale, setScale] = useState(1.0);
  const [seed, setSeed] = useState(0);
  const [useTransplant, setUseTransplant] = useState(false);

  const sim = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/twin/simulate", {
        version: datasetVersion,
        target_version: useTransplant ? targetVersion : null,
        steps,
        scale,
        seed,
        n_headings: 16,
        device: "auto",
        include_trajectory: true,
      }),
  });

  const traj = sim.data?.trajectory as Record<string, any> | undefined;

  return (
    <div style={{ padding: 14, display: "grid", gridTemplateColumns: "300px 1fr", gap: 12, height: "100%", overflow: "auto" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title"><span>NeuroTwin Simulator</span><span className="badge pass">ESTABLISHED_V2</span></div>
        <div className="kv"><span>Source</span><span className="mono">{datasetVersion}</span></div>
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          <button type="button" onClick={() => { setScale(1.0); setSteps(40); setUseTransplant(false); }}>Preset: Baseline</button>
          <button type="button" onClick={() => { setScale(0.98); setSteps(40); setUseTransplant(false); }}>Scale 0.98</button>
          <button type="button" onClick={() => { setScale(1.02); setSteps(40); setUseTransplant(false); }}>Scale 1.02</button>
        </div>
        <label><input type="checkbox" checked={useTransplant} onChange={(e) => setUseTransplant(e.target.checked)} /> Transplant to target:</label>
        <select value={targetVersion} onChange={(e) => setTargetVersion(e.target.value)} disabled={!useTransplant}>
          <option value="mcns">mcns</option>
          <option value="hemibrain">hemibrain</option>
          <option value="banc">banc</option>
          <option value="fafb_buhmann">fafb_buhmann</option>
        </select>
        <label>Steps <input type="number" value={steps} min={10} max={200} onChange={(e) => setSteps(Number(e.target.value))} /></label>
        <label>Weight Scale <input type="number" step={0.01} value={scale} min={0.5} max={1.5} onChange={(e) => setScale(Number(e.target.value))} /></label>
        <label>Seed <input type="number" value={seed} min={0} max={10} onChange={(e) => setSeed(Number(e.target.value))} /></label>
        <button className="primary" type="button" onClick={() => sim.mutate()} disabled={sim.isPending}>
          {sim.isPending ? "Simulating..." : "Run NeuroTwin"}
        </button>
        {sim.data && (
          <button type="button" onClick={() => downloadText(`neurotwin_${datasetVersion}.json`, JSON.stringify(sim.data, null, 2), "application/json")}>
            Export JSON
          </button>
        )}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 10, overflow: "auto" }}>
        {sim.data ? (
          <>
            <div className="card">
              <div className="card-title">
                <span>Simulated Output ({String(sim.data.device_used)}) · Not Biological Recording</span>
                <span className="badge pass">{String(sim.data.epistemic_tag)}</span>
              </div>
              <div className="kv"><span>Hold Error (40 steps)</span><span className="mono">{Number(sim.data.error_40).toFixed(4)} deg</span></div>
              <div className="kv"><span>Bump Lost ({String(sim.data.bump_lost_definition)})</span><span className="mono">{(Number(sim.data.bump_lost_fraction) * 100).toFixed(1)} %</span></div>
              <div className="kv"><span>Readout Amp Flag</span><span className="mono">{(Number(sim.data.readout_amp_ratio_flag_fraction) * 100).toFixed(1)} %</span></div>
            </div>
            {traj && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                <TimeSeriesPlot title="Mean Heading Error" unit="deg" values={traj.error_trace_deg} epistemicTag="ESTABLISHED_V2" />
                <TimeSeriesPlot title="Mean Bump Amplitude Ratio" unit="ratio" values={traj.amp_ratio_mean} epistemicTag="ESTABLISHED_V2" bounds={[0.5, 2.0]} />
                <ActivityHeatmap title="EPG Simulated Activity" matrix={traj.epg_activity_trial0} epistemicTag="ESTABLISHED_V2" />
                <PolarHeadingPlot title="Final Decoded Headings" valuesDeg={traj.decoded_final_deg} epistemicTag="ESTABLISHED_V2" />
              </div>
            )}
          </>
        ) : (
          <div className="card" style={{ color: "var(--muted)" }}>Configure parameters or select a preset and click Run NeuroTwin.</div>
        )}
      </div>
    </div>
  );
};

export const TrustWorkspace: React.FC = () => {
  const { datasetVersion, targetVersion, setTargetVersion } = useNeuroStore();
  const [s, setS] = useState(0.02);
  const trust = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/trust/analyze", { source: datasetVersion, target: targetVersion, s, include_diagnostics: true }),
  });
  const diag = trust.data?.diagnostics as Record<string, any> | undefined;

  return (
    <div style={{ padding: 14, display: "grid", gridTemplateColumns: "300px 1fr", gap: 12, height: "100%", overflow: "auto" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title"><span>NeuroTrust Analysis</span><span className="badge warn">EXPLORATORY</span></div>
        <div className="kv"><span>Source</span><span className="mono">{datasetVersion}</span></div>
        <label>Target Reconstruction
          <select value={targetVersion} onChange={(e) => setTargetVersion(e.target.value)} style={{ width: "100%" }}>
            <option value="mcns">mcns</option>
            <option value="hemibrain">hemibrain</option>
            <option value="banc">banc</option>
            <option value="fafb_buhmann">fafb_buhmann</option>
          </select>
        </label>
        <label>Perturbation s <input type="number" step={0.01} value={s} min={0.01} max={1} onChange={(e) => setS(Number(e.target.value))} /></label>
        <button className="primary" type="button" onClick={() => trust.mutate()} disabled={trust.isPending}>
          {trust.isPending ? "Analyzing..." : "Run NeuroTrust"}
        </button>
        {trust.data && (
          <button type="button" onClick={() => downloadText(`neurotrust_${datasetVersion}_${targetVersion}.json`, JSON.stringify(trust.data, null, 2), "application/json")}>
            Export JSON
          </button>
        )}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 10, overflow: "auto" }}>
        {trust.data ? (
          <>
            <div className="card">
              <div className="card-title"><span>Distance &amp; Stability Summary</span><span className="badge warn">H1/M1/M5 EXPLORATORY</span></div>
              <div className="kv"><span>Wiring Map Distance (ESTABLISHED_V2)</span><span className="mono">{Number(trust.data.wiring_map_distance).toFixed(6)}</span></div>
              <div className="kv"><span>H1 Slow-Subspace Valid Fraction</span><span className="mono">{diag ? `${(diag.h1.valid_fraction * 100).toFixed(1)}%` : String(trust.data.h1_valid)}</span></div>
              <div className="kv"><span>M1 z_theta Mean (EXPLORATORY)</span><span className="mono">{Number(trust.data.m1_z_theta_mean).toFixed(4)}</span></div>
              <div className="kv"><span>Non-Normal Henrici / Transient Amp</span><span className="mono">{diag ? `${diag.non_normal.henrici_relative.toFixed(3)} / ${diag.non_normal.transient_amp_max.toFixed(3)}` : "—"}</span></div>
              <p style={{ fontSize: 11, color: "var(--warn)", marginTop: 6 }}>{String(trust.data.capability_note)}</p>
            </div>
            {diag && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                <ConnectivityMatrixChart labels={diag.family_labels} matrix={diag.family_delta_matrix} title="Signed Weight Delta (Target - Source)" unit="norm W" />
                <EigenvalueSpectrumPlot lam1={diag.spectrum.lam1_per_state} lam2={diag.spectrum.lam2_per_state} unstable={diag.spectrum.unstable_amplitude} />
              </div>
            )}
          </>
        ) : (
          <div className="card" style={{ color: "var(--muted)" }}>Run NeuroTrust to inspect wiring differences, eigenvalue spectra, and exploratory drift predictors.</div>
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
      apiPost<Record<string, any>>("/api/v1/causal/intervene", {
        version: datasetVersion,
        target_prefix: prefix,
        n_headings: 16,
        n_random_controls: nCtrl,
      }),
  });
  return (
    <div style={{ padding: 14, display: "grid", gridTemplateColumns: "300px 1fr", gap: 12, height: "100%", overflow: "auto" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="card-title"><span>In-Silico Intervention Lab</span><span className="badge warn">IN_SILICO_CAUSAL</span></div>
        <label>Target Cell Prefix <input type="text" value={prefix} onChange={(e) => setPrefix(e.target.value)} /></label>
        <label>Matched Random Controls <input type="number" min={0} max={5} value={nCtrl} onChange={(e) => setNCtrl(Number(e.target.value))} /></label>
        <button className="primary" type="button" onClick={() => causal.mutate()} disabled={causal.isPending}>
          {causal.isPending ? "Running Ablation..." : "Run Silencing"}
        </button>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {causal.data ? (
          <>
            <div className="card">
              <div className="card-title"><span>Ablation Results</span><span className="badge warn">IN_SILICO_CAUSAL</span></div>
              <p style={{ fontSize: 11, color: "var(--warn)", marginBottom: 6 }}>{String(causal.data.disclaimer)}</p>
              <div className="kv"><span>Neurons Silenced</span><span className="mono">{String(causal.data.n_silenced)}</span></div>
              <div className="kv"><span>Pre / Post Error (40 steps)</span><span className="mono">{Number(causal.data.pre_error_40).toFixed(3)} / {Number(causal.data.post_error_40).toFixed(3)} deg</span></div>
              <div className="kv"><span>Matched Random Control Mean</span><span className="mono">{causal.data.random_control_error_40_mean !== null ? `${Number(causal.data.random_control_error_40_mean).toFixed(3)} deg` : "N/A"}</span></div>
              <div className="kv"><span>Ripser H1 Pass (Pre / Post)</span><span className="mono">{String(causal.data.pre_geometry.h1_pass)} / {String(causal.data.post_geometry.h1_pass)}</span></div>
            </div>
            <UncertaintyDistributionPlot
              title="In-Silico Silencing vs Matched Random Control"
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
  const [releaseB, setReleaseB] = useState("fafb_buhmann");
  const proof = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/proof/prioritize", { version: datasetVersion, release_b: releaseB || null, n_headings: 8 }),
  });
  const fdCheck = useMutation<Record<string, any>>({
    mutationFn: () => {
      const top = (proof.data?.top_edges as Array<Record<string, any>> | undefined)?.slice(0, 2) ?? [];
      return apiPost<Record<string, any>>("/api/v1/proof/verify-fd", {
        version: datasetVersion,
        edge_pairs: top.map((r) => [r.pre_idx, r.post_idx]),
      });
    },
  });
  return (
    <div style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10, overflow: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <span><strong>NeuroProof Function-Aware Prioritization</strong> <span className="badge warn">EXPLORATORY</span></span>
        <div style={{ display: "flex", gap: 6 }}>
          <input type="text" value={releaseB} onChange={(e) => setReleaseB(e.target.value)} placeholder="Compare release (optional)" />
          <button className="primary" type="button" onClick={() => proof.mutate()} disabled={proof.isPending}>
            {proof.isPending ? "Scoring..." : "Rank Sensitive Synapses"}
          </button>
          {proof.data && (
            <button type="button" onClick={() => fdCheck.mutate()} disabled={fdCheck.isPending}>
              {fdCheck.isPending ? "Verifying FD..." : "Verify Nonlinear FD"}
            </button>
          )}
        </div>
      </div>
      {proof.data?.release_diff && (
        <div className="card">
          <div className="card-title"><span>bodyId-Aligned Release Diff</span><span className="badge pass">V3_AUDIT</span></div>
          <div className="kv"><span>Common Neurons</span><span className="mono">{String(proof.data.release_diff.n_common_neurons)}</span></div>
          <div className="kv"><span>Added / Removed / &gt;1.5x Changed</span><span className="mono">{String(proof.data.release_diff.added_edges)} / {String(proof.data.release_diff.removed_edges)} / {String(proof.data.release_diff.changed_gt_1_5x)}</span></div>
        </div>
      )}
      {fdCheck.data && (
        <div className="card">
          <div className="card-title"><span>Nonlinear Finite-Difference Check (Top-2 Edges)</span><span className="badge warn">EXPLORATORY</span></div>
          {(fdCheck.data.results as Array<Record<string, any>>).map((r, i) => (
            <div key={i} className="kv">
              <span className="mono">Edge ({r.pre_idx} -&gt; {r.post_idx})</span>
              <span className="mono">Analytical {Number(r.analytical).toExponential(2)} vs Nonlinear FD {Number(r.nonlinear_fd).toExponential(2)} (rel {(Number(r.rel_error) * 100).toFixed(1)}%)</span>
            </div>
          ))}
        </div>
      )}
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
      apiPost<Record<string, any>>("/api/v1/experiment/design", {
        candidates: [
          { name: "K=4_low_tau", n_flies: 4, networks_per_fly: 3, tau_fly: 0.3, sigma_net: 0.2 },
          { name: "K=8_fresh_flies", n_flies: 8, networks_per_fly: 3, tau_fly: 0.3, sigma_net: 0.2 },
          { name: "K=4_high_tau", n_flies: 4, networks_per_fly: 3, tau_fly: 1.0, sigma_net: 0.2 },
        ],
      }),
  });
  const stats = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/experiment/stats", {
        fly_effects: [0.5, 0.4, 0.6, 0.55],
        tost_diffs: [-8.0, 2.0, -3.0, 5.0],
        margin: 15.0,
      }),
  });

  return (
    <div style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10, overflow: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><strong>NeuroExperiment Design &amp; Animal-Level Inference</strong> <span className="badge warn">EXPLORATORY</span></span>
        <div style={{ display: "flex", gap: 6 }}>
          <button className="primary" type="button" onClick={() => exp.mutate()} disabled={exp.isPending}>Rank EIG Designs</button>
          <button type="button" onClick={() => stats.mutate()} disabled={stats.isPending}>Run Fix B Stats (K=4 Demo)</button>
        </div>
      </div>
      <div className="card">
        <span className="badge warn">STATISTICAL ASSUMPTION</span>
        <p style={{ fontSize: 11, color: "var(--muted)", marginTop: 4 }}>
          Independent animals (K) are never equated with simulation seeds. With K=4 archived flies, exact sign-flip min p = 0.0625 (1/16) and S_4 permutation min p = 0.0417 (1/24); fresh animals (K &gt;= 8) are required for Holm-corrected confirmatory testing.
        </p>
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
      {stats.data && (
        <div className="card">
          <div className="card-title"><span>Fix B Diagnostics</span><span className="badge pass">V3_AUDIT</span></div>
          <div className="kv"><span>Sign-Flip p (K=4)</span><span className="mono">{Number(stats.data.sign_flip.p_one_sided).toFixed(4)} (min {stats.data.sign_flip.min_achievable_p})</span></div>
          <div className="kv"><span>Student-t 90% TOST CI</span><span className="mono">[{Number(stats.data.tost.ci90_low).toFixed(2)}, {Number(stats.data.tost.ci90_high).toFixed(2)}] deg (equiv: {String(stats.data.tost.equivalent)})</span></div>
        </div>
      )}
    </div>
  );
};

export const ReproduceWorkspace: React.FC = () => {
  const { datasetVersion } = useNeuroStore();
  const rep = useMutation<Record<string, any>>({ mutationFn: () => apiPost<Record<string, any>>("/api/v1/reproduce/verify") });
  const jobsQuery = useQuery<Array<Record<string, any>>>({
    queryKey: ["jobs"],
    queryFn: () => apiGet<Array<Record<string, any>>>("/api/v1/jobs?limit=20"),
  });

  return (
    <div style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10, overflow: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span><strong>NeuroReproduce Provenance &amp; 46-Case Parity Gate</strong> <span className="badge pass">ESTABLISHED_V2</span></span>
        <div style={{ display: "flex", gap: 6 }}>
          <button className="primary" type="button" onClick={() => rep.mutate()} disabled={rep.isPending}>
            {rep.isPending ? "Verifying 46 Cases..." : "Run 46-Case Parity Gate"}
          </button>
          <button
            type="button"
            onClick={async () => {
              const res = await fetch(`/api/v1/reproduce/export-script?version=${datasetVersion}&steps=40&seed=0`);
              downloadText(`reproduce_${datasetVersion}.py`, await res.text(), "text/x-python");
            }}
          >
            Export Python Script
          </button>
        </div>
      </div>
      {rep.data && (
        <div className="card">
          <div className="kv"><span>Cases Checked</span><span className="mono">{String(rep.data.parity.cases_checked)}</span></div>
          <div className="kv"><span>Max Abs Diff</span><span className="mono">{Number(rep.data.parity.max_abs_diff_deg).toFixed(6)} deg</span></div>
          <div className="kv"><span>Passed (&lt;= 0.05 deg)</span><span className="badge pass">{String(rep.data.parity.passed)}</span></div>
          <div className="kv"><span>Git SHA / Python</span><span className="mono">{String(rep.data.provenance.git_sha)} · {String(rep.data.provenance.python_version)}</span></div>
        </div>
      )}
      <div className="card" style={{ overflow: "auto" }}>
        <div className="card-title"><span>Persisted Job History (SQLite jobs.db)</span><button type="button" onClick={() => jobsQuery.refetch()}>Refresh</button></div>
        <table className="sci-table mono">
          <thead><tr><th>job_id</th><th>module</th><th>status</th><th>cache_hit</th><th>created_at_utc</th></tr></thead>
          <tbody>
            {(jobsQuery.data ?? []).map((j) => (
              <tr key={String(j.job_id)}>
                <td>{String(j.job_id).slice(0, 8)}...</td>
                <td>{String(j.module)}</td>
                <td>{String(j.status)}</td>
                <td>{String(j.cache_hit)}</td>
                <td>{String(j.created_at_utc)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
