import React, { useEffect, useState } from "react";

type ComputeTab = "monitor" | "queue" | "gpu_dist" | "hpc_cloud" | "budget_storage";

export const ComputeLabWorkspace: React.FC = () => {
  const [tab, setTab] = useState<ComputeTab>("monitor");
  const [monitor, setMonitor] = useState<Record<string, unknown> | null>(null);
  const [jobs, setJobs] = useState<Array<Record<string, unknown>>>([]);
  const [workers, setWorkers] = useState<Array<Record<string, unknown>>>([]);
  const [cloudTemplates, setCloudTemplates] = useState<Record<string, unknown> | null>(null);
  const [slurmProfile, setSlurmProfile] = useState("generic_slurm");
  const [slurmUseGpu, setSlurmUseGpu] = useState(true);
  const [slurmRes, setSlurmRes] = useState<Record<string, unknown> | null>(null);
  const [gpuRes, setGpuRes] = useState<Record<string, unknown> | null>(null);
  const [partRes, setPartRes] = useState<Record<string, unknown> | null>(null);
  const [nNeurons, setNNeurons] = useState(5000);
  const [batchSize, setBatchSize] = useState(8);
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const refreshMonitor = async () => {
    try {
      const [m, j, w] = await Promise.all([
        fetch("/api/v1/compute/monitor").then((r) => r.json()),
        fetch("/api/v1/compute/jobs?limit=30").then((r) => r.json()),
        fetch("/api/v1/compute/workers").then((r) => r.json()),
      ]);
      setMonitor(m);
      setJobs(Array.isArray(j) ? j : []);
      setWorkers(Array.isArray(w) ? w : []);
    } catch {
      // ignore initial poll errors
    }
  };

  useEffect(() => {
    refreshMonitor();
    fetch("/api/v1/compute/cloud/templates")
      .then((r) => r.json())
      .then(setCloudTemplates)
      .catch(() => {});
  }, []);

  const postJson = async (url: string, body: unknown) => {
    setBusy(true);
    setErrMsg(null);
    try {
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (!r.ok) {
        setErrMsg(data.detail || data.message || `HTTP ${r.status}`);
        return null;
      }
      await refreshMonitor();
      return data;
    } catch (e) {
      setErrMsg(String(e));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const sys = (monitor?.system as Record<string, unknown> | undefined) ?? {};
  const gpu = (monitor?.gpu as Record<string, unknown> | undefined) ?? {};
  const budget = (monitor?.budget as Record<string, unknown> | undefined) ?? {};
  const storage = (monitor?.storage as Record<string, unknown> | undefined) ?? {};

  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 16 }}>ComputeLab (5J) — Distributed, GPU, HPC &amp; Cloud Infrastructure</h2>
          <p style={{ margin: "2px 0 0", fontSize: 12, color: "var(--muted)" }}>
            Live system telemetry, persistent SQLite job queue, RTX 5070 CUDA batching, partitioned simulation, SLURM &amp; opt-in Cloud templates.
          </p>
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {(
            [
              ["monitor", "1. Live Monitor & Workers"],
              ["queue", "2. Job Queue"],
              ["gpu_dist", "3. GPU Batch & Partitioned Sim"],
              ["hpc_cloud", "4. HPC (SLURM) & Cloud"],
              ["budget_storage", "5. Budget & Storage"],
            ] as const
          ).map(([id, label]) => (
            <button key={id} type="button" className={`ws-tab ${tab === id ? "active" : ""}`} onClick={() => setTab(id)}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {errMsg && (
        <div className="card" style={{ borderColor: "#d9534f", background: "rgba(217,83,79,0.08)" }}>
          <strong>Compute Guard:</strong> {errMsg}
        </div>
      )}

      {tab === "monitor" && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div className="card">
            <div className="card-title">
              <span>Live System &amp; GPU Telemetry</span>
              <button type="button" onClick={refreshMonitor}>Refresh</button>
            </div>
            <div className="kv"><span>CPU Utilization</span><span className="mono">{String(sys.cpu_percent ?? "unavailable")}% ({String(sys.cpu_count_logical ?? "?")} logical)</span></div>
            <div className="kv"><span>System RAM Used / Total</span><span className="mono">{String(sys.ram_used_mb ?? "?")} / {String(sys.ram_total_mb ?? "?")} MB</span></div>
            <div className="kv"><span>CUDA Device</span><span className="mono">{String(gpu.device_name ?? "unavailable")}</span></div>
            <div className="kv"><span>VRAM Allocated / Total</span><span className="mono">{String(gpu.vram_allocated_mb ?? "unavailable")} / {String(gpu.vram_total_mb ?? "unavailable")} MB</span></div>
            <div className="kv"><span>GPU Core Utilization</span><span className="mono">{String(gpu.gpu_core_utilization_pct ?? "unavailable")}</span></div>
          </div>
          <div className="card">
            <div className="card-title"><span>Registered Workers ({workers.length})</span></div>
            {workers.map((w) => (
              <div key={String(w.worker_id)} className="kv">
                <span className="mono">{String(w.worker_id)} ({String(w.backend)})</span>
                <span className="badge accent">{String(w.status)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "queue" && (
        <div className="card">
          <div className="card-title">
            <span>Persistent Job Queue ({jobs.length})</span>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  postJson("/api/v1/compute/jobs", {
                    operation: "biophys_simulate",
                    backend: "local_sync_cpu",
                    payload: { n_neurons: 16, duration_ms: 20.0, device: "cpu" },
                  })
                }
              >
                Submit CPU Sim Job
              </button>
              <button type="button" disabled={busy} onClick={() => postJson("/api/v1/compute/jobs/recover", {})}>
                Recover Stale Jobs
              </button>
            </div>
          </div>
          <table style={{ width: "100%", fontSize: 12, borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                <th>Job ID</th>
                <th>Operation</th>
                <th>Backend</th>
                <th>State</th>
                <th>Runtime (s)</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={String(j.job_id)} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td className="mono">{String(j.job_id).slice(0, 8)}</td>
                  <td className="mono">{String(j.operation)}</td>
                  <td className="mono">{String(j.backend)}</td>
                  <td><span className="badge">{String(j.state)}</span></td>
                  <td className="mono">{j.runtime_s != null ? String(j.runtime_s) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "gpu_dist" && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div className="card">
            <div className="card-title">
              <span>GPU Batched Sparse Simulation (Synthetic)</span>
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  const res = await postJson("/api/v1/compute/gpu/batch", {
                    n_neurons: nNeurons,
                    batch_size: batchSize,
                    duration_ms: 50.0,
                    precision: "float32",
                    use_csr: true,
                    device: "auto",
                  });
                  if (res) setGpuRes(res);
                }}
              >
                Run GPU Batch
              </button>
            </div>
            <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
              <label style={{ fontSize: 12 }}>
                Neurons:
                <input type="number" value={nNeurons} onChange={(e) => setNNeurons(parseInt(e.target.value || "1000", 10))} style={{ width: 90, marginLeft: 4 }} />
              </label>
              <label style={{ fontSize: 12 }}>
                Batch:
                <input type="number" value={batchSize} onChange={(e) => setBatchSize(parseInt(e.target.value || "4", 10))} style={{ width: 60, marginLeft: 4 }} />
              </label>
            </div>
            {gpuRes && <pre style={{ fontSize: 11, maxHeight: 280, overflow: "auto" }}>{JSON.stringify(gpuRes, null, 2)}</pre>}
          </div>
          <div className="card">
            <div className="card-title">
              <span>Partitioned Single-Network Simulation</span>
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  const res = await postJson("/api/v1/compute/partitioned/simulate", {
                    n_neurons: 200,
                    n_partitions: 4,
                    duration_ms: 50.0,
                  });
                  if (res) setPartRes(res);
                }}
              >
                Verify Partition Equivalence
              </button>
            </div>
            {partRes && <pre style={{ fontSize: 11, maxHeight: 300, overflow: "auto" }}>{JSON.stringify(partRes, null, 2)}</pre>}
          </div>
        </div>
      )}

      {tab === "hpc_cloud" && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div className="card">
            <div className="card-title">
              <span>NeuroHPC SLURM Script Generator (Never Submits Unprompted)</span>
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  const res = await postJson("/api/v1/compute/hpc/slurm-script", {
                    job_name: "neuroos_sweep",
                    operation: "biophys_simulate",
                    config_path: "configs/sim.json",
                    profile: slurmProfile,
                    use_gpu: slurmUseGpu,
                  });
                  if (res) setSlurmRes(res);
                }}
              >
                Generate SLURM Script
              </button>
            </div>
            <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
              <select value={slurmProfile} onChange={(e) => setSlurmProfile(e.target.value)}>
                <option value="generic_slurm">generic_slurm</option>
                <option value="pcss_template">pcss_template</option>
                <option value="wcss_template">wcss_template</option>
              </select>
              <label style={{ fontSize: 12 }}>
                <input type="checkbox" checked={slurmUseGpu} onChange={(e) => setSlurmUseGpu(e.target.checked)} /> Request GPU
              </label>
            </div>
            {slurmRes && <pre style={{ fontSize: 11, maxHeight: 280, overflow: "auto" }}>{String(slurmRes.script ?? "")}</pre>}
          </div>
          <div className="card">
            <div className="card-title"><span>NeuroCloud Opt-In Provider Templates</span></div>
            {cloudTemplates && <pre style={{ fontSize: 11, maxHeight: 320, overflow: "auto" }}>{JSON.stringify(cloudTemplates, null, 2)}</pre>}
          </div>
        </div>
      )}

      {tab === "budget_storage" && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div className="card">
            <div className="card-title"><span>NeuroBudget Utilization</span></div>
            <pre style={{ fontSize: 11, maxHeight: 300, overflow: "auto" }}>{JSON.stringify(budget, null, 2)}</pre>
          </div>
          <div className="card">
            <div className="card-title"><span>NeuroStorage Content-Addressed Store</span></div>
            <pre style={{ fontSize: 11, maxHeight: 300, overflow: "auto" }}>{JSON.stringify(storage, null, 2)}</pre>
          </div>
        </div>
      )}
    </div>
  );
};
