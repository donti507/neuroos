import React, { useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Maximize2, Minimize2, Moon, Search, Sun } from "lucide-react";
import { FAMILY_COLORS, familyOf, type NeuronMeta } from "./renderer";
import { useNeuroStore, type WorkspaceId } from "./store/useNeuroStore";
import { AnatomyViewport } from "./components/AnatomyViewport";
import { CircuitDiscoveryModal } from "./components/CircuitDiscoveryModal";
import { CommandPalette } from "./components/CommandPalette";
import { LabPlatformModal, type LabModalTab } from "./components/LabPlatformModal";
import { DirectedNeuralGraph } from "./components/charts/ScientificCharts";
import { BioLabWorkspace } from "./components/workspaces/BioLabWorkspace";
import { ComparativeLabWorkspace } from "./components/workspaces/ComparativeLabWorkspace";
import { ComputeLabWorkspace } from "./components/workspaces/ComputeLabWorkspace";
import { LabHubWorkspace } from "./components/workspaces/LabHubWorkspace";
import { NeuroAIWorkspace } from "./components/workspaces/NeuroAIWorkspace";
import {
  CausalWorkspace,
  ExperimentWorkspace,
  ProofWorkspace,
  ReproduceWorkspace,
  TrustWorkspace,
  TwinWorkspace,
} from "./components/workspaces/ModuleWorkspaces";

// Add MorphologySummaryChart export check: let's render inline or export cleanly
const queryClient = new QueryClient();

const WORKSPACE_LIST: Array<{ id: WorkspaceId; label: string; experimental: boolean }> = [
  { id: "anatomy", label: "Anatomy Explorer", experimental: true },
  { id: "twin", label: "NeuroTwin", experimental: false },
  { id: "biolab", label: "BioLab (5G) [EXPERIMENTAL]", experimental: true },
  { id: "neuroai", label: "NeuroAI (5H) [EXPERIMENTAL]", experimental: true },
  { id: "comparative", label: "ComparativeLab (5I) [EXPERIMENTAL]", experimental: true },
  { id: "computelab", label: "ComputeLab (5J) [EXPERIMENTAL]", experimental: true },
  { id: "labhub", label: "LabHub (5K) [EXPERIMENTAL]", experimental: true },
  { id: "trust", label: "NeuroTrust", experimental: false },
  { id: "causal", label: "NeuroCausal", experimental: false },
  { id: "proof", label: "NeuroProof", experimental: false },
  { id: "experiment", label: "NeuroExperiment", experimental: false },
  { id: "reproduce", label: "NeuroReproduce", experimental: false },
];

const Shell: React.FC = () => {
  const store = useNeuroStore();
  const [neurons, setNeurons] = useState<NeuronMeta[]>([]);
  const [regionData, setRegionData] = useState<Record<string, unknown> | null>(null);
  const [provData, setProvData] = useState<Record<string, unknown> | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [leftWidth, setLeftWidth] = useState(275);
  const [rightWidth, setRightWidth] = useState(315);
  const [labModal, setLabModal] = useState<LabModalTab | null>(null);
  const [circuitModalOpen, setCircuitModalOpen] = useState(false);
  const [experimentalEnabled, setExperimentalEnabled] = useState<boolean>(
    (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_NEUROOS_EXPERIMENTAL === "1"
  );

  useEffect(() => {
    fetch("/api/v1/health")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data && typeof data.experimental_enabled === "boolean") {
          setExperimentalEnabled(data.experimental_enabled);
        }
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    const activeMeta = WORKSPACE_LIST.find((w) => w.id === store.activeWorkspace);
    if (!experimentalEnabled && activeMeta?.experimental) {
      store.setWorkspace("twin");
    }
  }, [experimentalEnabled, store.activeWorkspace]);

  useEffect(() => {
    document.documentElement.dataset.theme = store.theme;
  }, [store.theme]);

  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
        ev.preventDefault();
        store.setCommandPaletteOpen(true);
      } else if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLSelectElement) {
        return;
      } else if (ev.key === "]") {
        window.__NEUROOS_RENDERER__?.stepSelection(1);
      } else if (ev.key === "[") {
        window.__NEUROOS_RENDERER__?.stepSelection(-1);
      } else if (ev.key.toLowerCase() === "q" && store.activeWorkspace === "anatomy") {
        store.setViewMode(store.viewMode === "quad" ? "single" : "quad");
      } else if (ev.key.toLowerCase() === "f" && store.activeWorkspace === "anatomy") {
        store.toggleFullScreen();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [store.activeWorkspace, store.viewMode]);

  const selectedNeuron = neurons.find((n) => n.bodyId === store.selectedBodyId) ?? null;
  const familyCounts = (regionData?.family_counts as Record<string, number> | undefined) ?? {};

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-group">
          <span className="brand">NeuroOS <span className="badge accent">v0.5.3</span></span>
          <nav className="ws-tabs" aria-label="Workspaces">
            {WORKSPACE_LIST.filter((ws) => !ws.experimental || experimentalEnabled).map((ws) => (
              <button
                key={ws.id}
                type="button"
                className={`ws-tab ${store.activeWorkspace === ws.id ? "active" : ""}`}
                onClick={() => store.setWorkspace(ws.id)}
              >
                {ws.label}
              </button>
            ))}
          </nav>
        </div>

        <div className="topbar-group">
          <select
            aria-label="Dataset"
            value={store.datasetVersion}
            onChange={(e) => store.setDatasetVersion(e.target.value)}
          >
            <option value="fafb">FAFB v783 (FlyWire)</option>
            <option value="fafb_buhmann">FAFB Buhmann</option>
            <option value="fafb_unfiltered">FAFB Unfiltered</option>
            <option value="mcns">Male CNS (mCNS)</option>
            <option value="hemibrain">Hemibrain v1.2.1</option>
            <option value="banc">BANC v888</option>
          </select>

          {experimentalEnabled && (
            <button type="button" onClick={() => setCircuitModalOpen(true)}>Circuits (139k)</button>
          )}
          <button type="button" onClick={() => setLabModal("projects")}>Projects</button>
          <button type="button" onClick={() => setLabModal("sweep")}>Sweeps</button>
          <button type="button" onClick={() => setLabModal("import")}>Import</button>
          <button type="button" onClick={() => setLabModal("demos")}>Demos</button>

          <button type="button" onClick={() => store.setCommandPaletteOpen(true)} title="Command Palette (Ctrl+K)">
            <Search size={13} /> Ctrl+K
          </button>

          <button type="button" onClick={store.toggleTheme} aria-label="Toggle Theme">
            {store.theme === "dark" ? <Sun size={13} /> : <Moon size={13} />}
          </button>
        </div>
      </header>

      <div className="workspace-body">
        {store.activeWorkspace === "anatomy" && (
          <>
            {!store.fullScreenViewport && store.leftOpen && (
              <>
                <aside className="panel-col left" style={{ width: leftWidth }}>
                  <div className="card">
                    <div className="card-title"><span>Search Neurons</span></div>
                    <input
                      type="search"
                      placeholder="bodyId or cell type..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          const q = searchQuery.trim().toLowerCase();
                          const m = neurons.find((n) => n.bodyId === q || n.type.toLowerCase().includes(q));
                          if (m) window.__NEUROOS_RENDERER__?.selectByIndex(m.index);
                        }
                      }}
                      style={{ width: "100%" }}
                    />
                  </div>

                  <div className="card">
                    <div className="card-title"><span>View &amp; LOD</span></div>
                    <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                      <button
                        type="button"
                        className={store.viewMode === "single" ? "active" : ""}
                        onClick={() => store.setViewMode("single")}
                      >
                        Mode A: 3D
                      </button>
                      <button
                        type="button"
                        className={store.viewMode === "quad" ? "active" : ""}
                        onClick={() => store.setViewMode("quad")}
                      >
                        Mode B: Quad
                      </button>
                      <button type="button" onClick={store.toggleFullScreen}>
                        {store.fullScreenViewport ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
                      </button>
                    </div>
                    <select
                      aria-label="Level of Detail"
                      value={store.lod}
                      onChange={(e) => store.setLod(e.target.value as "overview" | "full")}
                      style={{ width: "100%", marginTop: 6 }}
                    >
                      <option value="overview">LOD0 Overview (130,607 segs)</option>
                      <option value="full">LOD1 Full (511,265 segs)</option>
                    </select>
                    <select
                      aria-label="Overlay Mode"
                      value={store.overlayMode}
                      onChange={(e) => store.setOverlayMode(e.target.value as "family" | "activity" | "uncertainty")}
                      style={{ width: "100%", marginTop: 6 }}
                    >
                      <option value="family">Overlay: Cell Family (Okabe-Ito)</option>
                      <option value="activity">Overlay: EPG Activity (Viridis)</option>
                      <option value="uncertainty">Overlay: Uncertainty / Sensitivity</option>
                    </select>
                  </div>

                  <div className="card">
                    <div className="card-title"><span>Cell Families (Okabe-Ito)</span></div>
                    {["EPG", "PEN_a", "PEN_b", "PEG", "Delta7", "ER"].map((fam) => {
                      const rgb = FAMILY_COLORS[fam];
                      return (
                        <label key={fam} style={{ display: "flex", justifyContent: "space-between", fontSize: 12, padding: "2px 0" }}>
                          <span>
                            <span style={{ display: "inline-block", width: 10, height: 10, background: `rgb(${rgb.join(",")})`, marginRight: 6, borderRadius: 2 }} />
                            {fam} ({familyCounts[fam] ?? 0})
                          </span>
                          <input
                            type="checkbox"
                            checked={store.visibleFamilies.includes(fam)}
                            onChange={() => store.toggleFamily(fam)}
                          />
                        </label>
                      );
                    })}
                    <label style={{ display: "block", marginTop: 6, fontSize: 11 }}>
                      Dimmed Opacity
                      <input
                        type="range"
                        min={0.02}
                        max={0.5}
                        step={0.02}
                        value={store.dimmedAlpha}
                        onChange={(e) => store.setDimmedAlpha(Number(e.target.value))}
                        style={{ width: "100%" }}
                      />
                    </label>
                  </div>

                  <div className="card">
                    <div className="card-title"><span>Camera Presets &amp; Saved</span></div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                      <button type="button" onClick={() => window.__NEUROOS_RENDERER__?.setCameraPreset("anterior")}>Anterior</button>
                      <button type="button" onClick={() => window.__NEUROOS_RENDERER__?.setCameraPreset("dorsal")}>Dorsal</button>
                      <button type="button" onClick={() => window.__NEUROOS_RENDERER__?.setCameraPreset("lateral")}>Lateral</button>
                      <button
                        type="button"
                        onClick={() => {
                          const st = window.__NEUROOS_RENDERER__?.getCameraState();
                          if (st) store.addSavedCamera({ name: `Cam ${store.savedCameras.length + 1}`, ...st });
                        }}
                      >
                        Save View
                      </button>
                    </div>
                  </div>
                </aside>
                <div
                  className="resizer"
                  onMouseDown={(e) => {
                    const startX = e.clientX;
                    const startW = leftWidth;
                    const onMove = (me: MouseEvent) => setLeftWidth(Math.max(220, Math.min(420, startW + me.clientX - startX)));
                    const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
                    window.addEventListener("mousemove", onMove);
                    window.addEventListener("mouseup", onUp);
                  }}
                />
              </>
            )}

            <main className="center-col">
              <div className="center-main">
                <AnatomyViewport
                  onCoverageLoaded={(_cov, reg, prov, neus) => {
                    setRegionData(reg);
                    setProvData(prov);
                    setNeurons(neus);
                  }}
                />
              </div>
              {!store.fullScreenViewport && store.bottomOpen && (
                <div className="bottom-dock" style={{ height: 175, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                  <DirectedNeuralGraph counts={familyCounts} />
                  <div className="card">
                    <div className="card-title"><span>Anatomical Data &amp; Adapter Boundaries</span><span className="badge warn">HONESTY</span></div>
                    <p style={{ fontSize: 11, color: "var(--muted)", lineHeight: 1.5 }}>
                      Central Complex (`EB`, `PB`, `FB`, `NO`) renders genuine FlyWire v783 skeletons (`433` neurons, `511,265` full segments, CC BY 4.0).
                      Whole-brain surface meshes, Mushroom Body, Antennal Lobe, Lateral Horn, Optic Lobe, and 3D synapse coordinates require external VFB/CAVE/neuPrint adapters and are never fabricated.
                    </p>
                  </div>
                </div>
              )}
            </main>

            {!store.fullScreenViewport && store.rightOpen && (
              <>
                <div
                  className="resizer"
                  onMouseDown={(e) => {
                    const startX = e.clientX;
                    const startW = rightWidth;
                    const onMove = (me: MouseEvent) => setRightWidth(Math.max(240, Math.min(440, startW - (me.clientX - startX))));
                    const onUp = () => { window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
                    window.addEventListener("mousemove", onMove);
                    window.addEventListener("mouseup", onUp);
                  }}
                />
                <aside className="panel-col right" style={{ width: rightWidth }}>
                  <div className="card">
                    <div className="card-title"><span>Neuron Inspector ([ / ])</span></div>
                    {selectedNeuron ? (
                      <>
                        <div className="kv"><span>bodyId</span><span className="mono">{selectedNeuron.bodyId}</span></div>
                        <div className="kv"><span>Type</span><span className="mono">{selectedNeuron.type}</span></div>
                        <div className="kv"><span>Family</span><span>{familyOf(selectedNeuron.type)}</span></div>
                        <div className="kv"><span>NT Sign</span><span className="mono">{selectedNeuron.nt_sign > 0 ? "+1 (Excitatory)" : "-1 (Inhibitory)"}</span></div>
                        <div className="kv"><span>Full Segments</span><span className="mono">{selectedNeuron.full_segments.toLocaleString()}</span></div>
                      </>
                    ) : (
                      <span style={{ color: "var(--muted)", fontSize: 12 }}>Click any skeleton or press [ / ]</span>
                    )}
                  </div>

                  <div className="card">
                    <div className="card-title"><span>Provenance &amp; License</span></div>
                    {provData && (
                      <>
                        <div className="kv"><span>Release</span><span className="mono">{String(provData.release)}</span></div>
                        <div className="kv"><span>Space</span><span className="mono">{String(provData.coordinate_space)}</span></div>
                        <div className="kv"><span>Checksum</span><span className="mono">{String(provData.graph_checksum)}</span></div>
                        <p style={{ fontSize: 11, color: "var(--muted)", marginTop: 4 }}>{String(provData.license)}</p>
                      </>
                    )}
                  </div>
                </aside>
              </>
            )}
          </>
        )}

        {store.activeWorkspace === "twin" && <div className="center-main"><TwinWorkspace /></div>}
        {store.activeWorkspace === "biolab" && <div className="center-main"><BioLabWorkspace /></div>}
        {store.activeWorkspace === "neuroai" && <div className="center-main"><NeuroAIWorkspace /></div>}
        {store.activeWorkspace === "comparative" && <div className="center-main"><ComparativeLabWorkspace /></div>}
        {store.activeWorkspace === "computelab" && <div className="center-main"><ComputeLabWorkspace /></div>}
        {store.activeWorkspace === "labhub" && <div className="center-main"><LabHubWorkspace /></div>}
        {store.activeWorkspace === "trust" && <div className="center-main"><TrustWorkspace /></div>}
        {store.activeWorkspace === "causal" && <div className="center-main"><CausalWorkspace /></div>}
        {store.activeWorkspace === "proof" && <div className="center-main"><ProofWorkspace /></div>}
        {store.activeWorkspace === "experiment" && <div className="center-main"><ExperimentWorkspace /></div>}
        {store.activeWorkspace === "reproduce" && <div className="center-main"><ReproduceWorkspace /></div>}
      </div>

      <CommandPalette neurons={neurons} />
      <LabPlatformModal tab={labModal} onClose={() => setLabModal(null)} />
      <CircuitDiscoveryModal open={circuitModalOpen} onClose={() => setCircuitModalOpen(false)} />
    </div>
  );
};

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <Shell />
  </QueryClientProvider>
);
