import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost, downloadText } from "../api/client";
import { useNeuroStore } from "../store/useNeuroStore";

export type LabModalTab = "projects" | "import" | "demos" | "sweep";

export const LabPlatformModal: React.FC<{
  tab: LabModalTab | null;
  onClose: () => void;
}> = ({ tab, onClose }) => {
  const store = useNeuroStore();
  const [projName, setProjName] = useState("Central Complex Study");
  const [projSearch, setProjSearch] = useState("");
  const [activeProjId, setActiveProjId] = useState<string | null>(null);
  const [annNote, setAnnNote] = useState("");

  const [fmtKind, setFmtKind] = useState("swc_skeleton");
  const [dsName, setDsName] = useState("custom_epg_swc");
  const [importContent, setImportContent] = useState("# n T x y z R parent\n1 3 510.2 180.4 90.1 1.2 -1\n2 3 512.0 181.0 91.0 1.0 1");

  const [sweepScales, setSweepScales] = useState("0.98,1.0,1.02");
  const [sweepSeeds, setSweepSeeds] = useState("0,1");

  const projectsQuery = useQuery<Array<Record<string, any>>>({
    queryKey: ["projects", projSearch],
    queryFn: () => apiGet<Array<Record<string, any>>>(`/api/v1/projects?search=${encodeURIComponent(projSearch)}`),
    enabled: tab === "projects",
  });

  const activeProjQuery = useQuery<Record<string, any>>({
    queryKey: ["project", activeProjId],
    queryFn: () => apiGet<Record<string, any>>(`/api/v1/projects/${activeProjId}`),
    enabled: tab === "projects" && activeProjId !== null,
  });

  const createProj = useMutation({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/projects", {
        name: projName,
        active_dataset: store.datasetVersion,
        tags: ["phase5e", store.datasetVersion],
      }),
    onSuccess: (d) => {
      setActiveProjId(String(d.project_id));
      projectsQuery.refetch();
    },
  });

  const addAnn = useMutation({
    mutationFn: () =>
      apiPost<Record<string, any>>(`/api/v1/projects/${activeProjId}/annotations`, {
        note: annNote,
        body_id: store.selectedBodyId,
      }),
    onSuccess: () => {
      setAnnNote("");
      activeProjQuery.refetch();
    },
  });

  const validateImport = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/import/validate", {
        format_kind: fmtKind,
        content: importContent,
        dataset_name: dsName,
        coordinate_space: "FAFB14",
        units: "micrometers",
      }),
  });

  const runSweep = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/experiments/sweep", {
        versions: [store.datasetVersion],
        scales: sweepScales.split(",").map((x) => Number(x.trim())).filter((n) => !Number.isNaN(n)),
        seeds: sweepSeeds.split(",").map((x) => Number(x.trim())).filter((n) => !Number.isNaN(n)),
        steps: 40,
        n_headings: 16,
      }),
  });

  const runDemo = useMutation<Record<string, any>, Error, string>({
    mutationFn: (demoId: string) => apiPost<Record<string, any>>(`/api/v1/demos/${demoId}`),
  });

  if (!tab) return null;

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.65)",
        zIndex: 50,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
      onClick={onClose}
    >
      <div
        className="card"
        style={{ width: 760, maxWidth: "92vw", maxHeight: "86vh", overflow: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 10 }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <strong style={{ fontSize: 14 }}>
            {tab === "projects" && "Laboratory Project Manager (SQLite Persistent)"}
            {tab === "import" && "Scientific Data Import & Validation Wizard"}
            {tab === "sweep" && "Bounded Multi-Parameter Sweep (Reconstruction-Isolated)"}
            {tab === "demos" && "Integrated Research Demonstrations"}
          </strong>
          <button type="button" onClick={onClose}>Close</button>
        </div>

        {tab === "projects" && (
          <>
            <div style={{ display: "flex", gap: 6 }}>
              <input type="text" placeholder="Project name..." value={projName} onChange={(e) => setProjName(e.target.value)} style={{ flex: 1 }} />
              <button className="primary" type="button" onClick={() => createProj.mutate()} disabled={createProj.isPending}>
                Create Project
              </button>
              <input type="search" placeholder="Search projects..." value={projSearch} onChange={(e) => setProjSearch(e.target.value)} />
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {(projectsQuery.data ?? []).map((p) => (
                <button
                  key={String(p.project_id)}
                  type="button"
                  className={activeProjId === p.project_id ? "active" : ""}
                  onClick={() => setActiveProjId(String(p.project_id))}
                >
                  {String(p.name)} ({String(p.active_dataset)})
                </button>
              ))}
            </div>
            {activeProjQuery.data && (
              <div className="card" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div className="kv"><span>Project ID</span><span className="mono">{String(activeProjQuery.data.project_id)}</span></div>
                <div style={{ display: "flex", gap: 6 }}>
                  <button
                    type="button"
                    onClick={async () => {
                      const bundle = await apiGet<Record<string, any>>(`/api/v1/projects/${activeProjId}/export`);
                      downloadText(`project_${activeProjId}.json`, JSON.stringify(bundle, null, 2), "application/json");
                    }}
                  >
                    Export Project JSON
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await fetch(`/api/v1/projects/${activeProjId}/report`);
                      downloadText(`report_${activeProjId}.md`, await res.text(), "text/markdown");
                    }}
                  >
                    Export Markdown Report
                  </button>
                </div>
                <div style={{ display: "flex", gap: 6 }}>
                  <input
                    type="text"
                    placeholder={`Annotation note${store.selectedBodyId ? ` for ${store.selectedBodyId}` : ""}...`}
                    value={annNote}
                    onChange={(e) => setAnnNote(e.target.value)}
                    style={{ flex: 1 }}
                  />
                  <button type="button" onClick={() => addAnn.mutate()} disabled={!annNote.trim()}>
                    Add Annotation
                  </button>
                </div>
                {(activeProjQuery.data.annotations ?? []).map((a: Record<string, any>) => (
                  <div key={String(a.ann_id)} className="kv">
                    <span className="mono">{String(a.body_id ?? "general")}</span>
                    <span>{String(a.note)}</span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {tab === "import" && (
          <>
            <div style={{ display: "flex", gap: 6 }}>
              <select value={fmtKind} onChange={(e) => setFmtKind(e.target.value)}>
                <option value="swc_skeleton">SWC Skeleton (Supported)</option>
                <option value="connectivity_csv">Connectivity CSV (Supported)</option>
                <option value="connectivity_json">Connectivity JSON (Supported)</option>
                <option value="neuron_metadata_csv">Neuron Metadata CSV (Supported)</option>
                <option value="mesh_obj">Wavefront OBJ Mesh (Supported)</option>
                <option value="connectivity_parquet">Parquet Table (Experimental Adapter)</option>
                <option value="nwb_recording">NWB Recording (Experimental Adapter)</option>
              </select>
              <input type="text" value={dsName} onChange={(e) => setDsName(e.target.value)} placeholder="Dataset name" style={{ flex: 1 }} />
              <button className="primary" type="button" onClick={() => validateImport.mutate()} disabled={validateImport.isPending}>
                Validate Schema
              </button>
            </div>
            <textarea
              rows={6}
              value={importContent}
              onChange={(e) => setImportContent(e.target.value)}
              className="mono"
              style={{ width: "100%", fontSize: 11, padding: 8, background: "var(--bg)", color: "var(--text)", border: "1px solid var(--border)" }}
            />
            {validateImport.data && (
              <div className="card">
                <div className="kv">
                  <span>Validation</span>
                  <span className={`badge ${validateImport.data.valid ? "pass" : "warn"}`}>
                    {validateImport.data.valid ? "VALID" : "REJECTED / ADAPTER REQUIRED"}
                  </span>
                </div>
                <pre className="mono" style={{ fontSize: 11, marginTop: 6, whiteSpace: "pre-wrap" }}>
                  {JSON.stringify(validateImport.data, null, 2)}
                </pre>
              </div>
            )}
          </>
        )}

        {tab === "sweep" && (
          <>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <label>Scales <input type="text" value={sweepScales} onChange={(e) => setSweepScales(e.target.value)} /></label>
              <label>Seeds <input type="text" value={sweepSeeds} onChange={(e) => setSweepSeeds(e.target.value)} /></label>
              <button className="primary" type="button" onClick={() => runSweep.mutate()} disabled={runSweep.isPending}>
                {runSweep.isPending ? "Running Sweep..." : `Run Sweep (${store.datasetVersion})`}
              </button>
            </div>
            {runSweep.data && (
              <div className="card">
                <div className="kv"><span>Total Runs</span><span className="mono">{String(runSweep.data.total_runs)}</span></div>
                <table className="sci-table mono">
                  <thead><tr><th>version</th><th>scale</th><th>seed</th><th>error_40</th><th>bump_lost</th></tr></thead>
                  <tbody>
                    {(runSweep.data.runs ?? []).map((r: Record<string, any>, i: number) => (
                      <tr key={i}>
                        <td>{String(r.version)}</td>
                        <td>{String(r.scale)}</td>
                        <td>{String(r.seed)}</td>
                        <td>{Number(r.error_40).toFixed(4)}</td>
                        <td>{(Number(r.bump_lost_fraction) * 100).toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {tab === "demos" && (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
              <button type="button" onClick={() => runDemo.mutate("reproduce_chessfly")} disabled={runDemo.isPending}>
                1. Reproduce ChessFly Parity (46 Cases)
              </button>
              <button type="button" onClick={() => runDemo.mutate("compare_reconstructions")} disabled={runDemo.isPending}>
                2. Compare Reconstructions (FAFB vs mCNS)
              </button>
              <button type="button" onClick={() => runDemo.mutate("prioritize_proofreading")} disabled={runDemo.isPending}>
                3. Prioritize Proofreading (FAFB Releases)
              </button>
              <button type="button" onClick={() => runDemo.mutate("controlled_intervention")} disabled={runDemo.isPending}>
                4. Controlled Intervention (Delta7 + Fix B)
              </button>
            </div>
            {runDemo.isPending && <div className="card">Executing demonstration against backend...</div>}
            {runDemo.data && (
              <div className="card">
                <div className="card-title">
                  <span>{String(runDemo.data.title)}</span>
                  <span className="badge pass">{String(runDemo.data.epistemic_tag)}</span>
                </div>
                <pre className="mono" style={{ fontSize: 11, maxHeight: 280, overflow: "auto", whiteSpace: "pre-wrap" }}>
                  {JSON.stringify(runDemo.data, null, 2)}
                </pre>
                <button type="button" onClick={() => downloadText(`demo_${runDemo.data.demo_id}.json`, JSON.stringify(runDemo.data, null, 2), "application/json")}>
                  Export Demo JSON
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
