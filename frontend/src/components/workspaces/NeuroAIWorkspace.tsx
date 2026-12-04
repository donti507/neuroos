import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost, downloadText } from "../../api/client";
import { useNeuroStore } from "../../store/useNeuroStore";

type AITab = "assistant" | "hypotheses" | "autoexp" | "fit" | "predict" | "discover" | "optimize" | "evidence";

export const NeuroAIWorkspace: React.FC = () => {
  const { datasetVersion } = useNeuroStore();
  const [tab, setTab] = useState<AITab>("assistant");
  const [prompt, setPrompt] = useState("What is the whole-brain FAFB v783 neuron count and simulation scope?");
  const [provider, setProvider] = useState<"deterministic" | "ollama">("deterministic");
  const [approvedTools, setApprovedTools] = useState(false);

  const providersQuery = useQuery<Record<string, any>>({
    queryKey: ["ai-providers"],
    queryFn: () => apiGet<Record<string, any>>("/api/v1/ai/providers"),
  });

  const ask = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/ai/query", {
        prompt,
        provider,
        model: providersQuery.data?.ollama_local?.models?.[0] ?? "nexus-qwen:latest",
        approved_tools: approvedTools,
      }),
  });

  const hyps = useQuery<Record<string, any>>({
    queryKey: ["ai-hypotheses"],
    queryFn: () => apiGet<Record<string, any>>("/api/v1/ai/hypotheses"),
    enabled: tab === "hypotheses",
  });

  const planMut = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/ai/auto-experiment/plan", { dataset_version: datasetVersion, goal: "Delta7 silencing specificity" }),
  });
  const execMut = useMutation<Record<string, any>, Error, boolean>({
    mutationFn: (approved: boolean) => apiPost<Record<string, any>>("/api/v1/ai/auto-experiment/execute", { plan: planMut.data, approved }),
  });

  const fitMut = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/ai/fit", { true_tau_m_ms: 18.0, true_r_m_mohm: 12.0 }),
  });
  const predMut = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/ai/predict", { dataset_version: datasetVersion, n_samples: 16 }),
  });
  const discMut = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/ai/discover", { dataset_version: datasetVersion, min_weight: 5.0 }),
  });
  const optMut = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/ai/optimize", { target_rate_hz: 30.0, budget_evals: 10 }),
  });
  const schedMut = useMutation<Record<string, any>>({
    mutationFn: () => apiPost<Record<string, any>>("/api/v1/ai/schedule", { n_neurons: 50000, n_edges: 500000, duration_ms: 100 }),
  });
  const auditMut = useMutation<Record<string, any>>({
    mutationFn: () =>
      apiPost<Record<string, any>>("/api/v1/ai/evidence/audit", {
        claim: "Delta7 silencing degrades heading hold in FAFB v783",
        epistemic_tag: "IN_SILICO_CAUSAL",
        n_animals: 4,
        has_negative_control: true,
        p_values: [0.0625, 0.04],
      }),
  });

  return (
    <div style={{ padding: 14, display: "grid", gridTemplateColumns: "240px 1fr", gap: 12, height: "100%", overflow: "auto" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        <div className="card-title"><span>NeuroAI Lab (5H)</span><span className="badge pass">GOVERNED</span></div>
        <button type="button" className={tab === "assistant" ? "active" : ""} onClick={() => setTab("assistant")}>1. NeuroAI Assistant</button>
        <button type="button" className={tab === "hypotheses" ? "active" : ""} onClick={() => setTab("hypotheses")}>2. Hypothesis Engine</button>
        <button type="button" className={tab === "autoexp" ? "active" : ""} onClick={() => setTab("autoexp")}>3. AutoExperiment DAG</button>
        <button type="button" className={tab === "fit" ? "active" : ""} onClick={() => setTab("fit")}>4. NeuroFit Calibration</button>
        <button type="button" className={tab === "predict" ? "active" : ""} onClick={() => setTab("predict")}>5. NeuroPredict ML</button>
        <button type="button" className={tab === "discover" ? "active" : ""} onClick={() => setTab("discover")}>6. NeuroDiscover Graph</button>
        <button type="button" className={tab === "optimize" ? "active" : ""} onClick={() => setTab("optimize")}>7. NeuroOptimizer &amp; GPU</button>
        <button type="button" className={tab === "evidence" ? "active" : ""} onClick={() => setTab("evidence")}>8. NeuroEvidence Audit</button>
        <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 8 }}>
          Ollama: {providersQuery.data?.ollama_local?.available ? `Live (${providersQuery.data.ollama_local.models.join(", ")})` : "Offline (Deterministic fallback)"}
        </div>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 10, overflow: "auto" }}>
        {tab === "assistant" && (
          <>
            <div className="card" style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <select value={provider} onChange={(e) => setProvider(e.target.value as any)}>
                <option value="deterministic">Deterministic (No External API)</option>
                <option value="ollama">Local Ollama ({providersQuery.data?.ollama_local?.models?.[0] ?? "unavailable"})</option>
              </select>
              <input type="text" value={prompt} onChange={(e) => setPrompt(e.target.value)} style={{ flex: 1 }} />
              <label style={{ fontSize: 11 }}><input type="checkbox" checked={approvedTools} onChange={(e) => setApprovedTools(e.target.checked)} /> Approve Tools</label>
              <button className="primary" type="button" onClick={() => ask.mutate()} disabled={ask.isPending}>Ask NeuroAI</button>
            </div>
            {ask.data && (
              <div className="card">
                <div className="card-title"><span>Provider: {String(ask.data.provider_used)}</span><span className="badge pass">EVIDENCE SEPARATED</span></div>
                <pre style={{ whiteSpace: "pre-wrap", fontSize: 12, marginTop: 6 }}>{String(ask.data.answer)}</pre>
                <pre className="mono" style={{ fontSize: 11, marginTop: 8, color: "var(--muted)" }}>{JSON.stringify(ask.data.tool_calls, null, 2)}</pre>
              </div>
            )}
          </>
        )}

        {tab === "hypotheses" && hyps.data && (
          <div className="card">
            <div className="card-title"><span>Falsifiable Hypotheses</span><span className="badge warn">HEURISTIC RANKING</span></div>
            <p style={{ fontSize: 11, color: "var(--warn)", marginBottom: 8 }}>{String(hyps.data.ranking_disclaimer)}</p>
            {(hyps.data.hypotheses ?? []).map((h: Record<string, any>) => (
              <div key={String(h.hypothesis_id)} className="card" style={{ marginBottom: 8 }}>
                <div className="kv"><strong>{String(h.hypothesis_id)}</strong><span className="badge pass">Score: {String(h.ranking_score)}</span></div>
                <div style={{ fontSize: 12, marginTop: 4 }}>{String(h.scientific_question)}</div>
                <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 4 }}><strong>Null:</strong> {String(h.null_hypothesis)}</div>
                <div style={{ fontSize: 11, color: "var(--muted)" }}><strong>Falsification:</strong> {String(h.falsification_criteria)}</div>
              </div>
            ))}
          </div>
        )}

        {tab === "autoexp" && (
          <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <button className="primary" type="button" onClick={() => planMut.mutate()}>1. Generate Experiment DAG</button>
              {planMut.data && (
                <>
                  <button type="button" onClick={() => execMut.mutate(false)}>Inspect Gate (Unapproved)</button>
                  <button className="primary" type="button" onClick={() => execMut.mutate(true)}>2. Approve &amp; Execute DAG</button>
                </>
              )}
            </div>
            {planMut.data && <pre className="mono" style={{ fontSize: 11, maxHeight: 200, overflow: "auto" }}>{JSON.stringify(planMut.data, null, 2)}</pre>}
            {execMut.data && <pre className="mono" style={{ fontSize: 11, maxHeight: 240, overflow: "auto" }}>{JSON.stringify(execMut.data, null, 2)}</pre>}
          </div>
        )}

        {tab === "fit" && (
          <div className="card">
            <button className="primary" type="button" onClick={() => fitMut.mutate()} disabled={fitMut.isPending}>
              {fitMut.isPending ? "Fitting..." : "Fit LIF to Synthetic Ground Truth"}
            </button>
            {fitMut.data && <pre className="mono" style={{ fontSize: 11, marginTop: 8 }}>{JSON.stringify(fitMut.data, null, 2)}</pre>}
          </div>
        )}

        {tab === "predict" && (
          <div className="card">
            <button className="primary" type="button" onClick={() => predMut.mutate()} disabled={predMut.isPending}>
              {predMut.isPending ? "Training Baselines..." : "Train & Benchmark Intervention Predictors"}
            </button>
            {predMut.data && <pre className="mono" style={{ fontSize: 11, marginTop: 8 }}>{JSON.stringify(predMut.data, null, 2)}</pre>}
          </div>
        )}

        {tab === "discover" && (
          <div className="card">
            <button className="primary" type="button" onClick={() => discMut.mutate()} disabled={discMut.isPending}>
              Discover Communities &amp; Structural Bottlenecks
            </button>
            {discMut.data && <pre className="mono" style={{ fontSize: 11, marginTop: 8 }}>{JSON.stringify(discMut.data, null, 2)}</pre>}
          </div>
        )}

        {tab === "optimize" && (
          <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", gap: 6 }}>
              <button className="primary" type="button" onClick={() => optMut.mutate()} disabled={optMut.isPending}>Run Budget Optimization</button>
              <button type="button" onClick={() => schedMut.mutate()}>Check CPU/GPU Scheduler (50k)</button>
            </div>
            {optMut.data && <pre className="mono" style={{ fontSize: 11 }}>{JSON.stringify(optMut.data, null, 2)}</pre>}
            {schedMut.data && <pre className="mono" style={{ fontSize: 11 }}>{JSON.stringify(schedMut.data, null, 2)}</pre>}
          </div>
        )}

        {tab === "evidence" && (
          <div className="card">
            <div style={{ display: "flex", gap: 6 }}>
              <button className="primary" type="button" onClick={() => auditMut.mutate()}>Audit Claim Reliability</button>
              {auditMut.data && (
                <button type="button" onClick={() => downloadText("neuroevidence_audit.json", JSON.stringify(auditMut.data, null, 2), "application/json")}>Export Audit JSON</button>
              )}
            </div>
            {auditMut.data && <pre className="mono" style={{ fontSize: 11, marginTop: 8 }}>{JSON.stringify(auditMut.data, null, 2)}</pre>}
          </div>
        )}
      </div>
    </div>
  );
};
