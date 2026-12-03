import React, { useEffect, useRef, useState } from "react";
import { apiGet, downloadText } from "../api/client";
import type { DecodedCTSK } from "../ctskWorker";
import { AnatomicalRenderer, FAMILY_COLORS, familyOf, type NeuronMeta } from "../renderer";
import { useNeuroStore } from "../store/useNeuroStore";

declare global {
  interface Window {
    __NEUROOS_METRICS__?: Record<string, unknown>;
    __NEUROOS_RENDERER__?: AnatomicalRenderer;
  }
}

function decodeInWorker(buf: ArrayBuffer): Promise<DecodedCTSK> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("../ctskWorker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (ev: MessageEvent<DecodedCTSK>) => {
      worker.terminate();
      resolve(ev.data);
    };
    worker.onerror = (err) => {
      worker.terminate();
      reject(err);
    };
    worker.postMessage(buf, [buf]);
  });
}

export interface AnatomyViewportProps {
  onCoverageLoaded?: (cov: Record<string, unknown>, reg: Record<string, unknown>, prov: Record<string, unknown>, neurons: NeuronMeta[]) => void;
}

export const AnatomyViewport: React.FC<AnatomyViewportProps> = ({ onCoverageLoaded }) => {
  const pane3dRef = useRef<HTMLDivElement | null>(null);
  const xyRef = useRef<HTMLCanvasElement | null>(null);
  const xzRef = useRef<HTMLCanvasElement | null>(null);
  const yzRef = useRef<HTMLCanvasElement | null>(null);
  const rendererRef = useRef<AnatomicalRenderer | null>(null);

  const {
    theme,
    datasetVersion,
    lod,
    viewMode,
    overlayMode,
    visibleFamilies,
    dimmedAlpha,
    clipping,
    setSelectedBodyId,
  } = useNeuroStore();

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [missingInfo, setMissingInfo] = useState<{ title: string; detail: string } | null>(null);
  const [coordSpace, setCoordSpace] = useState("FAFB14 um");
  const [telemetry, setTelemetry] = useState<Record<string, number | string>>({});
  const [activeMeshes, setActiveMeshes] = useState<Set<string>>(new Set(["EB", "PB", "FB"]));

  useEffect(() => {
    const renderer = rendererRef.current;
    if (!renderer) return;
    const meshColors: Record<string, number> = {
      EB: 0x58a6ff,
      PB: 0x3fb950,
      FB: 0xd29922,
      NO: 0xf778ba,
      AL_L: 0xa371f7,
      LH_L: 0xff7b72,
      MB_CA_L: 0x79c0ff,
    };
    if (!["fafb", "fafb_buhmann", "fafb_unfiltered"].includes(datasetVersion)) {
      renderer.clearNeuropilMeshes();
      return;
    }
    let cancelled = false;
    for (const code of Object.keys(meshColors)) {
      if (!activeMeshes.has(code)) {
        renderer.setNeuropilMesh(code, null);
      }
    }
    if (loading || missingInfo) return;
    for (const code of activeMeshes) {
      fetch(`/api/v1/anatomy/mesh/${datasetVersion}/${code}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((mesh) => {
          if (!cancelled && mesh?.vertices && mesh?.indices) {
            renderer.setNeuropilMesh(code, mesh, meshColors[code] ?? 0x58a6ff, 0.16);
          }
        })
        .catch(() => {});
    }
    return () => {
      cancelled = true;
    };
  }, [activeMeshes, datasetVersion, loading, missingInfo]);

  useEffect(() => {
    if (!pane3dRef.current || !xyRef.current || !xzRef.current || !yzRef.current) return;
    const r = new AnatomicalRenderer(pane3dRef.current, {
      xy: xyRef.current,
      xz: xzRef.current,
      yz: yzRef.current,
    });
    rendererRef.current = r;
    window.__NEUROOS_RENDERER__ = r;
    r.setTheme(theme === "dark");
    r.onSelectNeuron = (n) => {
      setSelectedBodyId(n?.bodyId ?? null);
      if (window.__NEUROOS_METRICS__) {
        window.__NEUROOS_METRICS__.selectedBodyId = n?.bodyId ?? null;
      }
    };
    r.onTelemetry = (stats) => {
      setTelemetry(stats);
      window.__NEUROOS_METRICS__ = { ...(window.__NEUROOS_METRICS__ ?? {}), ...stats };
    };
    return () => {
      r.dispose();
      rendererRef.current = null;
      if (window.__NEUROOS_RENDERER__ === r) delete window.__NEUROOS_RENDERER__;
    };
  }, []);

  useEffect(() => {
    rendererRef.current?.setTheme(theme === "dark");
  }, [theme]);

  useEffect(() => {
    rendererRef.current?.setQuadMode(viewMode === "quad");
  }, [viewMode]);

  useEffect(() => {
    const mode = overlayMode === "isolated" ? "family" : overlayMode;
    rendererRef.current?.setOverlayMode(mode);
  }, [overlayMode]);

  useEffect(() => {
    rendererRef.current?.setVisibleFamilies(new Set(visibleFamilies), dimmedAlpha);
  }, [visibleFamilies, dimmedAlpha]);

  useEffect(() => {
    rendererRef.current?.setClipping(clipping[0], clipping[1], clipping[2]);
  }, [clipping]);

  // Stale-data safe dataset + LOD loader
  useEffect(() => {
    const ac = new AbortController();
    let cancelled = false;
    const t0 = performance.now();

    async function run() {
      setLoading(true);
      setErrorMsg(null);
      try {
        const [cov, reg, prov] = await Promise.all([
          apiGet<Record<string, unknown>>(`/api/v1/anatomy/coverage/${datasetVersion}`, ac.signal),
          apiGet<Record<string, unknown>>(`/api/v1/anatomy/regions/${datasetVersion}`, ac.signal),
          apiGet<Record<string, unknown>>(`/api/v1/anatomy/provenance/${datasetVersion}`, ac.signal),
        ]);
        if (cancelled) return;

        setCoordSpace(`${cov.coordinate_space} ${cov.render_units}`);
        if (!cov.has_skeletons) {
          rendererRef.current?.clearGeometry();
          setMissingInfo({
            title: `${datasetVersion.toUpperCase()} (${cov.coordinate_space}): 3D Skeletons Not Archived Locally`,
            detail: ((cov.missing_data_notes as string[]) ?? []).join(" "),
          });
          onCoverageLoaded?.(cov, reg, prov, []);
          window.__NEUROOS_METRICS__ = {
            ...(window.__NEUROOS_METRICS__ ?? {}),
            dataset: datasetVersion,
            lod,
            hasSkeletons: false,
            totalSegments: 0,
            totalLoadMs: performance.now() - t0,
          };
          return;
        }

        setMissingInfo(null);
        const [neuData, geoRes] = await Promise.all([
          apiGet<{ neurons: NeuronMeta[] }>(`/api/v1/anatomy/neurons/${datasetVersion}`, ac.signal),
          fetch(`/api/v1/anatomy/geometry/${datasetVersion}?lod=${lod}`, { signal: ac.signal }),
        ]);
        if (!geoRes.ok) throw new Error(`Geometry HTTP ${geoRes.status}`);
        const buf = await geoRes.arrayBuffer();
        if (cancelled) return;

        const decoded = await decodeInWorker(buf);
        if (cancelled) return;

        const uploadMs = rendererRef.current?.loadGeometry(decoded, neuData.neurons) ?? 0;
        onCoverageLoaded?.(cov, reg, prov, neuData.neurons);
        window.__NEUROOS_METRICS__ = {
          ...(window.__NEUROOS_METRICS__ ?? {}),
          dataset: datasetVersion,
          lod,
          hasSkeletons: true,
          nNeurons: decoded.nNeurons,
          totalSegments: decoded.totalSegments,
          decodeMs: decoded.decodeMs,
          uploadMs,
          totalLoadMs: performance.now() - t0,
        };
      } catch (err) {
        if (!cancelled && (err as Error).name !== "AbortError") {
          setErrorMsg((err as Error).message);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    run();
    return () => {
      cancelled = true;
      ac.abort();
    };
  }, [datasetVersion, lod]);

  return (
    <div style={{ position: "relative", width: "100%", height: "100%" }}>
      <div className={`viewport-grid ${viewMode === "quad" ? "quad" : ""}`}>
        <div ref={pane3dRef} className="pane" data-testid="pane-3d">
          <span className="pane-label mono">
            3D WebGL2 · {coordSpace} · {loading ? "Loading..." : `${telemetry.lines ?? 0} segs`} · {telemetry.fps ?? 0} fps
          </span>
          <div style={{ position: "absolute", top: 8, right: 8, display: "flex", gap: 4, zIndex: 3, flexWrap: "wrap", justifyContent: "flex-end", maxWidth: 460 }}>
            {["fafb", "fafb_buhmann", "fafb_unfiltered"].includes(datasetVersion) &&
              ["EB", "PB", "FB", "NO", "AL_L", "LH_L", "MB_CA_L"].map((code) => (
                <button
                  key={code}
                  type="button"
                  style={{
                    fontSize: 10,
                    padding: "2px 6px",
                    background: activeMeshes.has(code) ? "rgba(88,166,255,0.28)" : undefined,
                    borderColor: activeMeshes.has(code) ? "var(--accent)" : undefined,
                  }}
                  onClick={() =>
                    setActiveMeshes((prev) => {
                      const next = new Set(prev);
                      if (next.has(code)) next.delete(code);
                      else next.add(code);
                      return next;
                    })
                  }
                >
                  {code}
                </button>
              ))}
            <button
              type="button"
              onClick={() => {
                const url = rendererRef.current?.exportPngDataUrl();
                if (url) {
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `neuroos_${datasetVersion}_${lod}.png`;
                  a.click();
                }
              }}
            >
              Export PNG
            </button>
            <button
              type="button"
              onClick={() => {
                const url = rendererRef.current?.exportPngDataUrl({ transparent: true });
                if (url) {
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `neuroos_${datasetVersion}_${lod}_transparent.png`;
                  a.click();
                }
              }}
            >
              Transparent PNG
            </button>
          </div>
          <div className="scale-bar">
            <div className="scale-line" style={{ width: 64 }} />
            <span>50 µm</span>
          </div>
          <div className="triad">FAFB14 (+X R · -Y D · +Z P)</div>
        </div>

        <div className="pane" style={{ display: viewMode === "quad" ? "block" : "none" }}>
          <span className="pane-label mono">XY Anterior (X vs -Y) · Orthographic Skeleton Projection</span>
          <canvas ref={xyRef} />
          <div className="scale-bar"><div className="scale-line" style={{ width: 64 }} /><span>50 µm</span></div>
        </div>

        <div className="pane" style={{ display: viewMode === "quad" ? "block" : "none" }}>
          <span className="pane-label mono">XZ Dorsal (X vs +Z) · Orthographic Skeleton Projection</span>
          <canvas ref={xzRef} />
          <div className="scale-bar"><div className="scale-line" style={{ width: 64 }} /><span>50 µm</span></div>
        </div>

        <div className="pane" style={{ display: viewMode === "quad" ? "block" : "none" }}>
          <span className="pane-label mono">YZ Lateral (+Z vs -Y) · Orthographic Skeleton Projection</span>
          <canvas ref={yzRef} />
          <div className="scale-bar"><div className="scale-line" style={{ width: 64 }} /><span>50 µm</span></div>
        </div>
      </div>

      {missingInfo && (
        <div className="missing-banner" data-testid="missing-banner">
          <span className="badge warn">3D MORPHOLOGY NOT ARCHIVED LOCALLY</span>
          <strong>{missingInfo.title}</strong>
          <p style={{ maxWidth: 460, color: "var(--muted)", fontSize: 12 }}>{missingInfo.detail}</p>
        </div>
      )}

      {errorMsg && (
        <div className="missing-banner" data-testid="error-banner">
          <span className="badge err">ANATOMY LOAD ERROR</span>
          <p style={{ maxWidth: 460, color: "var(--err)", fontSize: 12 }}>{errorMsg}</p>
        </div>
      )}
    </div>
  );
};
