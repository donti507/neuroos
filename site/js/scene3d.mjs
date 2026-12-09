import { palette } from './theme-palette.mjs';
import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { familyOf } from './anatomy.mjs';
import { FAMILY_COLORS } from './data.mjs';

const geometryCache = new WeakMap();
const front = [0, 0, 3.4];
const top = [0, 3.4, 0.001];
const scaleMicrometers = 50;

function buildGeometry(bundle) {
  if (geometryCache.has(bundle)) return geometryCache.get(bundle);
  let vertices = 0;
  let indices = 0;
  for (const skeleton of bundle.skeletons.values()) {
    vertices += skeleton.vertices.length / 3;
    indices += skeleton.edges.length;
  }
  const position = new Float32Array(vertices * 3);
  const slot = new Float32Array(vertices);
  const index = new Uint32Array(indices);
  const records = [];
  let vertex = 0;
  let edge = 0;
  const { center, scale } = bundle.norm;
  for (const [id, skeleton] of bundle.skeletons) {
    const start = vertex;
    for (let i = 0; i < skeleton.vertices.length; i += 3) {
      for (let axis = 0; axis < 3; axis++) {
        position[vertex * 3 + axis] = (skeleton.vertices[i + axis] - center[axis]) * scale;
      }
      slot[vertex++] = records.length;
    }
    for (const endpoint of skeleton.edges) index[edge++] = start + endpoint;
    records.push({
      id, family: familyOf(bundle.neuronsById.get(id)),
      center: new THREE.Vector3().fromArray(position, start * 3),
    });
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('slot', new THREE.BufferAttribute(slot, 1));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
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
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    container.replaceChildren(this.renderer.domElement);
    const canvas = this.renderer.domElement;
    canvas.setAttribute('aria-label', 'Interactive compass anatomy');

    this.controls = new OrbitControls(this.camera, canvas);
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
      uniforms: { palette: { value: this.texture }, paletteSize: { value: records.length } },
      vertexShader: `
        attribute float slot;
        varying vec4 lineColor;
        uniform sampler2D palette;
        uniform float paletteSize;
        void main() {
          lineColor = texture2D(palette, vec2((slot + 0.5) / paletteSize, 0.5));
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: `
        varying vec4 lineColor;
        void main() { gl_FragColor = lineColor; }`,
      transparent: true,
      depthWrite: false,
    });
    this.lines = new THREE.LineSegments(geometry, material);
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
      let color = FAMILY_COLORS[record.family] ?? FAMILY_COLORS.OTHER;
      const activity = intensities?.get(record.id);
      if (difference && Number.isFinite(activity)) {
        const target = activity >= 0 ? [1, 0.27, 0.18] : [0.2, 0.55, 1];
        const weight = Math.sqrt(Math.min(1, Math.abs(activity)));
        color = target.map(channel => 0.5 + (channel - 0.5) * weight);
      }
      const intensity = Number.isFinite(activity) ? 0.78 + Math.abs(activity) * 0.22 : 1;
      const gain = intensity * (this.lightTheme ? 0.69 : 1);
      this.palette.set(color.map(channel => Math.round(channel * gain * 255)), slot * 4);
      this.palette[slot * 4 + 3] = this.meshGroup?.visible && this.meshes.has(record.id) ? 0 : visible ? 255 : 13;
      for (const material of this.meshes.get(record.id) ?? []) {
        material.color.setRGB(...color.map(channel => channel * gain));
        material.emissive.copy(material.color);
        const firing = visible && Number.isFinite(activity) ? Math.min(1, Math.abs(activity)) : 0;
        material.emissiveIntensity = 0.10 + 0.90 * firing;
        material.opacity = visible ? 1 : 0.05;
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
    function attach(id, node) {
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
      let found = false;
      node.traverse(child => {
        if (!child.isMesh) return;
        child.geometry.computeVertexNormals();
        child.material = material;
        found = true;
      });
      if (found) materialsById.set(id, [material]);
    }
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
      draco.dispose();
    }
    if (!materialsById.size) return;
    this.meshes = materialsById;
    this.meshGroup = group;
    this.scene.add(group);
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'scene-grid-toggle';
    toggle.style.right = '4rem';
    toggle.textContent = 'Lines';
    toggle.setAttribute('aria-pressed', 'false');
    const refresh = () => {
      this.lines.visible = !group.visible || this.meshes.size !== records.size;
      toggle.setAttribute('aria-pressed', String(!group.visible));
      if (this.paint) this.color(this.paint.families, this.paint.selected, this.paint.intensities, this.paint.difference);
      this.requestRender();
    };
    toggle.addEventListener('click', () => {
      group.visible = !group.visible;
      refresh();
    });
    this.container.append(toggle);
    refresh();
  }
}
