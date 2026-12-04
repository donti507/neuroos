import { create } from "zustand";
import { FAMILY_COLORS } from "../renderer";

export type WorkspaceId = "anatomy" | "twin" | "biolab" | "neuroai" | "comparative" | "computelab" | "labhub" | "trust" | "causal" | "proof" | "experiment" | "reproduce";
export type ViewMode = "single" | "quad";
export type OverlayMode = "family" | "activity" | "uncertainty" | "isolated";

export interface SavedCamera {
  name: string;
  position: [number, number, number];
  target: [number, number, number];
}

interface NeuroState {
  theme: "dark" | "light";
  activeWorkspace: WorkspaceId;
  datasetVersion: string;
  targetVersion: string;
  lod: "overview" | "full";
  viewMode: ViewMode;
  overlayMode: OverlayMode;
  selectedBodyId: string | null;
  isolatedRegion: string | null;
  visibleFamilies: string[];
  dimmedAlpha: number;
  clipping: [number, number, number];
  leftOpen: boolean;
  rightOpen: boolean;
  bottomOpen: boolean;
  fullScreenViewport: boolean;
  commandPaletteOpen: boolean;
  savedCameras: SavedCamera[];

  setTheme: (t: "dark" | "light") => void;
  toggleTheme: () => void;
  setWorkspace: (w: WorkspaceId) => void;
  setDatasetVersion: (v: string) => void;
  setTargetVersion: (v: string) => void;
  setLod: (l: "overview" | "full") => void;
  setViewMode: (m: ViewMode) => void;
  setOverlayMode: (o: OverlayMode) => void;
  setSelectedBodyId: (id: string | null) => void;
  setIsolatedRegion: (r: string | null) => void;
  toggleFamily: (f: string) => void;
  setDimmedAlpha: (a: number) => void;
  setClipping: (c: [number, number, number]) => void;
  toggleLeft: () => void;
  toggleRight: () => void;
  toggleBottom: () => void;
  toggleFullScreen: () => void;
  setCommandPaletteOpen: (open: boolean) => void;
  addSavedCamera: (cam: SavedCamera) => void;
}

export const useNeuroStore = create<NeuroState>((set) => ({
  theme: (localStorage.getItem("neuroos-theme") as "dark" | "light") || "dark",
  activeWorkspace: "anatomy",
  datasetVersion: "fafb",
  targetVersion: "mcns",
  lod: "overview",
  viewMode: "single",
  overlayMode: "family",
  selectedBodyId: null,
  isolatedRegion: null,
  visibleFamilies: Object.keys(FAMILY_COLORS),
  dimmedAlpha: 0.08,
  clipping: [1.5, 1.5, 1.5],
  leftOpen: true,
  rightOpen: true,
  bottomOpen: true,
  fullScreenViewport: false,
  commandPaletteOpen: false,
  savedCameras: [
    { name: "Anterior (FAFB14 -Z)", position: [0, 0, -3.2], target: [0, 0, 0] },
    { name: "Dorsal (FAFB14 -Y)", position: [0, -3.2, 0.001], target: [0, 0, 0] },
    { name: "Lateral (FAFB14 -X)", position: [-3.2, 0, 0], target: [0, 0, 0] },
  ],

  setTheme: (theme) => {
    localStorage.setItem("neuroos-theme", theme);
    document.documentElement.dataset.theme = theme;
    set({ theme });
  },
  toggleTheme: () =>
    set((s) => {
      const next = s.theme === "dark" ? "light" : "dark";
      localStorage.setItem("neuroos-theme", next);
      document.documentElement.dataset.theme = next;
      return { theme: next };
    }),
  setWorkspace: (activeWorkspace) => set({ activeWorkspace }),
  setDatasetVersion: (datasetVersion) => set({ datasetVersion, selectedBodyId: null }),
  setTargetVersion: (targetVersion) => set({ targetVersion }),
  setLod: (lod) => set({ lod }),
  setViewMode: (viewMode) => set({ viewMode }),
  setOverlayMode: (overlayMode) => set({ overlayMode }),
  setSelectedBodyId: (selectedBodyId) => set({ selectedBodyId }),
  setIsolatedRegion: (isolatedRegion) => set({ isolatedRegion }),
  toggleFamily: (fam) =>
    set((s) => ({
      visibleFamilies: s.visibleFamilies.includes(fam)
        ? s.visibleFamilies.filter((f) => f !== fam)
        : [...s.visibleFamilies, fam],
    })),
  setDimmedAlpha: (dimmedAlpha) => set({ dimmedAlpha }),
  setClipping: (clipping) => set({ clipping }),
  toggleLeft: () => set((s) => ({ leftOpen: !s.leftOpen })),
  toggleRight: () => set((s) => ({ rightOpen: !s.rightOpen })),
  toggleBottom: () => set((s) => ({ bottomOpen: !s.bottomOpen })),
  toggleFullScreen: () => set((s) => ({ fullScreenViewport: !s.fullScreenViewport })),
  setCommandPaletteOpen: (commandPaletteOpen) => set({ commandPaletteOpen }),
  addSavedCamera: (cam) => set((s) => ({ savedCameras: [...s.savedCameras, cam] })),
}));
