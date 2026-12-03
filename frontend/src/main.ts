import type { DecodedCTSK } from "./ctskWorker.js";
import { AnatomicalRenderer, FAMILY_COLORS, familyOf, type NeuronMeta } from "./renderer.js";

declare global {
  interface Window {
    __NEUROOS_METRICS__?: Record<string, unknown>;
    __NEUROOS_RENDERER__?: AnatomicalRenderer;
  }
}

const pane3d = document.getElementById("pane-3d")!;
const paneXy = document.getElementById("pane-xy")!;
const paneXz = document.getElementById("pane-xz")!;
const paneYz = document.getElementById("pane-yz")!;
const grid = document.getElementById("viewport-grid")!;

function ensureCanvas(pane: HTMLElement): HTMLCanvasElement {
  const c = document.createElement("canvas");
  pane.appendChild(c);
  return c;
}

const orthoCanvases = {
  xy: ensureCanvas(paneXy),
  xz: ensureCanvas(paneXz),
  yz: ensureCanvas(paneYz),
};

const renderer = new AnatomicalRenderer(pane3d, orthoCanvases);
window.__NEUROOS_RENDERER__ = renderer;

const metrics: Record<string, unknown> = { dataset: "fafb", lod: "overview" };
window.__NEUROOS_METRICS__ = metrics;

const datasetSelect = document.getElementById("dataset-select") as HTMLSelectElement;
const lodSelect = document.getElementById("lod-select") as HTMLSelectElement;
const overlaySelect = document.getElementById("overlay-select") as HTMLSelectElement;
const missingBanner = document.getElementById("missing-banner")!;
const missingTitle = document.getElementById("missing-title")!;
const missingDetail = document.getElementById("missing-detail")!;
const inspectorBox = document.getElementById("neuron-inspector")!;
const provBox = document.getElementById("provenance-box")!;
const telBox = document.getElementById("telemetry-box")!;
const regionTree = document.getElementById("region-tree")!;
const familyFilters = document.getElementById("family-filters")!;
const searchInput = document.getElementById("neuron-search") as HTMLInputElement;

let currentNeurons: NeuronMeta[] = [];
const activeFamilies = new Set<string>(Object.keys(FAMILY_COLORS));

renderer.onSelectNeuron = (n) => {
  metrics.selectedBodyId = n?.bodyId ?? null;
  if (!n) {
    inspectorBox.innerHTML = `<span style="color:var(--muted)">Click a neuron or press [ / ]</span>`;
    return;
  }
  inspectorBox.innerHTML = `
    <div class="kv"><span>bodyId</span><span class="mono">${n.bodyId}</span></div>
    <div class="kv"><span>Type</span><span class="mono">${n.type}</span></div>
    <div class="kv"><span>Family</span><span>${familyOf(n.type)}</span></div>
    <div class="kv"><span>NT Sign</span><span class="mono">${n.nt_sign > 0 ? "+1 (Excitatory)" : "-1 (Inhibitory)"}</span></div>
    <div class="kv"><span>Full Segments</span><span class="mono">${n.full_segments.toLocaleString()}</span></div>
    <div class="kv"><span>Length (µm)</span><span class="mono">${n.length_um ? n.length_um.toFixed(1) : "N/A"}</span></div>
  `;
};

renderer.onTelemetry = (stats) => {
  Object.assign(metrics, stats);
  telBox.innerHTML = Object.entries(stats)
    .map(([k, v]) => `<div class="kv"><span>${k}</span><span>${v}</span></div>`)
    .join("");
};

function renderFamilyFilters(): void {
  familyFilters.innerHTML = "";
  for (const fam of ["EPG", "PEN_a", "PEN_b", "PEG", "Delta7", "ER"]) {
    const rgb = FAMILY_COLORS[fam];
    const row = document.createElement("label");
    row.className = "family-row";
    row.innerHTML = `<span><span class="swatch" style="background:rgb(${rgb.join(",")})"></span>${fam}</span>`;
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = activeFamilies.has(fam);
    cb.onchange = () => {
      if (cb.checked) activeFamilies.add(fam);
      else activeFamilies.delete(fam);
      const alpha = parseFloat((document.getElementById("opacity-slider") as HTMLInputElement).value);
      renderer.setVisibleFamilies(activeFamilies, alpha);
    };
    row.appendChild(cb);
    familyFilters.appendChild(row);
  }
}

function renderRegions(node: Record<string, unknown>, depth = 0): string {
  const id = String(node.id ?? "");
  const code = String(node.code ?? "");
  const name = String(node.name ?? "");
  const children = (node.children as Array<Record<string, unknown>> | undefined) ?? [];
  const fams = (node.families as string[] | undefined) ?? [];
  const avail = fams.length > 0 || code === "WB" || code === "CX";
  const badge = avail ? `<span class="badge pass">CX</span>` : `<span class="badge warn">Ext</span>`;
  return `
    <div style="padding-left:${depth * 10}px; font-size:12px; display:flex; justify-content:space-between; padding-top:2px;">
      <span>${name} <span class="mono" style="color:var(--muted); font-size:10px">${id}</span></span>
      ${badge}
    </div>
    ${children.map((c) => renderRegions(c, depth + 1)).join("")}
  `;
}

function decodeInWorker(buf: ArrayBuffer): Promise<DecodedCTSK> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./ctskWorker.js", import.meta.url), { type: "module" });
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

async function loadDataset(version: string, lod: string): Promise<void> {
  const tStart = performance.now();
  metrics.dataset = version;
  metrics.lod = lod;
  const [covRes, regRes, provRes] = await Promise.all([
    fetch(`/api/v1/anatomy/coverage/${version}`),
    fetch(`/api/v1/anatomy/regions/${version}`),
    fetch(`/api/v1/anatomy/provenance/${version}`),
  ]);
  const cov = await covRes.json();
  const reg = await regRes.json();
  const prov = await provRes.json();

  document.getElementById("coord-badge")!.textContent = `${cov.coordinate_space} ${cov.render_units}`;
  document.getElementById("pane-3d-label")!.textContent = `3D WebGL2 · ${cov.coordinate_space} ${cov.render_units}`;
  regionTree.innerHTML = renderRegions(reg.hierarchy);
  provBox.innerHTML = `
    <div class="kv"><span>Release</span><span class="mono">${prov.release}</span></div>
    <div class="kv"><span>Space</span><span class="mono">${prov.coordinate_space}</span></div>
    <div class="kv"><span>Checksum</span><span class="mono">${prov.graph_checksum}</span></div>
    <div style="font-size:11px; color:var(--muted); margin-top:4px;">${prov.license}</div>
  `;

  if (!cov.has_skeletons) {
    renderer.clearGeometry();
    missingBanner.classList.add("visible");
    missingTitle.textContent = `${version.toUpperCase()} (${cov.coordinate_space}): 3D Skeletons Not Archived Locally`;
    missingDetail.textContent = (cov.missing_data_notes ?? []).join(" ");
    metrics.hasSkeletons = false;
    metrics.totalLoadMs = performance.now() - tStart;
    return;
  }

  missingBanner.classList.remove("visible");
  const [neuRes, geoRes] = await Promise.all([
    fetch(`/api/v1/anatomy/neurons/${version}`),
    fetch(`/api/v1/anatomy/geometry/${version}?lod=${lod}`),
  ]);
  const neuData = await neuRes.json();
  currentNeurons = neuData.neurons;
  const buf = await geoRes.arrayBuffer();
  const decoded = await decodeInWorker(buf);
  const uploadMs = renderer.loadGeometry(decoded, currentNeurons);

  metrics.hasSkeletons = true;
  metrics.nNeurons = decoded.nNeurons;
  metrics.totalSegments = decoded.totalSegments;
  metrics.decodeMs = decoded.decodeMs;
  metrics.uploadMs = uploadMs;
  metrics.totalLoadMs = performance.now() - tStart;
}

datasetSelect.onchange = () => loadDataset(datasetSelect.value, lodSelect.value);
lodSelect.onchange = () => loadDataset(datasetSelect.value, lodSelect.value);
overlaySelect.onchange = () => renderer.setOverlayMode(overlaySelect.value as "family" | "activity" | "uncertainty");

document.getElementById("mode-single")!.onclick = () => {
  grid.classList.remove("quad");
  paneXy.style.display = paneXz.style.display = paneYz.style.display = "none";
  document.getElementById("mode-single")!.classList.add("active");
  document.getElementById("mode-quad")!.classList.remove("active");
  renderer.setQuadMode(false);
};

document.getElementById("mode-quad")!.onclick = () => {
  grid.classList.add("quad");
  paneXy.style.display = paneXz.style.display = paneYz.style.display = "block";
  document.getElementById("mode-quad")!.classList.add("active");
  document.getElementById("mode-single")!.classList.remove("active");
  renderer.setQuadMode(true);
};

document.getElementById("theme-toggle")!.onclick = () => {
  const html = document.documentElement;
  const next = html.dataset.theme === "dark" ? "light" : "dark";
  html.dataset.theme = next;
  renderer.setTheme(next === "dark");
};

for (const id of ["clip-x", "clip-y", "clip-z"]) {
  document.getElementById(id)!.addEventListener("input", () => {
    const cx = parseFloat((document.getElementById("clip-x") as HTMLInputElement).value);
    const cy = parseFloat((document.getElementById("clip-y") as HTMLInputElement).value);
    const cz = parseFloat((document.getElementById("clip-z") as HTMLInputElement).value);
    renderer.setClipping(cx, cy, cz);
  });
}

document.getElementById("opacity-slider")!.addEventListener("input", (ev) => {
  renderer.setVisibleFamilies(activeFamilies, parseFloat((ev.target as HTMLInputElement).value));
});

document.querySelectorAll<HTMLButtonElement>("button[data-cam]").forEach((btn) => {
  btn.onclick = () => renderer.setCameraPreset(btn.dataset.cam as "anterior" | "dorsal" | "lateral" | "reset");
});

searchInput.addEventListener("keydown", (ev) => {
  if (ev.key !== "Enter") return;
  const q = searchInput.value.trim().toLowerCase();
  const match = currentNeurons.find((n) => n.bodyId === q || n.type.toLowerCase().includes(q));
  if (match) renderer.selectByIndex(match.index);
});

window.addEventListener("keydown", (ev) => {
  if (ev.target === searchInput) return;
  if (ev.key === "]") renderer.stepSelection(1);
  else if (ev.key === "[") renderer.stepSelection(-1);
});

renderFamilyFilters();
loadDataset("fafb", "overview");
