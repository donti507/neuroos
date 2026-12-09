/**
 * High-performance Three.js renderer merging all neuron skeletons into one LineSegments.
 */

import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { edgeCount, familyOf, vertexAt } from './anatomy.mjs';
import { FAMILY_COLORS } from './data.mjs';

export class MergedSkeletonView {
  constructor(container, bundle, { onHover = null, dimBackground = false } = {}) {
    this.container = container;
    this.bundle = bundle;
    this.onHover = onHover;
    this.dimBackground = dimBackground;
    this.disposed = false;

    const width = Math.max(container.clientWidth || 400, 100);
    const height = Math.max(container.clientHeight || 360, 100);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b0f17);

    this.camera = new THREE.PerspectiveCamera(42, width / height, 0.05, 50);
    this.camera.position.set(0, 0.3, 3.3);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(width, height);
    container.appendChild(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = false;

    const ambient = new THREE.AmbientLight(0xffffff, 0.7);
    const dir = new THREE.DirectionalLight(0xffffff, 0.8);
    dir.position.set(2, 3, 4);
    this.scene.add(ambient, dir);

    this._buildRegions(bundle.regions || []);
    this._buildMergedSkeletons(bundle);
    this._buildSomaPicker(bundle);

    this.diffGroup = null;
    this._renderPending = false;

    this.controls.addEventListener('change', () => this.requestRender());

    this._resizeObserver = new ResizeObserver(() => this._resize());
    this._resizeObserver.observe(container);

    if (onHover) {
      this._raycaster = new THREE.Raycaster();
      this._raycaster.params.Points.threshold = 0.06;
      this._pointer = new THREE.Vector2();
      this._onPointerMove = (ev) => this._handlePointerMove(ev);
      this.renderer.domElement.addEventListener('pointermove', this._onPointerMove);
    }

    this.requestRender();
  }

  requestRender() {
    if (this.disposed || this._renderPending) return;
    this._renderPending = true;
    requestAnimationFrame(() => {
      this._renderPending = false;
      if (this.disposed) return;
      this.renderer.render(this.scene, this.camera);
    });
  }

  _buildRegions(regions) {
    const regionColors = {
      EB: 0x38bdf8,
      PB: 0xa78bfa,
      FB: 0x34d399,
      NO: 0xfbbf24,
    };
    for (const reg of regions) {
      if (!reg.positions || !reg.positions.length) continue;
      const geom = new THREE.BufferGeometry();
      geom.setAttribute('position', new THREE.BufferAttribute(reg.positions, 3));
      geom.computeVertexNormals();
      const mat = new THREE.MeshLambertMaterial({
        color: regionColors[reg.name] || 0x64748b,
        transparent: true,
        opacity: 0.14,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      this.scene.add(new THREE.Mesh(geom, mat));
    }
  }

  _buildMergedSkeletons(bundle) {
    let totalSegments = 0;
    for (const skel of bundle.skeletons.values()) {
      totalSegments += edgeCount(skel);
    }
    const positions = new Float32Array(totalSegments * 6);
    const colors = new Float32Array(totalSegments * 6);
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
      this.neuronRanges.set(id, { startVertex, count: nEdges * 2, rgb });
    }

    this.geometry = new THREE.BufferGeometry();
    this.geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    this.colorAttr = new THREE.BufferAttribute(colors, 3);
    this.geometry.setAttribute('color', this.colorAttr);

    const mat = new THREE.LineBasicMaterial({
      vertexColors: true,
      transparent: true,
      opacity: this.dimBackground ? 0.45 : 0.85,
    });
    this.lines = new THREE.LineSegments(this.geometry, mat);
    this.scene.add(this.lines);
  }

  _buildSomaPicker(bundle) {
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
    const mat = new THREE.PointsMaterial({ size: 0.025, color: 0xffffff, transparent: true, opacity: 0.0 });
    this.pickerPoints = new THREE.Points(geom, mat);
    this.pickerIds = ids;
    this.scene.add(this.pickerPoints);
  }

  _handlePointerMove(ev) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this._pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    this._pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    this._raycaster.setFromCamera(this._pointer, this.camera);
    const hits = this._raycaster.intersectObject(this.pickerPoints, false);
    if (hits.length > 0) {
      const id = this.pickerIds[hits[0].index];
      const neuron = this.bundle.neuronsById.get(id) || { id, type: 'unknown', family: 'OTHER' };
      this.onHover(neuron, ev.clientX, ev.clientY);
    } else {
      this.onHover(null, ev.clientX, ev.clientY);
    }
  }

  colorByType() {
    const arr = this.colorAttr.array;
    for (const { startVertex, count, rgb } of this.neuronRanges.values()) {
      for (let v = 0; v < count; v++) {
        const idx = (startVertex + v) * 3;
        arr[idx] = rgb[0];
        arr[idx + 1] = rgb[1];
        arr[idx + 2] = rgb[2];
      }
    }
    this.colorAttr.needsUpdate = true;
    this.requestRender();
  }

  setActivity(firingRow, neuronIds, sharedMax = null) {
    const arr = this.colorAttr.array;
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
        // Low firing -> dim grey (~10% brightness)
        r = 0.09;
        g = 0.10;
        b = 0.12;
      } else {
        // Hot colour scale: amber -> bright orange-yellow -> white-hot peak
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
    this.colorAttr.needsUpdate = true;
    this.requestRender();
  }

  setWiringDiffEdges(edges) {
    if (this.diffGroup) {
      this.scene.remove(this.diffGroup);
      this.diffGroup.geometry.dispose();
      this.diffGroup.material.dispose();
      this.diffGroup = null;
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
    const mat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.9 });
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
    this.requestRender();
  }

  dispose() {
    this.disposed = true;
    this._resizeObserver.disconnect();
    if (this._onPointerMove) {
      this.renderer.domElement.removeEventListener('pointermove', this._onPointerMove);
    }
    this.controls.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}
