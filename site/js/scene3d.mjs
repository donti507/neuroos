/**
 * High-performance Three.js renderer with LineSegments2 wide lines,
 * UnrealBloomPass postprocessing, depth fog, glassy neuropils, and
 * difference / partner / family highlight modes.
 */

import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { LineSegments2 } from '../vendor/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from '../vendor/addons/lines/LineSegmentsGeometry.js';
import { LineMaterial } from '../vendor/addons/lines/LineMaterial.js';
import { EffectComposer } from '../vendor/addons/postprocessing/EffectComposer.js';
import { RenderPass } from '../vendor/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from '../vendor/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from '../vendor/addons/postprocessing/OutputPass.js';
import { edgeCount, familyOf, vertexAt } from './anatomy.mjs';
import { FAMILY_COLORS } from './data.mjs';

const REDUCED_MOTION =
  typeof window !== 'undefined' &&
  window.matchMedia &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export class MergedSkeletonView {
  constructor(
    container,
    bundle,
    {
      onHover = null,
      onClick = null,
      dimBackground = false,
      useBloom = false,
      autoRotate = false,
      lineWidth = 1.8,
    } = {}
  ) {
    this.container = container;
    this.bundle = bundle;
    this.onHover = onHover;
    this.onClick = onClick;
    this.dimBackground = dimBackground;
    this.useBloom = useBloom;
    this.autoRotate = autoRotate && !REDUCED_MOTION;
    this.lineWidth = lineWidth;
    this.disposed = false;
    this.isVisible = true;

    const width = Math.max(container.clientWidth || 400, 100);
    const height = Math.max(container.clientHeight || 360, 100);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x06080f);
    this.scene.fog = new THREE.FogExp2(0x06080f, 0.16);

    this.camera = new THREE.PerspectiveCamera(42, width / height, 0.05, 50);
    this.camera.position.set(0, 0.3, 3.25);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(width, height);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    container.appendChild(this.renderer.domElement);

    const gl = this.renderer.getContext();
    const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
    const glRenderer = dbg ? String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || '') : '';
    this._isSoftware =
      Boolean(typeof navigator !== 'undefined' && navigator.webdriver) ||
      !glRenderer ||
      /SwiftShader|llvmpipe|Software|Subzero|Mesa|ANGLE \(Google/i.test(glRenderer);
    this._slowRenderer = this._isSoftware;
    if (this._isSoftware) {
      this.autoRotate = false;
      this.useBloom = false;
    }

    if (this.useBloom) {
      this.composer = new EffectComposer(this.renderer);
      this.composer.addPass(new RenderPass(this.scene, this.camera));
      this.bloomPass = new UnrealBloomPass(new THREE.Vector2(width, height), 0.52, 0.35, 0.25);
      this.composer.addPass(this.bloomPass);
      this.composer.addPass(new OutputPass());
    } else {
      this.composer = null;
    }

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = false;
    this.controls.autoRotate = this.autoRotate;
    this.controls.autoRotateSpeed = 0.55;

    const ambient = new THREE.AmbientLight(0xc7d2fe, 0.65);
    const keyLight = new THREE.DirectionalLight(0xe0e7ff, 0.95);
    keyLight.position.set(2.5, 3.5, 4);
    const rimLight = new THREE.DirectionalLight(0x818cf8, 0.45);
    rimLight.position.set(-3, -1, -2);
    this.scene.add(ambient, keyLight, rimLight);

    this._buildRegions(bundle.regions || []);
    this._buildMergedSkeletons(bundle, width, height);
    this._buildSomaPicker();

    this.diffGroup = null;
    this._renderPending = false;
    this._camTween = null;

    this.controls.addEventListener('change', () => this.requestRender());

    this._resizeObserver = new ResizeObserver(() => this._resize());
    this._resizeObserver.observe(container);

    this._visObserver = new IntersectionObserver(
      (entries) => {
        this.isVisible = entries.some((e) => e.isIntersecting);
        if (this.isVisible) {
          this.requestRender();
          if (this.autoRotate) this._startAutoLoop();
        }
      },
      { threshold: 0.01 }
    );
    this._visObserver.observe(container);

    if (onHover || onClick) {
      this._raycaster = new THREE.Raycaster();
      this._raycaster.params.Points.threshold = 0.065;
      this._pointer = new THREE.Vector2();
      this._downPos = null;
      this._onPointerDown = (ev) => {
        this._downPos = { x: ev.clientX, y: ev.clientY };
      };
      this._onPointerMove = (ev) => this._handlePointerMove(ev);
      this._onPointerUp = (ev) => this._handlePointerUp(ev);
      this.renderer.domElement.addEventListener('pointerdown', this._onPointerDown);
      this.renderer.domElement.addEventListener('pointermove', this._onPointerMove);
      this.renderer.domElement.addEventListener('pointerup', this._onPointerUp);
    }

    this.requestRender();
    if (this.autoRotate) {
      setTimeout(() => {
        if (!this.disposed && this.autoRotate && !this._slowRenderer) {
          this._startAutoLoop();
        }
      }, 200);
    }
  }

  _startAutoLoop() {
    if (this._autoLoopActive || this.disposed || !this.autoRotate || this._slowRenderer) return;
    this._autoLoopActive = true;
    const step = () => {
      if (this.disposed || !this.autoRotate || !this.isVisible || this._slowRenderer) {
        this._autoLoopActive = false;
        return;
      }
      this.controls.update();
      this._drawNow();
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  _drawNow() {
    if (this.disposed) return;
    const t0 = performance.now();
    if (this.composer && !this._slowRenderer) {
      this.composer.render();
    } else {
      this.renderer.render(this.scene, this.camera);
    }
    const dt = performance.now() - t0;
    if (dt > 120) {
      this._slowRenderer = true;
      this.autoRotate = false;
      this.controls.autoRotate = false;
    }
  }

  requestRender() {
    if (this.disposed || this._renderPending || !this.isVisible) return;
    this._renderPending = true;
    requestAnimationFrame(() => {
      this._renderPending = false;
      this._drawNow();
    });
  }

  setCameraPreset(posArr, targetArr, durationMs = 600) {
    const startPos = this.camera.position.clone();
    const startTgt = this.controls.target.clone();
    const endPos = new THREE.Vector3(...posArr);
    const endTgt = new THREE.Vector3(...targetArr);
    if (REDUCED_MOTION || durationMs <= 0) {
      this.camera.position.copy(endPos);
      this.controls.target.copy(endTgt);
      this.controls.update();
      this.requestRender();
      return;
    }
    const t0 = performance.now();
    const token = {};
    this._camTween = token;
    const animateCam = (now) => {
      if (this.disposed || this._camTween !== token) return;
      const u = Math.min(1, (now - t0) / durationMs);
      const ease = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
      this.camera.position.lerpVectors(startPos, endPos, ease);
      this.controls.target.lerpVectors(startTgt, endTgt, ease);
      this.controls.update();
      this._drawNow();
      if (u < 1) requestAnimationFrame(animateCam);
    };
    requestAnimationFrame(animateCam);
  }

  _buildRegions(regions) {
    const regionColors = {
      EB: 0x6366f1,
      PB: 0x818cf8,
      FB: 0x34d399,
      NO: 0xfbbf24,
    };
    for (const reg of regions) {
      if (!reg.positions || !reg.positions.length) continue;
      const geom = new THREE.BufferGeometry();
      geom.setAttribute('position', new THREE.BufferAttribute(reg.positions, 3));
      geom.computeVertexNormals();
      const mat = new THREE.MeshPhongMaterial({
        color: regionColors[reg.name] || 0x64748b,
        emissive: regionColors[reg.name] || 0x1e293b,
        emissiveIntensity: 0.12,
        shininess: 90,
        specular: 0x94a3b8,
        transparent: true,
        opacity: 0.13,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      this.scene.add(new THREE.Mesh(geom, mat));
    }
  }

  _buildMergedSkeletons(bundle, width, height) {
    let totalSegments = 0;
    for (const skel of bundle.skeletons.values()) {
      totalSegments += edgeCount(skel);
    }
    const positions = new Float32Array(totalSegments * 6);
    const colors = new Float32Array(totalSegments * 6);
    this.colorBuffer = colors;
    this.neuronRanges = new Map();
    this.somaPositions = new Map();

    const { transform } = bundle.norm;
    let cursor = 0;
    for (const [id, skel] of bundle.skeletons.entries()) {
      const startVertex = cursor;
      const nEdges = edgeCount(skel);
      const neuron = bundle.neuronsById.get(id) || { id, type: 'unknown', family: 'OTHER' };
      const fam = familyOf(neuron);
      const rgb = FAMILY_COLORS[fam] || FAMILY_COLORS.OTHER;

      const somaRaw = vertexAt(skel, 0);
      this.somaPositions.set(id, transform([somaRaw[0], somaRaw[1], somaRaw[2]]));

      const verts = skel.vertices;
      const edges = skel.edges;
      for (let e = 0; e < nEdges; e++) {
        const i0 = edges[e * 2] * 3;
        const i1 = edges[e * 2 + 1] * 3;
        const p0 = transform([verts[i0], verts[i0 + 1], verts[i0 + 2]]);
        const p1 = transform([verts[i1], verts[i1 + 1], verts[i1 + 2]]);

        const base = cursor * 3;
        positions[base] = p0[0];
        positions[base + 1] = p0[1];
        positions[base + 2] = p0[2];
        positions[base + 3] = p1[0];
        positions[base + 4] = p1[1];
        positions[base + 5] = p1[2];

        const cScale = this.dimBackground ? 0.25 : 1.0;
        colors[base] = rgb[0] * cScale;
        colors[base + 1] = rgb[1] * cScale;
        colors[base + 2] = rgb[2] * cScale;
        colors[base + 3] = rgb[0] * cScale;
        colors[base + 4] = rgb[1] * cScale;
        colors[base + 5] = rgb[2] * cScale;

        cursor += 2;
      }
      this.neuronRanges.set(id, { startVertex, count: nEdges * 2, rgb, fam });
    }

    if (this._isSoftware) {
      this.geometry = new THREE.BufferGeometry();
      this.geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
      this.colorAttr = new THREE.BufferAttribute(colors, 3);
      this.geometry.setAttribute('color', this.colorAttr);
      const mat = new THREE.LineBasicMaterial({
        vertexColors: true,
        transparent: true,
        opacity: this.dimBackground ? 0.45 : 0.9,
      });
      this.lines = new THREE.LineSegments(this.geometry, mat);
      this.scene.add(this.lines);
    } else {
      this.geometry = new LineSegmentsGeometry();
      this.geometry.setPositions(positions);
      this.geometry.setColors(colors);

      this.lineMaterial = new LineMaterial({
        linewidth: this.lineWidth,
        vertexColors: true,
        worldUnits: false,
        transparent: true,
        opacity: this.dimBackground ? 0.45 : 0.9,
        resolution: new THREE.Vector2(width, height),
      });
      this.lines = new LineSegments2(this.geometry, this.lineMaterial);
      this.scene.add(this.lines);
    }
  }

  _markColorsDirty() {
    if (this.colorAttr) {
      this.colorAttr.needsUpdate = true;
    } else {
      this.geometry.attributes.instanceColorStart.data.needsUpdate = true;
    }
    this.requestRender();
  }

  _buildSomaPicker() {
    const ids = Array.from(this.somaPositions.keys());
    const pos = new Float32Array(ids.length * 3);
    ids.forEach((id, idx) => {
      const p = this.somaPositions.get(id);
      pos[idx * 3] = p[0];
      pos[idx * 3 + 1] = p[1];
      pos[idx * 3 + 2] = p[2];
    });
    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const mat = new THREE.PointsMaterial({ size: 0.03, color: 0xffffff, transparent: true, opacity: 0.0 });
    this.pickerPoints = new THREE.Points(geom, mat);
    this.pickerIds = ids;
    this.scene.add(this.pickerPoints);
  }

  _pickNeuron(ev) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this._pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    this._pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    this._raycaster.setFromCamera(this._pointer, this.camera);
    const hits = this._raycaster.intersectObject(this.pickerPoints, false);
    if (!hits.length) return null;
    const id = this.pickerIds[hits[0].index];
    return this.bundle.neuronsById.get(id) || { id, type: 'unknown', family: 'OTHER' };
  }

  _handlePointerMove(ev) {
    if (!this.onHover) return;
    const neuron = this._pickNeuron(ev);
    this.onHover(neuron, ev.clientX, ev.clientY);
  }

  _handlePointerUp(ev) {
    if (!this.onClick || !this._downPos) return;
    const dist = Math.hypot(ev.clientX - this._downPos.x, ev.clientY - this._downPos.y);
    if (dist > 5) return;
    const neuron = this._pickNeuron(ev);
    if (neuron) this.onClick(neuron);
  }

  colorByType() {
    const arr = this.colorBuffer;
    for (const { startVertex, count, rgb } of this.neuronRanges.values()) {
      for (let v = 0; v < count; v++) {
        const idx = (startVertex + v) * 3;
        arr[idx] = rgb[0];
        arr[idx + 1] = rgb[1];
        arr[idx + 2] = rgb[2];
      }
    }
    this._markColorsDirty();
  }

  highlightFamily(activeFamily) {
    const arr = this.colorBuffer;
    for (const { startVertex, count, rgb, fam } of this.neuronRanges.values()) {
      const match = !activeFamily || fam === activeFamily;
      const r = match ? rgb[0] : 0.08;
      const g = match ? rgb[1] : 0.09;
      const b = match ? rgb[2] : 0.12;
      for (let v = 0; v < count; v++) {
        const idx = (startVertex + v) * 3;
        arr[idx] = r;
        arr[idx + 1] = g;
        arr[idx + 2] = b;
      }
    }
    this._markColorsDirty();
  }

  highlightPartners(centerId, partnerIds) {
    const arr = this.colorBuffer;
    const partnerSet = new Set(partnerIds.map(String));
    const cid = String(centerId);
    for (const [id, { startVertex, count, rgb }] of this.neuronRanges.entries()) {
      let r = 0.07, g = 0.08, b = 0.10;
      if (id === cid) {
        r = 1.0; g = 0.96; b = 0.7;
      } else if (partnerSet.has(id)) {
        r = Math.min(1, rgb[0] * 1.2);
        g = Math.min(1, rgb[1] * 1.2);
        b = Math.min(1, rgb[2] * 1.2);
      }
      for (let v = 0; v < count; v++) {
        const idx = (startVertex + v) * 3;
        arr[idx] = r;
        arr[idx + 1] = g;
        arr[idx + 2] = b;
      }
    }
    this._markColorsDirty();
  }

  setActivity(firingRow, neuronIds, sharedMax = null) {
    const arr = this.colorBuffer;
    let maxVal = sharedMax !== null && sharedMax > 0 ? sharedMax : 0.5;
    if (sharedMax === null) {
      for (let i = 0; i < firingRow.length; i++) {
        if (firingRow[i] > maxVal) maxVal = firingRow[i];
      }
    }
    const invMax = 1.0 / Math.max(maxVal, 1e-6);

    for (let i = 0; i < neuronIds.length; i++) {
      const range = this.neuronRanges.get(String(neuronIds[i]));
      if (!range) continue;
      const t = Math.min(1.0, Math.max(0.0, firingRow[i] * invMax));
      let r, g, b;
      if (t < 0.08) {
        r = 0.09;
        g = 0.10;
        b = 0.12;
      } else {
        const u = (t - 0.08) / 0.92;
        if (u < 0.5) {
          const k = u * 2.0;
          r = 0.12 + k * 0.86;
          g = 0.12 + k * 0.36;
          b = 0.12 * (1.0 - k);
        } else {
          const k = (u - 0.5) * 2.0;
          r = 0.98 + k * 0.02;
          g = 0.48 + k * 0.50;
          b = k * 0.85;
        }
      }

      const { startVertex, count } = range;
      for (let v = 0; v < count; v++) {
        const idx = (startVertex + v) * 3;
        arr[idx] = r;
        arr[idx + 1] = g;
        arr[idx + 2] = b;
      }
    }
    this._markColorsDirty();
  }

  setDifference(origRow, swapRow, neuronIds) {
    const arr = this.colorBuffer;
    let maxAbsDiff = 0.05;
    for (let i = 0; i < origRow.length; i++) {
      const d = Math.abs(swapRow[i] - origRow[i]);
      if (d > maxAbsDiff) maxAbsDiff = d;
    }
    const inv = 1.0 / maxAbsDiff;

    for (let i = 0; i < neuronIds.length; i++) {
      const range = this.neuronRanges.get(String(neuronIds[i]));
      if (!range) continue;
      const diff = (swapRow[i] - origRow[i]) * inv;
      let r = 0.14, g = 0.15, b = 0.18;
      if (diff > 0.05) {
        const k = Math.min(1, diff);
        r = 0.18 + k * 0.80;
        g = 0.16 * (1 - k * 0.6);
        b = 0.18 * (1 - k * 0.7);
      } else if (diff < -0.05) {
        const k = Math.min(1, -diff);
        r = 0.16 * (1 - k * 0.6);
        g = 0.20 + k * 0.35;
        b = 0.22 + k * 0.76;
      }
      const { startVertex, count } = range;
      for (let v = 0; v < count; v++) {
        const idx = (startVertex + v) * 3;
        arr[idx] = r;
        arr[idx + 1] = g;
        arr[idx + 2] = b;
      }
    }
    this._markColorsDirty();
  }

  setWiringDiffEdges(edges) {
    if (this.diffGroup) {
      this.scene.remove(this.diffGroup);
      this.diffGroup.geometry.dispose();
      this.diffGroup.material.dispose();
      this.diffGroup = null;
    }
    if (!edges || !edges.length) {
      this.requestRender();
      return;
    }

    const top200 = [...edges]
      .sort((a, b) => Math.abs(b[3] - b[2]) - Math.abs(a[3] - a[2]))
      .slice(0, 200);

    const pos = [];
    const col = [];
    for (const [preId, postId, oldW, newW] of top200) {
      const p0 = this.somaPositions.get(String(preId));
      const p1 = this.somaPositions.get(String(postId));
      if (!p0 || !p1) continue;
      pos.push(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2]);
      const stronger = newW > oldW;
      const r = stronger ? 0.94 : 0.23;
      const g = stronger ? 0.27 : 0.51;
      const b = stronger ? 0.27 : 0.96;
      col.push(r, g, b, r, g, b);
    }

    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geom.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    const mat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.92 });
    this.diffGroup = new THREE.LineSegments(geom, mat);
    this.scene.add(this.diffGroup);
    this.requestRender();
  }

  _resize() {
    if (this.disposed) return;
    const w = Math.max(this.container.clientWidth, 100);
    const h = Math.max(this.container.clientHeight, 100);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    if (this.lineMaterial) this.lineMaterial.resolution.set(w, h);
    if (this.composer) this.composer.setSize(w, h);
    this.requestRender();
  }

  dispose() {
    this.disposed = true;
    this._resizeObserver.disconnect();
    this._visObserver.disconnect();
    if (this._onPointerDown) {
      this.renderer.domElement.removeEventListener('pointerdown', this._onPointerDown);
      this.renderer.domElement.removeEventListener('pointermove', this._onPointerMove);
      this.renderer.domElement.removeEventListener('pointerup', this._onPointerUp);
    }
    this.controls.dispose();
    if (this.composer) this.composer.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}
