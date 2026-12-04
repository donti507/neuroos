import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { DecodedCTSK } from "./ctskWorker.js";

export interface NeuronMeta {
  index: number;
  bodyId: string;
  type: string;
  nt_sign: number;
  has_skeleton: boolean;
  full_segments: number;
  overview_segments: number;
  length_um: number | null;
}

// Colorblind-safe Okabe-Ito family palette
export const FAMILY_COLORS: Record<string, [number, number, number]> = {
  EPG: [0, 114, 178],
  EPGt: [0, 114, 178],
  PEN_a: [213, 94, 0],
  PEN_b: [230, 159, 0],
  PEG: [0, 158, 115],
  Delta7: [204, 121, 167],
  ER: [86, 180, 233],
  OTHER: [127, 127, 127],
};

export function familyOf(type: string): string {
  for (const key of ["EPGt", "EPG", "PEN_a", "PEN_b", "PEG", "Delta7"]) {
    if (type.startsWith(key)) return key === "EPGt" ? "EPG" : key;
  }
  if (/^ER\d/.test(type) || type.startsWith("ER")) return "ER";
  return "OTHER";
}

export class AnatomicalRenderer {
  private container: HTMLElement;
    public renderer: THREE.WebGLRenderer;
  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private lineMesh: THREE.LineSegments | null = null;
  private anchorPoints: THREE.Points | null = null;
  private colorAttr: THREE.BufferAttribute | null = null;
  private decoded: DecodedCTSK | null = null;
  private neurons: NeuronMeta[] = [];
  private selectedIdx = -1;
  private visibleFamilies = new Set<string>(Object.keys(FAMILY_COLORS));
  private dimmedAlpha = 0.08;
  private overlayMode: "family" | "activity" | "uncertainty" = "family";
  private clipPlanes = [
    new THREE.Plane(new THREE.Vector3(-1, 0, 0), 1.5),
    new THREE.Plane(new THREE.Vector3(0, -1, 0), 1.5),
    new THREE.Plane(new THREE.Vector3(0, 0, -1), 1.5),
  ];
  private raycaster = new THREE.Raycaster();
  private rafId = 0;
  private frameCount = 0;
  private fps = 0;
  private lastFpsTime = performance.now();
  private orthoCanvases: { xy: HTMLCanvasElement; xz: HTMLCanvasElement; yz: HTMLCanvasElement } | null = null;
  private quadMode = false;
  private neuropilMeshes = new Map<string, THREE.Mesh>();
  private highlightedIndices = new Set<number>();
  public onSelectNeuron?: (neuron: NeuronMeta | null) => void;
  public onTelemetry?: (stats: Record<string, number | string>) => void;

  constructor(
    container: HTMLElement,
    orthoCanvases?: { xy: HTMLCanvasElement; xz: HTMLCanvasElement; yz: HTMLCanvasElement },
  ) {
    this.container = container;
    this.orthoCanvases = orthoCanvases ?? null;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.localClippingEnabled = true;
    this.renderer.setSize(container.clientWidth || 800, container.clientHeight || 600);
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0d1117);
    this.scene.add(new THREE.AmbientLight(0xffffff, 0.65));
    const keyLight = new THREE.DirectionalLight(0xffffff, 0.75);
    keyLight.position.set(2, -3, -2);
    this.scene.add(keyLight);

    const aspect = (container.clientWidth || 800) / Math.max(container.clientHeight || 600, 1);
    this.camera = new THREE.PerspectiveCamera(42, aspect, 0.05, 50);
    this.camera.position.set(0, 0, 3.2);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;

    this.raycaster.params.Line = { threshold: 0.025 };
    this.raycaster.params.Points = { threshold: 0.04 };

    this.renderer.domElement.addEventListener("pointerdown", this.handlePointerDown);
    window.addEventListener("resize", this.handleResize);
    this.animate();
  }

  public setTheme(dark: boolean): void {
    this.scene.background = new THREE.Color(dark ? 0x0d1117 : 0xf6f8fa);
    if (this.quadMode) this.drawOrthoViews();
  }

  public setQuadMode(enabled: boolean): void {
    this.quadMode = enabled;
    this.handleResize();
    if (enabled) this.drawOrthoViews();
  }

  public setClipping(xMax: number, yMax: number, zMax: number): void {
    this.clipPlanes[0].constant = xMax;
    this.clipPlanes[1].constant = yMax;
    this.clipPlanes[2].constant = zMax;
  }

  public setHighlightedIndices(indices: number[]): void {
    this.highlightedIndices = new Set(indices);
    this.refreshColors();
    if (this.quadMode) this.drawOrthoViews();
  }

  public setNeuropilOpacity(opacity: number): void {
    for (const m of this.neuropilMeshes.values()) {
      (m.material as THREE.MeshPhongMaterial).opacity = opacity;
    }
  }

  public setRegionIsolation(bboxMinUm: [number, number, number], bboxMaxUm: [number, number, number]): void {
    if (!this.decoded) return;
    const [cx, cy, cz] = this.decoded.center;
    const sc = this.decoded.scale;
    this.clipPlanes[0].constant = (bboxMaxUm[0] - cx) * sc + 0.05;
    this.clipPlanes[1].constant = (bboxMaxUm[1] - cy) * sc + 0.05;
    this.clipPlanes[2].constant = (bboxMaxUm[2] - cz) * sc + 0.05;
  }

  public clearRegionIsolation(): void {
    this.setClipping(1.5, 1.5, 1.5);
  }

  public setCameraPreset(preset: "anterior" | "dorsal" | "lateral" | "reset"): void {
    this.controls.target.set(0, 0, 0);
    // Verified FAFB14 axes: +X right, -Y dorsal (up), +Z posterior
    if (preset === "anterior" || preset === "reset") {
      this.camera.position.set(0, 0, -3.2);
      this.camera.up.set(0, -1, 0);
    } else if (preset === "dorsal") {
      this.camera.position.set(0, -3.2, 0.001);
      this.camera.up.set(0, 0, -1);
    } else if (preset === "lateral") {
      this.camera.position.set(-3.2, 0, 0);
      this.camera.up.set(0, -1, 0);
    }
    this.controls.update();
  }

  public setCameraState(pos: [number, number, number], target: [number, number, number]): void {
    this.camera.position.set(...pos);
    this.controls.target.set(...target);
    this.camera.up.set(0, -1, 0);
    this.controls.update();
  }

  public getCameraState(): { position: [number, number, number]; target: [number, number, number] } {
    return {
      position: [this.camera.position.x, this.camera.position.y, this.camera.position.z],
      target: [this.controls.target.x, this.controls.target.y, this.controls.target.z],
    };
  }

  public exportPngDataUrl(opts?: { transparent?: boolean }): string {
    const prevBg = this.scene.background;
    if (opts?.transparent) {
      this.scene.background = null;
      this.renderer.setClearAlpha(0);
    }
    this.renderer.render(this.scene, this.camera);
    const url = this.renderer.domElement.toDataURL("image/png");
    if (opts?.transparent) {
      this.scene.background = prevBg;
      this.renderer.setClearAlpha(1);
      this.renderer.render(this.scene, this.camera);
    }
    return url;
  }

  public setNeuropilMesh(
    regionCode: string,
    mesh: { vertices: number[]; indices: number[] } | null,
    colorHex = 0x58a6ff,
    opacity = 0.18,
  ): void {
    const prev = this.neuropilMeshes.get(regionCode);
    if (prev) {
      this.scene.remove(prev);
      prev.geometry.dispose();
      (prev.material as THREE.Material).dispose();
      this.neuropilMeshes.delete(regionCode);
    }
    if (!mesh || !this.decoded) return;
    const [cx, cy, cz] = this.decoded.center;
    const sc = this.decoded.scale;
    const pos = new Float32Array(mesh.vertices.length);
    for (let i = 0; i < mesh.vertices.length; i += 3) {
      pos[i] = (mesh.vertices[i] - cx) * sc;
      pos[i + 1] = (mesh.vertices[i + 1] - cy) * sc;
      pos[i + 2] = (mesh.vertices[i + 2] - cz) * sc;
    }
    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geom.setIndex(mesh.indices);
    geom.computeVertexNormals();
    const mat = new THREE.MeshPhongMaterial({
      color: colorHex,
      transparent: true,
      opacity,
      depthWrite: false,
      side: THREE.DoubleSide,
      clippingPlanes: this.clipPlanes,
    });
    const m = new THREE.Mesh(geom, mat);
    this.neuropilMeshes.set(regionCode, m);
    this.scene.add(m);
  }

  public clearNeuropilMeshes(): void {
    for (const m of this.neuropilMeshes.values()) {
      this.scene.remove(m);
      m.geometry.dispose();
      (m.material as THREE.Material).dispose();
    }
    this.neuropilMeshes.clear();
  }

  public setVisibleFamilies(families: Set<string>, dimmedAlpha: number): void {
    this.visibleFamilies = families;
    this.dimmedAlpha = dimmedAlpha;
    this.refreshColors();
  }

  public setOverlayMode(mode: "family" | "activity" | "uncertainty"): void {
    this.overlayMode = mode;
    this.refreshColors();
  }

  public loadGeometry(decoded: DecodedCTSK, neurons: NeuronMeta[]): number {
    const t0 = performance.now();
    this.clearGeometry();
    this.decoded = decoded;
    this.neurons = neurons;
    this.selectedIdx = -1;

    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.BufferAttribute(decoded.positions, 3));
    const colors = new Uint8Array(decoded.totalSegments * 8); // 2 vertices * RGBA
    this.colorAttr = new THREE.BufferAttribute(colors, 4, true);
    this.colorAttr.setUsage(THREE.DynamicDrawUsage);
    geom.setAttribute("color", this.colorAttr);

    const mat = new THREE.LineBasicMaterial({
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      clippingPlanes: this.clipPlanes,
    });
    this.lineMesh = new THREE.LineSegments(geom, mat);
    this.scene.add(this.lineMesh);

    const anchorGeom = new THREE.BufferGeometry();
    anchorGeom.setAttribute("position", new THREE.BufferAttribute(decoded.anchors, 3));
    const anchorMat = new THREE.PointsMaterial({ size: 0.035, color: 0xe6edf3, transparent: true, opacity: 0.45 });
    this.anchorPoints = new THREE.Points(anchorGeom, anchorMat);
    this.scene.add(this.anchorPoints);

    this.refreshColors();
    if (this.quadMode) this.drawOrthoViews();
    return performance.now() - t0;
  }

  public clearGeometry(): void {
    if (this.lineMesh) {
      this.scene.remove(this.lineMesh);
      this.lineMesh.geometry.dispose();
      (this.lineMesh.material as THREE.Material).dispose();
      this.lineMesh = null;
    }
    if (this.anchorPoints) {
      this.scene.remove(this.anchorPoints);
      this.anchorPoints.geometry.dispose();
      (this.anchorPoints.material as THREE.Material).dispose();
      this.anchorPoints = null;
    }
    this.clearNeuropilMeshes();
    this.colorAttr = null;
    this.decoded = null;
  }

  public selectByIndex(idx: number): void {
    if (!this.decoded || idx < 0 || idx >= this.neurons.length) {
      this.selectedIdx = -1;
      this.refreshColors();
      this.onSelectNeuron?.(null);
      return;
    }
    this.selectedIdx = idx;
    this.refreshColors();
    this.onSelectNeuron?.(this.neurons[idx]);
    if (this.quadMode) this.drawOrthoViews();
  }

  public stepSelection(delta: number): void {
    if (!this.neurons.length) return;
    const next = this.selectedIdx < 0 ? 0 : (this.selectedIdx + delta + this.neurons.length) % this.neurons.length;
    this.selectByIndex(next);
  }

  public pickAtNormalized(ndcX: number, ndcY: number): number {
    if (!this.decoded || !this.lineMesh) return -1;
    this.raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), this.camera);
    const hits = this.raycaster.intersectObject(this.lineMesh);
    if (hits.length > 0 && hits[0].index !== undefined) {
      const segIdx = Math.floor(hits[0].index / 2);
      const owner = this.decoded.owners[segIdx] ?? -1;
      this.selectByIndex(owner);
      return owner;
    }
    return -1;
  }

  private handlePointerDown = (ev: PointerEvent): void => {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const ndcX = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    const ndcY = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    this.pickAtNormalized(ndcX, ndcY);
  };

  private refreshColors(): void {
    if (!this.decoded || !this.colorAttr) return;
    const arr = this.colorAttr.array as Uint8Array;
    const ranges = this.decoded.neuronSegmentRanges;
    const hasSel = this.selectedIdx >= 0;

    for (let ni = 0; ni < this.decoded.nNeurons; ni++) {
      const meta = this.neurons[ni];
      const fam = meta ? familyOf(meta.type) : "OTHER";
      const vis = this.visibleFamilies.has(fam);
      let rgb = FAMILY_COLORS[fam] ?? FAMILY_COLORS.OTHER;

      if (this.overlayMode === "activity" && meta) {
        // Deterministic spatial/family activation proxy for rendering overlay test
        const v = fam === "EPG" ? 0.9 : fam === "PEN_a" || fam === "PEN_b" ? 0.6 : 0.25;
        rgb = [Math.round(68 + v * 185), Math.round(1 + v * 220), Math.round(84 + (1 - v) * 90)];
      } else if (this.overlayMode === "uncertainty" && meta) {
        const u = Math.min(1, (meta.full_segments % 100) / 100);
        rgb = [Math.round(47 + u * 200), Math.round(129 - u * 40), Math.round(247 - u * 170)];
      }

      const isSel = ni === this.selectedIdx;
      const isHi = this.highlightedIndices.has(ni);
      const hasHi = this.highlightedIndices.size > 0;
      const alpha = !vis ? 0 : (hasSel || hasHi) ? (isSel || isHi ? 255 : Math.round(this.dimmedAlpha * 255)) : 215;
      const r = isSel ? 255 : rgb[0];
      const g = isSel ? 255 : rgb[1];
      const b = isSel ? 255 : rgb[2];

      const start = ranges[ni * 2];
      const count = ranges[ni * 2 + 1];
      for (let s = 0; s < count; s++) {
        const p = (start + s) * 8;
        arr[p] = r; arr[p + 1] = g; arr[p + 2] = b; arr[p + 3] = alpha;
        arr[p + 4] = r; arr[p + 5] = g; arr[p + 6] = b; arr[p + 7] = alpha;
      }
    }
    this.colorAttr.needsUpdate = true;
    if (this.quadMode) this.drawOrthoViews();
  }

  public drawOrthoViews(): void {
    if (!this.orthoCanvases || !this.decoded) return;
    // Verified FAFB14 orientation:
    // XY Anterior: +X right, +Y ventral (down -> sign +1)
    // XZ Dorsal:   +X right, +Z posterior (down -> sign +1)
    // YZ Lateral:  +Z posterior right, +Y ventral (down -> sign +1)
    const planes: Array<[HTMLCanvasElement, number, number, number]> = [
      [this.orthoCanvases.xy, 0, 1, 1],
      [this.orthoCanvases.xz, 0, 2, 1],
      [this.orthoCanvases.yz, 2, 1, 1],
    ];
    const pos = this.decoded.positions;
    const ranges = this.decoded.neuronSegmentRanges;
    const stride = Math.max(1, Math.floor(this.decoded.totalSegments / 30000));

    for (const [canvas, axA, axB, signB] of planes) {
      const w = (canvas.width = canvas.clientWidth || 320);
      const h = (canvas.height = canvas.clientHeight || 240);
      const ctx = canvas.getContext("2d");
      if (!ctx) continue;
      ctx.clearRect(0, 0, w, h);
      const s = Math.min(w, h) * 0.36;
      const cx = w * 0.5;
      const cy = h * 0.5;

      for (let ni = 0; ni < this.decoded.nNeurons; ni++) {
        const meta = this.neurons[ni];
        const fam = meta ? familyOf(meta.type) : "OTHER";
        if (!this.visibleFamilies.has(fam)) continue;
        const isSel = ni === this.selectedIdx;
        const rgb = isSel ? [255, 255, 255] : (FAMILY_COLORS[fam] ?? FAMILY_COLORS.OTHER);
        ctx.strokeStyle = `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${isSel ? 1 : 0.45})`;
        ctx.lineWidth = isSel ? 1.5 : 0.7;
        ctx.beginPath();
        const start = ranges[ni * 2];
        const count = ranges[ni * 2 + 1];
        for (let k = 0; k < count; k += stride) {
          const p = (start + k) * 6;
          ctx.moveTo(cx + pos[p + axA] * s, cy + signB * pos[p + axB] * s);
          ctx.lineTo(cx + pos[p + 3 + axA] * s, cy + signB * pos[p + 3 + axB] * s);
        }
        ctx.stroke();
      }
    }
  }

  public handleResize = (): void => {
    const w = this.container.clientWidth || 800;
    const h = this.container.clientHeight || 600;
    this.camera.aspect = w / Math.max(h, 1);
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
  };

  private animate = (): void => {
    this.rafId = requestAnimationFrame(this.animate);
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    this.frameCount++;
    const now = performance.now();
    if (now - this.lastFpsTime >= 500) {
      this.fps = Math.round((this.frameCount * 1000) / (now - this.lastFpsTime));
      this.frameCount = 0;
      this.lastFpsTime = now;
      this.onTelemetry?.({
        fps: this.fps,
        geometries: this.renderer.info.memory.geometries,
        textures: this.renderer.info.memory.textures,
        calls: this.renderer.info.render.calls,
        lines: this.renderer.info.render.lines,
      });
    }
  };

  public dispose(): void {
    cancelAnimationFrame(this.rafId);
    this.renderer.domElement.removeEventListener("pointerdown", this.handlePointerDown);
    window.removeEventListener("resize", this.handleResize);
    this.clearGeometry();
    this.controls.dispose();
    this.renderer.dispose();
  }
}
