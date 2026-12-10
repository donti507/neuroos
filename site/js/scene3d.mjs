import { palette } from './theme-palette.mjs';
import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { familyOf } from './anatomy.mjs';
import { FAMILY_COLORS } from './data.mjs';

const hdScenes = new Map();

async function familyScene(base, entry, loader) {
  const url = base + '/' + entry.file;
  const key = url + '#' + entry.sha256;
  if (!hdScenes.has(key)) {
    const load = async () => {
      const response = await fetch(url);
      if (!response.ok) throw Error('HD download failed');
      const bytes = await response.arrayBuffer();
      if (bytes.byteLength !== entry.bytes) throw Error('HD size mismatch');
      const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
      if (Array.from(digest, b => b.toString(16).padStart(2, '0')).join('') !== entry.sha256) {
        throw Error('HD checksum mismatch');
      }
      const { scene } = await loader.parseAsync(bytes, base + '/');
      return scene;
    };
    hdScenes.set(key, load().catch(error => { hdScenes.delete(key); throw error; }));
  }
  // Share decoded geometry across experiment panels, but never their materials or visibility.
  return (await hdScenes.get(key)).clone(true);
}

const geometryCache = new WeakMap();
const front = [0, 0, 3.4];
const top = [0, 3.4, 0.001];
const scaleMicrometers = 50;

function buildGeometry(bundle) {
  if (geometryCache.has(bundle)) return geometryCache.get(bundle);
  let endpoints = 0;
  for (const skeleton of bundle.skeletons.values()) endpoints += skeleton.edges.length;
  // One indexed batch of screen-space ribbons. Quantized coordinates keep
  // the expanded vertices compact and avoid a draw instance per tiny branch.
  const segments = endpoints / 2;
  const stride = 7;
  const packed = new Int16Array(segments * 4 * stride);
  const indices = new Uint32Array(segments * 6);
  const records = [];
  let segment = 0;
  const { center, scale } = bundle.norm;
  for (const [id, skeleton] of bundle.skeletons) {
    for (let i = 0; i < skeleton.edges.length; i += 2, segment++) {
      const first = segment * 4;
      const offset = first * stride;
      for (let end = 0; end < 2; end++) {
        const vertex = skeleton.edges[i + end];
        for (let axis = 0; axis < 3; axis++) {
          const value = (skeleton.vertices[vertex * 3 + axis] - center[axis]) * scale;
          packed[offset + end * 3 + axis] = Math.round(value * 16384);
        }
      }
      packed[offset + 6] = records.length;
      for (let corner = 1; corner < 4; corner++) {
        packed.copyWithin(offset + corner * stride, offset, offset + stride);
      }
      indices.set([first, first+1, first+2, first+2, first+1, first+3], segment * 6);
    }
    const neuron = bundle.neuronsById.get(id);
    const family = familyOf(neuron);
    const base = FAMILY_COLORS[family] ?? FAMILY_COLORS.OTHER;
    const typeColor = new THREE.Color(...base);
    if (neuron?.type && neuron.type !== family) {
      const hash = Array.from(neuron.type).reduce((n, c) => (31 * n + c.charCodeAt(0)) >>> 0, 0);
      typeColor.offsetHSL(((hash % 17) - 8) / 180, 0, 0);
    }
    records.push({ id, family, color: typeColor.toArray(),
      center: new THREE.Vector3().fromArray(bundle.norm.transform(skeleton.vertices)) });
  }
  const geometry = new THREE.BufferGeometry();
  const buffer = new THREE.InterleavedBuffer(packed, stride);
  geometry.setAttribute('position', new THREE.InterleavedBufferAttribute(buffer, 3, 0));
  geometry.setAttribute('edgeEnd', new THREE.InterleavedBufferAttribute(buffer, 3, 3));
  geometry.setAttribute('slot', new THREE.InterleavedBufferAttribute(buffer, 1, 6));
  geometry.setIndex(new THREE.BufferAttribute(indices, 1));
  const result = { geometry, records };
  geometryCache.set(bundle, result);
  return result;
}

export class AnatomyView {
  constructor(container, bundle, onSelect) {
    this.container = container;
    this.bundle = bundle;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color();
    this.camera = new THREE.PerspectiveCamera(42, 1, 0.05, 32);
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    container.replaceChildren(this.renderer.domElement);
    const canvas = this.renderer.domElement;
    canvas.setAttribute('aria-label', 'Interactive compass anatomy');

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.zoomToCursor = true;
    this.earlyRequests = new Set();
    this.loadDetail = family => this.earlyRequests.add(family);
    this.controls.addEventListener('change', () => this.requestRender());
    this.hemisphere = new THREE.HemisphereLight();
    this.key = new THREE.DirectionalLight();
    this.key.position.set(1, 2, 4);
    this.scene.add(this.hemisphere, this.key);

    this.grid = new THREE.GridHelper(3, 12);
    this.grid.position.y = -bundle.norm.size[1] / 2 - 0.03;
    this.grid.visible = false;
    this.grid.geometry.deleteAttribute('color');
    this.grid.material.vertexColors = false;
    this.scene.add(this.grid);
    const gridButton = document.createElement('button');
    gridButton.type = 'button';
    gridButton.className = 'scene-grid-toggle';
    gridButton.textContent = 'Grid';
    gridButton.setAttribute('aria-pressed', 'false');
    gridButton.addEventListener('click', () => {
      this.grid.visible = !this.grid.visible;
      gridButton.setAttribute('aria-pressed', String(this.grid.visible));
      this.requestRender();
    });
    container.append(gridButton);

    for (const { name, positions } of bundle.regions) {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
      geometry.computeVertexNormals();
      const colors = { EB: '#8198f1', PB: '#5d80c4', FB: '#63769d', NO: '#a47bce' };
      this.scene.add(new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({
        color: colors[name], transparent: true, opacity: 0.10, depthWrite: false, side: THREE.DoubleSide,
      })));
    }

    const { geometry, records } = buildGeometry(bundle);
    this.records = records;
    this.meshes = new Map();
    this.palette = new Uint8Array(records.length * 4);
    this.texture = new THREE.DataTexture(this.palette, records.length, 1);
    const material = new THREE.ShaderMaterial({
      uniforms: {
        palette: { value: this.texture }, paletteSize: { value: records.length },
        viewport: { value: new THREE.Vector2(1, 1) }, lineWidth: { value: 1.25 },
      },
      vertexShader: `
        attribute vec3 edgeEnd;
        attribute float slot;
        varying vec4 neuronColor;
        uniform sampler2D palette;
        uniform float paletteSize, lineWidth;
        uniform vec2 viewport;
        void main() {
          neuronColor = texture2D(palette, vec2((slot + 0.5) / paletteSize, 0.5));
          vec4 a = modelViewMatrix * vec4(position / 16384.0, 1.);
          vec4 b = modelViewMatrix * vec4(edgeEnd / 16384.0, 1.);
          float nearZ = projectionMatrix[3][2] / (1.0 - projectionMatrix[2][2]);
          if (a.z > nearZ && b.z > nearZ) { gl_Position = vec4(2.,2.,2.,1.); return; }
          if (a.z > nearZ) a = mix(a,b,(nearZ-a.z)/(b.z-a.z));
          if (b.z > nearZ) b = mix(b,a,(nearZ-b.z)/(a.z-b.z));
          a = projectionMatrix * a;
          b = projectionMatrix * b;
          vec2 dir = (b.xy/b.w - a.xy/a.w) * viewport;
          vec2 normal = vec2(-dir.y, dir.x) / max(length(dir), 1e-8);
          int corner = gl_VertexID % 4;
          gl_Position = corner < 2 ? a : b;
          float side = (corner % 2 == 0) ? -1. : 1.;
          gl_Position.xy += side * normal * lineWidth / viewport * gl_Position.w;
        }`,
      fragmentShader: `varying vec4 neuronColor; void main() { gl_FragColor = neuronColor; }`,
      transparent: true, depthWrite: false, side: THREE.DoubleSide, forceSinglePass: true,
    });
    this.lines = new THREE.Mesh(geometry, material);
    this.lines.frustumCulled = false;
    this.lines.renderOrder = 1;
    this.scene.add(this.lines);

    this.orientation = document.createElement('span');
    this.orientation.className = 'scene-label';
    this.scale = document.createElement('span');
    this.scale.className = 'scale';
    this.scaleLine = document.createElement('i');
    this.scale.append(this.scaleLine, `${scaleMicrometers} μm`);
    if (bundle.manifest.coordinate_units !== 'micrometers') this.scale.hidden = true;
    container.append(this.orientation, this.scale);
    this.visible = true;
    this.observer = new IntersectionObserver(([entry]) => {
      this.visible = entry.isIntersecting;
      this.requestRender();
    });
    this.observer.observe(container);
    this.resizer = new ResizeObserver(() => this.resize());
    this.resizer.observe(container);

    if (onSelect) {
      let start;
      canvas.addEventListener('pointerdown', event => { start = [event.clientX, event.clientY]; });
      canvas.addEventListener('pointerup', event => {
        if (!start || Math.hypot(event.clientX - start[0], event.clientY - start[1]) > 5) return;
        const bounds = canvas.getBoundingClientRect();
        let best;
        let distance = 18;
        const projected = new THREE.Vector3();
        for (const record of records) {
          projected.copy(record.center).project(this.camera);
          const x = bounds.left + (projected.x + 1) * bounds.width / 2;
          const y = bounds.top + (1 - projected.y) * bounds.height / 2;
          const candidate = Math.hypot(x - event.clientX, y - event.clientY);
          if (candidate < distance) {
            best = record.id;
            distance = candidate;
          }
        }
        if (best) onSelect(best);
      });
    }
    this.applyTheme();
    window.addEventListener('neuroos-theme', () => this.applyTheme());
    this.preset('front');
    this.resize();
  }

  applyTheme() {
    const colors = palette();
    this.lightTheme = colors.light;
    this.scene.background.set(colors.scene);
    this.grid.material.color.set(colors.grid);
    this.hemisphere.color.set(colors.light ? '#ffffff' : '#e4e9ff');
    this.hemisphere.groundColor.set(colors.light ? '#aab4c2' : '#b0bacb');
    this.hemisphere.intensity = colors.light ? 2.4 : 2.2;
    this.key.color.set(colors.light ? '#ffffff' : '#fff5e3');
    this.key.intensity = colors.light ? 0.95 : 1.0;
    if (this.paint) this.color(this.paint.families, this.paint.selected, this.paint.intensities, this.paint.difference);
    else this.requestRender();
  }

  resize() {
    const width = Math.max(1, this.container.clientWidth);
    const height = Math.max(1, this.container.clientHeight);
    if (width === this.width && height === this.height) return;
    this.width = width;
    this.height = height;
    this.renderer.setSize(this.width, this.height);
    this.lines.material.uniforms.viewport.value.set(width, height);
    this.camera.aspect = this.width / this.height;
    this.camera.updateProjectionMatrix();
    this.requestRender();
  }

  preset(name) {
    this.camera.position.fromArray(name === 'top' ? top : front);
    this.controls.target.set(0, 0, 0);
    this.controls.update();
    this.requestRender();
  }

  color(families, selected, intensities, difference = false) {
    this.paint = { families, selected, intensities, difference };
    for (const [slot, record] of this.records.entries()) {
      const visible = selected ? selected.has(record.id) : families.has(record.family);
      let color = record.color;
      const activity = intensities?.get(record.id);
      if (difference && Number.isFinite(activity)) {
        const target = activity >= 0 ? [1, 0.27, 0.18] : [0.2, 0.55, 1];
        const weight = Math.sqrt(Math.min(1, Math.abs(activity)));
        color = target.map(channel => 0.5 + (channel - 0.5) * weight);
      }
      const intensity = Number.isFinite(activity) ? 0.78 + Math.abs(activity) * 0.22 : 1;
      const gain = intensity * (this.lightTheme ? 0.69 : 1);
      this.palette.set(color.map(channel => Math.round(channel * gain * 255)), slot * 4);
      const opacity = visible ? 1 : record.family === 'ER' && !selected ? 0.08 : 0.05;
      this.palette[slot * 4 + 3] = this.meshGroup?.visible && this.meshes.has(record.id) ? 0 : Math.round(opacity * 255);
      for (const material of this.meshes.get(record.id) ?? []) {
        material.color.setRGB(...color.map(channel => channel * gain));
        material.emissive.copy(material.color);
        const firing = visible && Number.isFinite(activity) ? Math.min(1, Math.abs(activity)) : 0;
        material.emissiveIntensity = 0.10 + 0.90 * firing;
        material.opacity = opacity;
        material.depthWrite = visible;
      }
    }
    this.texture.needsUpdate = true;
    this.requestRender();
  }

  requestRender() {
    if (!this.visible || this.pending) return;
    this.pending = requestAnimationFrame(() => {
      this.pending = 0;
      if (!this.visible) return;
      this.renderer.render(this.scene, this.camera);
      const distance = this.camera.position.distanceTo(this.controls.target);
      const viewHeight = 2 * distance * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
      this.scaleLine.style.width = `${scaleMicrometers * this.bundle.norm.scale * this.height / viewHeight}px`;
      const up = new THREE.Vector3(0, 1, 0).applyQuaternion(this.camera.quaternion.clone().invert());
      const right = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion.clone().invert());
      this.orientation.textContent = Math.abs(up.y) > 0.3 ? `  ${up.y > 0 ? 'D' : 'V'}  \n${right.x > 0 ? 'L · R' : 'R · L'}\n  ${up.y > 0 ? 'V' : 'D'}  ` : 'L / R';
    });
  }

  async loadMeshes(base, manifest) {
    const [{ GLTFLoader }, { DRACOLoader }, { MeshoptDecoder }] = await Promise.all([
      import('../vendor/addons/loaders/GLTFLoader.js'),
      import('../vendor/addons/loaders/DRACOLoader.js'),
      import('../vendor/addons/libs/meshopt_decoder.module.js'),
    ]);
    const draco = new DRACOLoader().setDecoderPath(new URL('../vendor/addons/libs/draco/gltf/', import.meta.url).href);
    const loader = new GLTFLoader().setDRACOLoader(draco).setMeshoptDecoder(MeshoptDecoder);
    const group = new THREE.Group();
    const { center, scale } = this.bundle.norm;
    group.scale.setScalar(scale);
    group.position.fromArray(center.map(axis => -axis * scale));
    const records = new Set(this.records.map(({ id }) => id));
    const materialsById = new Map();
    const coarse = new Map();
    const somaGroup = new THREE.Group();
    somaGroup.scale.copy(group.scale);
    somaGroup.position.copy(group.position);
    const somaData = manifest.soma_regions
      ? await fetch(base + '/' + manifest.soma_regions).then(r => r.ok ? r.json() : null).catch(() => null)
      : null;
    const regions = somaData?.sha256 === manifest.sha256 ? somaData?.regions : null;
    const recordMap = new Map(this.records.map(record => [record.id, record]));
    const attach = (id, node) => {
      const material = new THREE.MeshStandardMaterial({ roughness: 0.5, metalness: 0, side: THREE.DoubleSide, transparent: true });
      // Subpixel triangles can produce undefined lighting derivatives on some GPUs.
      // Keep the neuron hue when the standard lighting calculation breaks down.
      material.onBeforeCompile = shader => {
        shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', `
          if (!(dot(outgoingLight, outgoingLight) >= 0.0)) outgoingLight = diffuseColor.rgb;
          outgoingLight = max(outgoingLight, 0.10 * diffuseColor.rgb);
          #include <opaque_fragment>
        `);
      };
      const region = regions?.[id];
      node.updateWorldMatrix(true, true);
      let found = false;
      node.traverse(child => {
        if (!child.isMesh) return;
        if (!child.geometry.attributes.normal) child.geometry.computeVertexNormals();
        child.material = material;
        if (region) {
          const geometry = child.geometry;
          const source = geometry.index;
          const center = new THREE.Vector3().fromArray(region.center);
          const point = new THREE.Vector3();
          const positions = geometry.attributes.position;
          const inside = new Uint8Array(positions.count);
          for (let i = 0; i < inside.length; i++) {
            point.fromBufferAttribute(positions, i).applyMatrix4(child.matrixWorld);
            inside[i] = point.distanceToSquared(center) <= (region.radius * 1.7) ** 2;
          }
          const indices = [];
          for (let i = 0; i < source.count; i += 3) {
            const a = source.getX(i), b = source.getX(i+1), c = source.getX(i+2);
            if (inside[a] || inside[b] || inside[c]) indices.push(a,b,c);
          }
          if (indices.length) {
            const patch = new THREE.BufferGeometry();
            patch.setAttribute('position', positions);
            patch.setAttribute('normal', geometry.attributes.normal);
            patch.setIndex(indices);
            const soma = new THREE.Mesh(patch, material);
            soma.applyMatrix4(child.matrixWorld);
            somaGroup.add(soma);
            recordMap.get(id).center.fromArray(this.bundle.norm.transform(region.center));
          }
        }
        found = true;
      });
      if (found) {
        materialsById.set(id, [material]);
        coarse.set(id, node);
      }
    };
    try {
      if (manifest.file) {
        if (manifest.coordinate_units !== 'micrometers' || !/^[\w.-]+\.glb$/i.test(manifest.file)) {
          throw new Error('Unsupported mesh bundle');
        }
        const response = await fetch(`${base}/${manifest.file}`);
        if (!response.ok) throw new Error('Mesh download failed');
        const bytes = await response.arrayBuffer();
        const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
        const sha256 = Array.from(digest, byte => byte.toString(16).padStart(2, '0')).join('');
        if (sha256 !== manifest.sha256) throw new Error('Mesh checksum mismatch');
        const { scene } = await loader.parseAsync(bytes, base + '/');
        scene.traverse(node => {
          if (records.has(node.name)) attach(node.name, node);
        });
        if (materialsById.size !== records.size) throw new Error('Incomplete neuron mesh mapping');
        group.add(scene);
      } else {
        const entries = manifest.meshes.filter(({ id, file }) => records.has(String(id)) && /^[\w.-]+\.glb$/i.test(file));
        await Promise.allSettled(entries.map(async ({ id, file }) => {
          const { scene } = await loader.loadAsync(`${base}/${file}`);
          attach(String(id), scene);
          group.add(scene);
        }));
      }
    } finally {
      if (!manifest.hd) draco.dispose();
    }
    if (!materialsById.size) return;
    this.meshes = materialsById;
    this.meshGroup = group;
    group.visible = false;
    this.scene.add(group, somaGroup);
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'scene-grid-toggle';
    toggle.style.right = '4rem';
    toggle.textContent = 'Surface';
    toggle.setAttribute('aria-pressed', 'false');
    const refresh = () => {
      somaGroup.visible = !group.visible;
      this.lines.visible = !group.visible || this.meshes.size !== records.size;
      toggle.setAttribute('aria-pressed', String(group.visible));
      if (this.paint) this.color(this.paint.families, this.paint.selected, this.paint.intensities, this.paint.difference);
      this.requestRender();
    };
    toggle.addEventListener('click', () => {
      group.visible = !group.visible;
      refresh();
    });
    const files = manifest.hd?.files;
    if (files) {
      const badge = document.createElement('span');
      badge.className = 'scene-label';
      badge.style.left = '.6rem';
      badge.style.right = 'auto';
      badge.setAttribute('role', 'status');
      badge.hidden = true;
      this.container.append(badge);
      const pending = new Set();
      const installed = new Set();
      const isVisible = record => this.paint?.selected
        ? this.paint.selected.has(record.id) : this.paint?.families.has(record.family);
      const fileForType = new Map();
      for (const [family, entry] of Object.entries(files)) {
        for (const id of entry.ids) fileForType.set(recordMap.get(id)?.family, family);
      }
      this.loadDetail = async type => {
        const family = fileForType.get(type);
        const entry = files[family];
        if (!entry || pending.has(family) || installed.has(family)) return;
        if (!this.records.some(record => record.family === type && isVisible(record))) return;
        pending.add(family);
        badge.textContent = 'HD loading…';
        badge.hidden = false;
        try {
          const scene = await familyScene(base, entry, loader);
          const expected = new Set(entry.ids);
          const matched = new Set();
          scene.traverse(child => {
            if (!child.isMesh) return;
            let parent = child;
            while (parent && !expected.has(parent.name)) parent = parent.parent;
            if (!parent || !coarse.has(parent.name)) throw Error('Unexpected HD mesh');
            if (!child.geometry.attributes.normal) child.geometry.computeVertexNormals();
            child.material = materialsById.get(parent.name)[0];
            matched.add(parent.name);
          });
          if (matched.size !== expected.size) throw Error('Incomplete HD family');
          group.add(scene);
          for (const id of matched) coarse.get(id).visible = false;
          installed.add(family);
          this.requestRender();
        } catch {
          // Leave overview surfaces in place. A later selection can retry.
        } finally {
          pending.delete(family);
          badge.hidden = pending.size === 0;
        }
      };
      const detailAtTarget = () => {
        if (this.camera.position.distanceTo(this.controls.target) >= front[2] * 0.7) return;
        let nearest;
        let distance = Infinity;
        for (const record of this.records) {
          if (!isVisible(record)) continue;
          const d = record.center.distanceToSquared(this.controls.target);
          if (d < distance) { nearest = record; distance = d; }
        }
        if (nearest) this.loadDetail(nearest.family);
      };
      this.controls.addEventListener('end', detailAtTarget);
      for (const family of this.earlyRequests) this.loadDetail(family);
      detailAtTarget();
    }
    this.earlyRequests.clear();
    this.container.append(toggle);
    refresh();
  }
}
