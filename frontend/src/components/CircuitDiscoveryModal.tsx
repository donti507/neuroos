import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost, downloadText } from "../api/client";
import { useNeuroStore } from "../store/useNeuroStore";
import { ConnectivityMatrixChart } from "./charts/ScientificCharts";

export const CircuitDiscoveryModal: React.FC<{
  open: boolean;
  onClose: () => void;
}> = ({ open, onClose }) => {
  const store = useNeuroStore();
  const [tab, setTab] = useState<"whole_brain" | "partners" | "pathways" | "subnetwork">("whole_brain");
  const [wbQuery, setWbQuery] = useState("");
  const [wbNp, setWbNp] = useState("EB");
  const [simOnly, setSimOnly] = useState(false);

  const [partnerRef, setPartnerRef] = useState("0");
  const [pathSrc, setPathSrc] = useState("0");
  const [pathDst, setPathDst] = useState("49");
  const [seedInput, setSeedInput] = useState("0,49,416");

  const wbStats = useQuery<Record<string, any>>({
    queryKey: ["wb-stats"],
    queryFn: () => apiGet<Record<string, any>>("/api/v1/whole-brain/stats"),
    enabled: open,
  });

  const wbSearch = useQuery<Record<string, any>>({
    queryKey: ["wb-search", wbQuery, wbNp, simOnly],
    queryFn: () =>
      apiGet<Record<string, any>>(
        `/api/v1/whole-brain/neurons?q=${encodeURIComponent(wbQuery)}&neuropil=${encodeURIComponent(wbNp)}&simulation_supported_only=${simOnly}&limit=25`,
      ),
    enabled: open && tab === "whole_brain",
  });

  const partners = useQuery<Record<string, any>>({
    queryKey: ["partners", store.datasetVersion, partnerRef],
    queryFn: () => apiGet<Record<string, any>>(`/api/v1/circuits/${store.datasetVersion}/partners/${encodeURIComponent(partnerRef)}?min_weight=3`),
    enabled: open && tab === "partners",
  });

  const pathways = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>(`/api/v1/circuits/${store.datasetVersion}/pathways`, {
        source: pathSrc,
        target: pathDst,
        max_hops: 3,
        min_weight: 5,
      }),
  });

  const subnetwork = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>(`/api/v1/circuits/${store.datasetVersion}/subnetwork`, {
        seed_refs: seedInput.split(",").map((s) => s.trim()).filter(Boolean),
        hops: 1,
        min_weight: 8,
        max_nodes: 20,
      }),
    onSuccess: (d) => {
      const idxs = (d.nodes ?? []).map((n: Record<string, any>) => Number(n.index));
      window.__NEUROOS_RENDERER__?.setHighlightedIndices(idxs);
    },
  });

  if (!open) return null;

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.68)",
        zIndex: 55,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
      onClick={onClose}
    >
      <div
        className="card"
        style={{ width: 880, maxWidth: "94vw", maxHeight: "88vh", overflow: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 10 }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <strong style={{ fontSize: 14 }}>Whole-Brain Index &amp; Circuit Discovery</strong>
            {wbStats.data && (
              <span className="badge pass">
                {Number(wbStats.data.total_proofread_neurons).toLocaleString()} FAFB v783 Neurons · {Number(wbStats.data.simulation_supported_neurons)} Sim-Supported
              </span>
            )}
          </div>
          <button type="button" onClick={onClose}>Close</button>
        </div>

        <div style={{ display: "flex", gap: 6 }}>
          <button type="button" className={tab === "whole_brain" ? "active" : ""} onClick={() => setTab("whole_brain")}>139k Whole-Brain Search</button>
          <button type="button" className={tab === "partners" ? "active" : ""} onClick={() => setTab("partners")}>Upstream / Downstream</button>
          <button type="button" className={tab === "pathways" ? "active" : ""} onClick={() => setTab("pathways")}>Multi-Hop Pathways</button>
          <button type="button" className={tab === "subnetwork" ? "active" : ""} onClick={() => setTab("subnetwork")}>Custom Subnetwork</button>
        </div>

        {tab === "whole_brain" && (
          <>
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input type="search" placeholder="root_id or cell_type..." value={wbQuery} onChange={(e) => setWbQuery(e.target.value)} style={{ flex: 1 }} />
              <select value={wbNp} onChange={(e) => setWbNp(e.target.value)}>
                <option value="">All Neuropils</option>
                <option value="EB">EB</option>
                <option value="PB">PB</option>
                <option value="FB">FB</option>
                <option value="NO">NO</option>
                <option value="AL_L">AL_L</option>
                <option value="AL_R">AL_R</option>
                <option value="ME_L">ME_L</option>
                <option value="ME_R">ME_R</option>
                <option value="GNG">GNG</option>
              </select>
              <label style={{ fontSize: 11 }}>
                <input type="checkbox" checked={simOnly} onChange={(e) => setSimOnly(e.target.checked)} /> Sim-Supported Only
              </label>
            </div>
            {wbSearch.data && (
              <div className="card">
                <div className="kv">
                  <span>Matching Proofread Neurons</span>
                  <span className="mono">{String(wbSearch.data.total)} ({String(wbSearch.data.query_ms)} ms)</span>
                </div>
                <table className="sci-table mono">
                  <thead><tr><th>root_id</th><th>cell_type</th><th>neuropil</th><th>presynapses</th><th>epistemic_scope</th></tr></thead>
                  <tbody>
                    {(wbSearch.data.items ?? []).map((n: Record<string, any>) => (
                      <tr key={String(n.root_id)}>
                        <td>{String(n.root_id)}</td>
                        <td>{String(n.cell_type || "—")}</td>
                        <td>{String(n.primary_neuropil || "—")}</td>
                        <td>{String(n.total_presynapses)}</td>
                        <td>
                          <span className={`badge ${n.simulation_supported ? "pass" : "warn"}`}>
                            {n.simulation_supported ? "SIM_SUPPORTED" : "ANATOMICALLY_EXPLORABLE"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {tab === "partners" && (
          <>
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input type="text" value={partnerRef} onChange={(e) => setPartnerRef(e.target.value)} placeholder="Neuron index or bodyId..." />
              <span style={{ fontSize: 11, color: "var(--muted)" }}>Dataset: {store.datasetVersion}</span>
            </div>
            {partners.data && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                <div className="card">
                  <div className="card-title"><span>Upstream Inputs</span><span className="mono">{partners.data.upstream.length}</span></div>
                  <table className="sci-table mono">
                    <thead><tr><th>idx</th><th>type</th><th>weight</th></tr></thead>
                    <tbody>
                      {partners.data.upstream.slice(0, 12).map((u: Record<string, any>) => (
                        <tr key={String(u.index)} onClick={() => window.__NEUROOS_RENDERER__?.selectByIndex(Number(u.index))} style={{ cursor: "pointer" }}>
                          <td>{String(u.index)}</td><td>{String(u.type)}</td><td>{String(u.weight)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="card">
                  <div className="card-title"><span>Downstream Outputs</span><span className="mono">{partners.data.downstream.length}</span></div>
                  <table className="sci-table mono">
                    <thead><tr><th>idx</th><th>type</th><th>weight</th></tr></thead>
                    <tbody>
                      {partners.data.downstream.slice(0, 12).map((d: Record<string, any>) => (
                        <tr key={String(d.index)} onClick={() => window.__NEUROOS_RENDERER__?.selectByIndex(Number(d.index))} style={{ cursor: "pointer" }}>
                          <td>{String(d.index)}</td><td>{String(d.type)}</td><td>{String(d.weight)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        )}

        {tab === "pathways" && (
          <>
            <div style={{ display: "flex", gap: 6 }}>
              <input type="text" value={pathSrc} onChange={(e) => setPathSrc(e.target.value)} placeholder="Source idx/id" />
              <input type="text" value={pathDst} onChange={(e) => setPathDst(e.target.value)} placeholder="Target idx/id" />
              <button className="primary" type="button" onClick={() => pathways.mutate()}>Find Multi-Hop Pathways</button>
            </div>
            {pathways.data && (
              <div className="card">
                <table className="sci-table mono">
                  <thead><tr><th>hops</th><th>min_w</th><th>path (types)</th><th>weights</th></tr></thead>
                  <tbody>
                    {(pathways.data.paths ?? []).map((p: Record<string, any>, i: number) => (
                      <tr key={i}>
                        <td>{String(p.hops)}</td>
                        <td>{String(p.min_edge_weight)}</td>
                        <td>{(p.types ?? []).join(" -> ")}</td>
                        <td>{(p.weights ?? []).join(", ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}

        {tab === "subnetwork" && (
          <>
            <div style={{ display: "flex", gap: 6 }}>
              <input type="text" value={seedInput} onChange={(e) => setSeedInput(e.target.value)} placeholder="Comma-separated indices/bodyIds" style={{ flex: 1 }} />
              <button className="primary" type="button" onClick={() => subnetwork.mutate()}>Build Subnetwork</button>
              {subnetwork.data && (
                <>
                  <button type="button" onClick={() => downloadText(`subnetwork_${store.datasetVersion}.json`, JSON.stringify(subnetwork.data, null, 2), "application/json")}>
                    Export JSON
                  </button>
                  <button
                    type="button"
                    disabled={!subnetwork.data.simulation_supported}
                    onClick={() => {
                      store.setWorkspace("twin");
                      onClose();
                    }}
                  >
                    Transfer to NeuroTwin
                  </button>
                </>
              )}
            </div>
            {subnetwork.data && (
              <div className="card">
                <div className="kv"><span>Nodes / Edges / Density</span><span className="mono">{subnetwork.data.n_nodes} / {subnetwork.data.n_edges} / {Number(subnetwork.data.density).toFixed(4)}</span></div>
                <p style={{ fontSize: 11, color: "var(--muted)", marginBottom: 6 }}>{String(subnetwork.data.epistemic_note)}</p>
                <ConnectivityMatrixChart
                  labels={(subnetwork.data.nodes ?? []).slice(0, 12).map((n: Record<string, any>) => `${n.type}#${n.index}`)}
                  matrix={(subnetwork.data.matrix ?? []).slice(0, 12).map((row: number[]) => row.slice(0, 12))}
                  title="Subnetwork Adjacency (Top-12 Nodes)"
                  unit="syn"
                />
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
