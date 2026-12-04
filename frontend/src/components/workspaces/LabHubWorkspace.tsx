import React, { useEffect, useState } from "react";

type LabTab = "unified" | "protocols" | "workflows" | "notebooks" | "extensions";

export const LabHubWorkspace: React.FC = () => {
  const [tab, setTab] = useState<LabTab>("unified");
  const [templates, setTemplates] = useState<Array<Record<string, unknown>>>([]);
  const [notebooks, setNotebooks] = useState<Array<Record<string, unknown>>>([]);
  const [extensions, setExtensions] = useState<Array<Record<string, unknown>>>([]);
  const [demoRes, setDemoRes] = useState<Record<string, unknown> | null>(null);
  const [wfRes, setWfRes] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/lab/protocols/templates").then((r) => r.json()).then((d) => setTemplates(Array.isArray(d) ? d : [])).catch(() => {});
    fetch("/api/v1/lab/notebooks").then((r) => r.json()).then((d) => setNotebooks(Array.isArray(d) ? d : [])).catch(() => {});
    fetch("/api/v1/lab/extensions").then((r) => r.json()).then((d) => setExtensions(Array.isArray(d) ? d : [])).catch(() => {});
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
      return data;
    } catch (e) {
      setErrMsg(String(e));
      return null;
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 16 }}>LabHub (5K) — Collaborative Research &amp; Reproducibility Ecosystem</h2>
          <p style={{ margin: "2px 0 0", fontSize: 12, color: "var(--muted)" }}>
            Organizations, scrypt RBAC, versioned protocols, NeuroStudio DAG workflows, restricted notebooks, Vault &amp; internal review.
          </p>
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {(
            [
              ["unified", "1. Unified 16-Step E2E"],
              ["protocols", "2. Protocols (10)"],
              ["workflows", "3. NeuroStudio DAG"],
              ["notebooks", "4. Notebooks (24)"],
              ["extensions", "5. NeuroHub Extensions"],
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
          <strong>Lab Guard:</strong> {errMsg}
        </div>
      )}

      {tab === "unified" && (
        <div className="card">
          <div className="card-title">
            <span>Unified 16-Step Collaborative Research Demonstration (FAFB)</span>
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                const res = await postJson("/api/v1/lab/unified-demo", {});
                if (res) setDemoRes(res);
              }}
            >
              Run 16-Step E2E Workflow
            </button>
          </div>
          <p style={{ fontSize: 12, color: "var(--muted)" }}>
            Executes real org/project creation, FAFB subnetwork extraction, hypothesis generation, protocol approval, persistent simulation, perturbation, reliability audit, report generation, internal review, and SHA-256 vault archival.
          </p>
          {demoRes && <pre style={{ fontSize: 11, maxHeight: 360, overflow: "auto" }}>{JSON.stringify(demoRes, null, 2)}</pre>}
        </div>
      )}

      {tab === "protocols" && (
        <div className="card">
          <div className="card-title"><span>NeuroProtocol Reusable Templates ({templates.length})</span></div>
          <table style={{ width: "100%", fontSize: 12, borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                <th>Kind</th>
                <th>Template Name</th>
                <th>Dataset</th>
                <th>Model</th>
              </tr>
            </thead>
            <tbody>
              {templates.map((t) => (
                <tr key={String(t.template_kind)} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td className="mono">{String(t.template_kind)}</td>
                  <td>{String(t.name)}</td>
                  <td className="mono">{String(t.dataset_id)}</td>
                  <td className="mono">{String(t.neuron_model)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "workflows" && (
        <div className="card">
          <div className="card-title">
            <span>NeuroStudio Typed DAG Workflow Executor</span>
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                const res = await postJson("/api/v1/lab/workflows/execute", {
                  nodes: [
                    { id: "n1", kind: "dataset_select", config: { dataset_id: "fafb" } },
                    { id: "n2", kind: "biological_sim", config: { dataset_id: "fafb", n_neurons: 16, duration_ms: 30.0 } },
                    { id: "n3", kind: "perturbation", config: { n_neurons: 16, duration_ms: 30.0, target_indices: [0, 1] } },
                  ],
                  edges: [
                    { source: "n1", target: "n2" },
                    { source: "n2", target: "n3" },
                  ],
                });
                if (res) setWfRes(res);
              }}
            >
              Execute FAFB DAG
            </button>
          </div>
          {wfRes && <pre style={{ fontSize: 11, maxHeight: 360, overflow: "auto" }}>{JSON.stringify(wfRes, null, 2)}</pre>}
        </div>
      )}

      {tab === "notebooks" && (
        <div className="card">
          <div className="card-title"><span>NeuroNotebook Repository ({notebooks.length} Notebooks)</span></div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
            {notebooks.map((nb) => (
              <div key={String(nb.name)} className="kv">
                <span className="mono">{String(nb.name)}</span>
                <span className="mono">{String(nb.size_bytes)} B</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "extensions" && (
        <div className="card">
          <div className="card-title"><span>NeuroHub Verified Extension Manifests ({extensions.length})</span></div>
          <pre style={{ fontSize: 11, maxHeight: 360, overflow: "auto" }}>{JSON.stringify(extensions, null, 2)}</pre>
        </div>
      )}
    </div>
  );
};
