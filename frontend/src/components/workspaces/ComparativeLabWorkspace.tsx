import React, { useEffect, useState } from "react";

type CompTab =
  | "browser"
  | "compare"
  | "analogy"
  | "simulate"
  | "ai"
  | "capabilities";

interface DatasetInfo {
  dataset_id: string;
  species: string;
  specimen_id: string;
  reconstruction_version: string;
  developmental_stage: string;
  sex: string;
  coordinate_system: string;
  coordinate_units: string;
  modality: string;
  completeness_fraction: number;
  license: string;
  source_url: string;
  limitations: string[];
}

export const ComparativeLabWorkspace: React.FC = () => {
  const [tab, setTab] = useState<CompTab>("browser");
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [capabilities, setCapabilities] = useState<Array<Record<string, string>>>([]);
  const [dsA, setDsA] = useState("fafb");
  const [dsB, setDsB] = useState("mcns");
  const [summaryA, setSummaryA] = useState<Record<string, unknown> | null>(null);
  const [compareRes, setCompareRes] = useState<Record<string, unknown> | null>(null);
  const [analogyRes, setAnalogyRes] = useState<Record<string, unknown> | null>(null);
  const [simRes, setSimRes] = useState<Record<string, unknown> | null>(null);
  const [aiQuery, setAiQuery] = useState("Compare FAFB and MaleCNS compass-circuit organization without generalizing to vertebrates.");
  const [aiRes, setAiRes] = useState<Record<string, unknown> | null>(null);
  const [gGap, setGGap] = useState(0.05);
  const [circuitRole, setCircuitRole] = useState("navigation");
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/v1/multispecies/datasets")
      .then((r) => r.json())
      .then((d) => setDatasets(Array.isArray(d) ? d : []))
      .catch(() => {});
    fetch("/api/v1/multispecies/capabilities")
      .then((r) => r.json())
      .then((d) => setCapabilities(Array.isArray(d) ? d : []))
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
      return data;
    } catch (e) {
      setErrMsg(String(e));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const inspectDataset = async (id: string) => {
    setBusy(true);
    setErrMsg(null);
    try {
      const r = await fetch(`/api/v1/multispecies/datasets/${id}/summary`);
      const data = await r.json();
      if (!r.ok) {
        setErrMsg(data.detail || data.message || `HTTP ${r.status}`);
        setSummaryA(null);
      } else {
        setSummaryA(data);
      }
    } catch (e) {
      setErrMsg(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 12, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 16 }}>ComparativeLab (5I) — Multi-Species Connectomics</h2>
          <p style={{ margin: "2px 0 0", fontSize: 12, color: "var(--muted)" }}>
            Strict species, specimen, modality, and coverage isolation. Unsupported datasets report explicit provenance blockers.
          </p>
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {(
            [
              ["browser", "1. Species Browser"],
              ["compare", "2. Network Compare"],
              ["analogy", "3. Circuit Analogy"],
              ["simulate", "4. Cross-Species Sim"],
              ["ai", "5. Comparative AI"],
              ["capabilities", "6. Capability Matrix"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={`ws-tab ${tab === id ? "active" : ""}`}
              onClick={() => setTab(id)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {errMsg && (
        <div className="card" style={{ borderColor: "#d9534f", background: "rgba(217,83,79,0.08)" }}>
          <strong>Dataset / Modality Guard:</strong> {errMsg}
        </div>
      )}

      <div className="card" style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
        <label style={{ fontSize: 12 }}>
          Dataset A:&nbsp;
          <select value={dsA} onChange={(e) => setDsA(e.target.value)}>
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.species} — {d.dataset_id} ({d.modality})
              </option>
            ))}
          </select>
        </label>
        <label style={{ fontSize: 12 }}>
          Dataset B:&nbsp;
          <select value={dsB} onChange={(e) => setDsB(e.target.value)}>
            {datasets.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.species} — {d.dataset_id} ({d.modality})
              </option>
            ))}
          </select>
        </label>
        <button type="button" disabled={busy} onClick={() => inspectDataset(dsA)}>
          Inspect Dataset A
        </button>
      </div>

      {tab === "browser" && (
        <div style={{ display: "grid", gridTemplateColumns: "1.2fr 1fr", gap: 12 }}>
          <div className="card">
            <div className="card-title"><span>Registered Multi-Species Datasets ({datasets.length})</span></div>
            <table style={{ width: "100%", fontSize: 12, borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                  <th>Dataset</th>
                  <th>Species</th>
                  <th>Modality</th>
                  <th>Space (Units)</th>
                  <th>Completeness</th>
                </tr>
              </thead>
              <tbody>
                {datasets.map((d) => (
                  <tr key={d.dataset_id} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td className="mono">{d.dataset_id}</td>
                    <td>{d.species}</td>
                    <td className="mono">{d.modality}</td>
                    <td>{d.coordinate_system} ({d.coordinate_units})</td>
                    <td className="mono">{(d.completeness_fraction * 100).toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card">
            <div className="card-title"><span>Anatomical &amp; Provenance Summary ({dsA})</span></div>
            {summaryA ? (
              <pre style={{ fontSize: 11, maxHeight: 340, overflow: "auto", margin: 0 }}>
                {JSON.stringify(summaryA, null, 2)}
              </pre>
            ) : (
              <p style={{ fontSize: 12, color: "var(--muted)" }}>
                Click &ldquo;Inspect Dataset A&rdquo; to compute live universal schema metrics, coordinate coverage, and limitations.
              </p>
            )}
          </div>
        </div>
      )}

      {tab === "compare" && (
        <div className="card">
          <div className="card-title">
            <span>Comparative Network Analysis (Size-Normalized + Null Controls)</span>
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                const res = await postJson("/api/v1/multispecies/compare", { dataset_ids: [dsA, dsB] });
                if (res) setCompareRes(res);
              }}
            >
              Run Comparative Analysis
            </button>
          </div>
          {compareRes && (
            <pre style={{ fontSize: 11, maxHeight: 400, overflow: "auto" }}>
              {JSON.stringify(compareRes, null, 2)}
            </pre>
          )}
        </div>
      )}

      {tab === "analogy" && (
        <div className="card">
          <div className="card-title">
            <span>Cross-Species Circuit Analogy (Motifs + Laplacian Spectrum)</span>
            <div style={{ display: "flex", gap: 8 }}>
              <select value={circuitRole} onChange={(e) => setCircuitRole(e.target.value)}>
                <option value="navigation">navigation</option>
                <option value="sensory_processing">sensory_processing</option>
                <option value="recurrent">recurrent</option>
                <option value="motor_control">motor_control</option>
                <option value="feedback_feedforward">feedback_feedforward</option>
                <option value="oscillatory">oscillatory</option>
                <option value="attractor">attractor</option>
              </select>
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  const res = await postJson("/api/v1/multispecies/analogy", {
                    dataset_a: dsA,
                    dataset_b: dsB,
                    circuit_role: circuitRole,
                  });
                  if (res) setAnalogyRes(res);
                }}
              >
                Compute Circuit Similarity
              </button>
            </div>
          </div>
          {analogyRes && (
            <pre style={{ fontSize: 11, maxHeight: 400, overflow: "auto" }}>
              {JSON.stringify(analogyRes, null, 2)}
            </pre>
          )}
        </div>
      )}

      {tab === "simulate" && (
        <div className="card">
          <div className="card-title">
            <span>Multi-Species Chemical + Gap-Junction Simulation</span>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <label style={{ fontSize: 12 }}>
                g_gap: {gGap.toFixed(2)}
                <input
                  type="range"
                  min={0}
                  max={0.3}
                  step={0.01}
                  value={gGap}
                  onChange={(e) => setGGap(parseFloat(e.target.value))}
                />
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  const res = await postJson("/api/v1/multispecies/simulate", {
                    dataset_id: dsA,
                    duration_ms: 80.0,
                    gap_junction_conductance: gGap,
                  });
                  if (res) setSimRes(res);
                }}
              >
                Run Simulation
              </button>
            </div>
          </div>
          {simRes && (
            <pre style={{ fontSize: 11, maxHeight: 400, overflow: "auto" }}>
              {JSON.stringify(simRes, null, 2)}
            </pre>
          )}
        </div>
      )}

      {tab === "ai" && (
        <div className="card">
          <div className="card-title"><span>Species-Aware Comparative AI Assistant</span></div>
          <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
            <input
              type="text"
              value={aiQuery}
              onChange={(e) => setAiQuery(e.target.value)}
              style={{ flex: 1, padding: "6px 8px" }}
            />
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                const res = await postJson("/api/v1/multispecies/ai-query", {
                  query: aiQuery,
                  dataset_ids: [dsA, dsB],
                });
                if (res) setAiRes(res);
              }}
            >
              Audit &amp; Query
            </button>
          </div>
          {aiRes && (
            <pre style={{ fontSize: 11, maxHeight: 360, overflow: "auto" }}>
              {JSON.stringify(aiRes, null, 2)}
            </pre>
          )}
        </div>
      )}

      {tab === "capabilities" && (
        <div className="card">
          <div className="card-title"><span>Multi-Species Capability Matrix (Strict Epistemic Separation)</span></div>
          <table style={{ width: "100%", fontSize: 12, borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                <th>Species</th>
                <th>Dataset</th>
                <th>Anatomy</th>
                <th>Connectivity</th>
                <th>Simulation</th>
                <th>Biological Validation</th>
              </tr>
            </thead>
            <tbody>
              {capabilities.map((row) => (
                <tr key={row.dataset_id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td>{row.species}</td>
                  <td className="mono">{row.dataset_id}</td>
                  <td>{row.anatomy}</td>
                  <td>{row.connectivity}</td>
                  <td>{row.simulation}</td>
                  <td>{row.biological_validation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
