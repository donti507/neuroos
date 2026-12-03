import React, { useMemo, useState } from "react";
import type { NeuronMeta } from "../renderer";
import { useNeuroStore, type WorkspaceId } from "../store/useNeuroStore";

const WORKSPACES: Array<{ id: WorkspaceId; label: string; shortcut: string }> = [
  { id: "anatomy", label: "Anatomy Explorer", shortcut: "1" },
  { id: "twin", label: "NeuroTwin", shortcut: "2" },
  { id: "trust", label: "NeuroTrust", shortcut: "3" },
  { id: "causal", label: "NeuroCausal", shortcut: "4" },
  { id: "proof", label: "NeuroProof", shortcut: "5" },
  { id: "experiment", label: "NeuroExperiment", shortcut: "6" },
  { id: "reproduce", label: "NeuroReproduce", shortcut: "7" },
];

export const CommandPalette: React.FC<{ neurons: NeuronMeta[] }> = ({ neurons }) => {
  const { commandPaletteOpen, setCommandPaletteOpen, setWorkspace, setSelectedBodyId, toggleTheme, setViewMode, viewMode } =
    useNeuroStore();
  const [query, setQuery] = useState("");

  const items = useMemo(() => {
    const q = query.trim().toLowerCase();
    const wsMatches = WORKSPACES.filter((w) => !q || w.label.toLowerCase().includes(q)).map((w) => ({
      kind: "Workspace",
      title: w.label,
      meta: `Key ${w.shortcut}`,
      action: () => setWorkspace(w.id),
    }));
    const neuMatches = q
      ? neurons
          .filter((n) => n.bodyId.includes(q) || n.type.toLowerCase().includes(q))
          .slice(0, 10)
          .map((n) => ({
            kind: "Neuron",
            title: `${n.type} (${n.bodyId})`,
            meta: `${n.full_segments} segs`,
            action: () => {
              setWorkspace("anatomy");
              setSelectedBodyId(n.bodyId);
              window.__NEUROOS_RENDERER__?.selectByIndex(n.index);
            },
          }))
      : [];
    const cmdMatches = [
      { kind: "Action", title: "Toggle Light / Dark Theme", meta: "Theme", action: toggleTheme },
      {
        kind: "Action",
        title: `Switch to ${viewMode === "quad" ? "Single 3D" : "Quad XY/XZ/YZ"} View`,
        meta: "Key Q",
        action: () => setViewMode(viewMode === "quad" ? "single" : "quad"),
      },
    ].filter((c) => !q || c.title.toLowerCase().includes(q));
    return [...wsMatches, ...neuMatches, ...cmdMatches];
  }, [query, neurons, viewMode]);

  if (!commandPaletteOpen) return null;

  return (
    <div className="cmd-backdrop" onClick={() => setCommandPaletteOpen(false)}>
      <div className="cmd-modal" onClick={(e) => e.stopPropagation()}>
        <div style={{ padding: 8, borderBottom: "1px solid var(--border)" }}>
          <input
            autoFocus
            type="text"
            placeholder="Search workspaces, neuron bodyId, cell type, or actions..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") setCommandPaletteOpen(false);
              else if (e.key === "Enter" && items[0]) {
                items[0].action();
                setCommandPaletteOpen(false);
              }
            }}
            style={{ width: "100%", padding: "6px 8px" }}
          />
        </div>
        <div style={{ maxHeight: 320, overflowY: "auto" }}>
          {items.map((it, idx) => (
            <div
              key={idx}
              className="cmd-item"
              onClick={() => {
                it.action();
                setCommandPaletteOpen(false);
              }}
            >
              <span>
                <span className="badge" style={{ marginRight: 8 }}>{it.kind}</span>
                {it.title}
              </span>
              <span className="mono" style={{ color: "var(--muted)", fontSize: 11 }}>{it.meta}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
