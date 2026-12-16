import { lightStage, glassRegion, activityHalo } from './stage.mjs';
import * as THREE from '../vendor/three.module.js';
import { OrbitControls } from '../vendor/OrbitControls.js';
import { familyOf } from './anatomy.mjs';
import { smoothNeuronGeometry, FrameBudget } from './surface-quality.mjs';
import { neuronTubes } from './tubes.mjs';
import { FAMILY_COLORS } from './data.mjs';
import { inspectDetailAlignment } from './ultra-alignment.mjs';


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
  const ordered = [...bundle.skeletons].sort(([a],[b]) =>
    familyOf(bundle.neuronsById.get(a)).localeCompare(familyOf(bundle.neuronsById.get(b))));
  for (const [id, skeleton] of ordered) {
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
    records.push({ id, family,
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
    this.activeNodes = new Map();
    this.somata = new Map();
    this.drawHalo = activityHalo();
    this.camera = new THREE.PerspectiveCamera(42, 1, 0.05, 32);
    this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    const placeholder = container.querySelector('.viewer-placeholder');
    container.replaceChildren(this.renderer.domElement);
    if (placeholder) container.append(placeholder);
    const canvas = this.renderer.domElement;
    canvas.setAttribute('aria-label', 'Interactive compass anatomy');

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.zoomToCursor = true;
    this.earlyRequests = new Set();
    this.loadDetail = id => this.earlyRequests.add(String(id));
    this.frameBudget = new FrameBudget();
    this.mobileQuality = matchMedia('(pointer: coarse), (max-width: 650px)').matches;
    this.highDetail = true;
    this.detailId = null;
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
    const full = document.createElement('button');
    full.type = 'button';
    full.className = 'stage-fullscreen';
    full.textContent = 'Fullscreen';
    full.hidden = !document.fullscreenEnabled;
    full.onclick = () => document.fullscreenElement === container
      ? document.exitFullscreen() : container.requestFullscreen();
    document.addEventListener('fullscreenchange', () => {
      full.textContent = document.fullscreenElement === container ? 'Exit fullscreen' : 'Fullscreen';
    });
    container.append(full);
    lightStage(this);
    this.glass = new THREE.Group();
    this.scene.add(this.glass);

    for (const { positions } of bundle.regions) this.glass.add(glassRegion(positions));

    const { geometry, records } = buildGeometry(bundle);
    this.records = records;
    this.meshes = new Map();
    this.renderMode = 'smooth';
    this.tubeGroup = new THREE.Group();
    this.tubeNodes = new Map();
    this.scene.add(this.tubeGroup);
    this.container.dataset.renderMode = 'smooth';
    this.smoothButton = document.createElement('button');
    this.smoothButton.type = 'button';
    this.smoothButton.className = 'scene-grid-toggle';
    this.smoothButton.style.right = '4rem';
    this.smoothButton.textContent = 'Smooth';
    this.smoothButton.setAttribute('aria-pressed','true');
    this.smoothButton.title = 'Illustrative skeleton tubes; default radius 0.35 µm where unknown';
    this.smoothButton.onclick = () => this.setRenderMode('smooth');
    container.append(this.smoothButton);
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
          neuronColor.a *= mix(1.,.52,smoothstep(1.,5.,-a.z));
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
      fragmentShader: `varying vec4 neuronColor; void main() { if (neuronColor.a < .001) discard; gl_FragColor = neuronColor; }`,
      transparent: true, depthWrite: true, side: THREE.DoubleSide, forceSinglePass: true,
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

    {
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
        if (!best) return;
        if (onSelect) onSelect(best);
        else {
          const record = this.records.find(item => item.id === best);
          this.color(new Set([record.family]), new Set([best]), this.paint?.intensities, this.paint?.difference);
          this.loadDetail(best);
        }
      });
    }
    this.hemisphere.color.set(0xe4e9ff);
    this.hemisphere.groundColor.set(0x677483);
    this.hemisphere.intensity = 1.15;
    this.key.intensity = 1.45;
    this.grid.material.color.set(0x394252);
    if (container.closest('.hero')) this.installHomeRotation(full);
    this.resize();
    this.preset('front');
  }

  installHomeRotation(fullscreen) {
    const preference = matchMedia('(prefers-reduced-motion: reduce)');
    const toolbar = document.createElement('div');
    toolbar.className = 'home-view-controls';
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toolbar.append(fullscreen, toggle);
    this.container.append(toolbar);

    let playing = !preference.matches;
    let interacting = false;
    this.controls.autoRotateSpeed = 0.75;
    const sync = () => {
      toggle.textContent = playing ? 'Pause rotation' : 'Play rotation';
      this.turntable = playing && !interacting && !document.hidden;
      this.controls.autoRotate = this.turntable && this.visible;
      this.requestRender();
    };
    toggle.onclick = () => { playing = !playing; sync(); };
    this.controls.addEventListener('start', () => { interacting = true; sync(); });
    this.controls.addEventListener('end', () => { interacting = false; sync(); });
    preference.addEventListener('change', () => { playing = !preference.matches; sync(); });
    document.addEventListener('visibilitychange', sync);
    sync();
  }

  resize() {
    const width = Math.max(1, this.container.clientWidth);
    const height = Math.max(1, this.container.clientHeight);
    if (width === this.width && height === this.height) return;
    const previousFit = this.fitDistance;
    this.width = width;
    this.height = height;
    this.renderer.setSize(this.width, this.height);
    this.lines.material.uniforms.viewport.value.set(width, height);
    this.camera.aspect = this.width / this.height;
    this.camera.updateProjectionMatrix();
    const [x,y,z] = this.bundle.norm.size;
    this.fitDistance = Math.max(x / this.camera.aspect, y) * 0.58 / Math.tan(this.camera.fov * Math.PI / 360) + z/2;
    if (previousFit) this.camera.position.sub(this.controls.target).multiplyScalar(this.fitDistance/previousFit).add(this.controls.target);
    this.ao?.setSize(Math.max(1, Math.round(width * 0.75)), Math.max(1, Math.round(height * 0.75)));
    this.requestRender();
  }

  preset(name) {
    this.camera.position.fromArray(name === 'top' ? top : front).normalize().multiplyScalar(this.fitDistance);
    this.controls.target.set(0, 0, 0);
    this.controls.update();
    this.requestRender();
  }

  setRenderMode(mode) {
    if (mode === 'surface' && !this.meshGroup) return;
    this.renderMode = mode;
    this.container.dataset.renderMode = mode;
    this.tubeGroup.visible = mode === 'smooth';
    if (this.meshGroup) this.meshGroup.visible = mode === 'surface';
    this.smoothButton.setAttribute('aria-pressed',String(mode==='smooth'));
    this.surfaceButton?.setAttribute('aria-pressed',String(mode==='surface'));
    if (mode === 'surface' && this.paint?.selected?.size === 1) this.loadDetail([...this.paint.selected][0]);
    this.updateUltraControls?.();
    if (this.paint) this.color(this.paint.families,this.paint.selected,this.paint.intensities,this.paint.difference);
    this.requestRender();
  }

  ensureTube(record) {
    if (this.tubeNodes.has(record.id)) return this.tubeNodes.get(record.id);
    const skeleton = this.bundle.skeletons.get(record.id);
    const geometry = neuronTubes(skeleton,this.bundle.norm,this.mobileQuality?5:6);
    if (!geometry) return null;
    const material = new THREE.MeshStandardMaterial({roughness:0.62,metalness:0,flatShading:false});
    const mesh = new THREE.Mesh(geometry,material);
    this.tubeGroup.add(mesh);
    this.tubeNodes.set(record.id,mesh);
    this.container.dataset.tubeCount = String(this.tubeNodes.size);
    return mesh;
  }

  color(families, selected, intensities, difference = false) {
    this.paint = { families, selected, intensities, difference };
    this.hasHalo = false;
    for (const [slot, record] of this.records.entries()) {
      const visible = selected ? selected.has(record.id) : families.has(record.family);
      const activity = intensities?.get(record.id);
      const firing = Number.isFinite(activity) ? Math.min(1, Math.abs(activity)) : 0;
      const tint = visible && this.renderMode === 'smooth'
        ? new THREE.Color().setRGB(...(FAMILY_COLORS[record.family] ?? FAMILY_COLORS.OTHER), THREE.SRGBColorSpace)
        : new THREE.Color(visible ? 0x7c83ff : 0x8aa0b8);
      if (difference) {
        tint.set(0x8aa0b8);
        if (firing) tint.lerp(new THREE.Color(activity > 0 ? 0xf36b70 : 0x739eff), Math.sqrt(firing));
      }
      else if (visible && firing && !difference) {
        const warm = new THREE.Color(0xffb547).lerp(new THREE.Color(0xfff3c4), firing);
        tint.lerp(warm, Math.sqrt(firing));
      }
      const smooth = this.renderMode === 'smooth';
      const tube = smooth && visible ? this.ensureTube(record) : this.tubeNodes.get(record.id);
      if (tube) {
        tube.visible = smooth && visible;
        tube.material.color.copy(tint);
        tube.material.emissive.copy(tint);
        tube.material.emissiveIntensity = 0.07 + (visible ? firing * 0.25 : 0);
      }
      const surface = visible && this.meshGroup?.visible && this.activeNodes.has(record.id);
      const node = this.activeNodes.get(record.id);
      if (node) {
        node.visible = visible;
        const glow = surface && firing > 0.05 && !difference;
        this.hasHalo ||= glow;
        node.traverse(child => {
          if (glow) child.layers.enable(1);
          else child.layers.disable(1);
        });
      }
      const soma = this.somata.get(record.id);
      if (soma) {
        soma.visible = visible;
        soma.material.color.copy(tint);
      }
      for (const material of this.meshes.get(record.id) ?? []) {
        material.color.copy(tint);
        material.emissive.copy(tint);
        material.emissiveIntensity = 0.12 + (visible ? firing * 0.65 : 0);
      }
      const alpha = surface || (smooth && visible && tube) ? 0 : visible ? 1 : record.family === 'ER' ? 0.04 : 0.15;
      const rgb = tint.convertLinearToSRGB();
      this.palette.set([rgb.r*255, rgb.g*255, rgb.b*255, Math.round(alpha*255)], slot*4);
    }
    this.texture.needsUpdate = true;
    this.requestRender();
  }

  requestRender() {
    if (!this.visible || this.pending) return;
    this.pending = requestAnimationFrame(now => {
      this.pending = 0;
      if (!this.visible) return;
      const rotate = Boolean(this.turntable) && !document.hidden;
      this.controls.autoRotate = rotate;
      if (rotate) this.controls.update(Math.min((now - (this.lastFrame ?? now))/1000, 0.1));
      const interval = this.lastFrame == null ? 0 : now - this.lastFrame;
      this.lastFrame = now;
      if (this.mobileQuality && this.ao && this.frameBudget.add(interval)) {
        this.ao.dispose();
        this.ao = null;
        this.container.dataset.ao = 'disabled-low-fps';
      }
      this.renderer.render(this.scene, this.camera);
      if (this.ao && (this.meshGroup?.visible || this.tubeGroup.visible)) {
        const lineVisibility = this.lines.visible, glassVisibility = this.glass.visible, gridVisibility = this.grid.visible;
        this.lines.visible = this.glass.visible = this.grid.visible = false;
        try { this.ao.render(this.renderer); }
        finally { this.lines.visible = lineVisibility; this.glass.visible = glassVisibility; this.grid.visible = gridVisibility; }
      }
      if (this.hasHalo) this.drawHalo(this);
      if (!this.container.dataset.firstFrame) {
        this.container.dataset.firstFrame = 'true';
        this.container.querySelector('.viewer-placeholder')?.remove();
      }
      if (rotate) this.requestRender();
      const distance = this.camera.position.distanceTo(this.controls.target);
      const viewHeight = 2 * distance * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
      this.scaleLine.style.width = `${scaleMicrometers * this.bundle.norm.scale * this.height / viewHeight}px`;
      const up = new THREE.Vector3(0, 1, 0).applyQuaternion(this.camera.quaternion.clone().invert());
      const right = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion.clone().invert());
      this.orientation.textContent = Math.abs(up.y) > 0.3 ? `  ${up.y > 0 ? 'D' : 'V'}  \n${right.x > 0 ? 'L · R' : 'R · L'}\n  ${up.y > 0 ? 'V' : 'D'}  ` : 'L / R';
    });
  }


  installUltra(loader, group, coarse, materials, records, hdBase, hdFiles = {}) {
    const base = this.ultraBase;
    const cache = new Map();
    const nodes = new Map();
    const hdForId = new Map();
    for (const entry of Object.values(hdFiles)) {
      for (const id of entry.ids) hdForId.set(String(id), entry);
    }
    let overview = null, overviewPromise = null, smooth = false, wanted = null, active = null;
    let generation = 0, overviewGeneration = 0;
    const status = document.createElement('span');
    status.className = 'ultra-status';
    status.setAttribute('role','status');
    this.container.append(status);
    const tools = document.createElement('div');
    tools.className = 'ultra-tools';
    const reveal = document.createElement('button');
    reveal.type='button'; reveal.textContent='Surface options';
    reveal.setAttribute('aria-expanded','false');
    const toggle = document.createElement('button');
    toggle.type='button'; toggle.textContent='Smooth surfaces (29 MiB)';
    toggle.setAttribute('aria-pressed','false');
    tools.append(reveal,toggle); this.container.append(tools);
    let expanded = false;
    const repaint = () => {
      if(this.paint) this.color(this.paint.families,this.paint.selected,this.paint.intensities,this.paint.difference);
      this.requestRender();
    };
    const controls = this.container.querySelector('.home-view-controls, .stage-fullscreen');
    this.updateUltraControls = () => {
      tools.hidden = this.renderMode !== 'surface';
      status.hidden = this.renderMode !== 'surface';
      // Share the wrapping controls row below the badge in Surface mode.
      const parent = tools.hidden ? this.container : tools;
      if (controls && controls.parentElement !== parent) parent.prepend(controls);
      reveal.hidden = !this.mobileQuality;
      toggle.hidden = this.mobileQuality && !expanded;
    };
    reveal.onclick=()=>{expanded=!expanded;reveal.setAttribute('aria-expanded',String(expanded));this.updateUltraControls();};
    const decode = async url => {
      const response=await fetch(url);
      if(!response.ok) throw Error('Mesh download failed');
      return (await loader.parseAsync(await response.arrayBuffer(),base+'/')).scene;
    };
    const prepare = (node,id) => {
      let count=0;
      node.traverse(child=>{
        if(!child.isMesh) return;
        if(!child.geometry.attributes.normal) child.geometry.computeVertexNormals();
        child.material=materials.get(id)[0];
        count++;
      });
      if(!count) throw Error('Missing mesh geometry');
      node.visible=false;
      return node;
    };
    const reconcile = () => {
      for(const [id,coarseNode] of coarse) {
        const next = id===active && nodes.has(id) ? nodes.get(id) : smooth && overview?.has(id) ? overview.get(id) : coarseNode;
        const previous=this.activeNodes.get(id);
        if(previous && previous!==next) previous.visible=false;
        this.activeNodes.set(id,next);
      }
      delete this.container.dataset.ultraNeuron;
      delete this.container.dataset.hdNeuron;
      const detail=active ? nodes.get(active) : null;
      if(detail?.userData.detailTier==='ultra') this.container.dataset.ultraNeuron=active;
      if(detail?.userData.detailTier==='hd') this.container.dataset.hdNeuron=active;
      this.container.dataset.smoothSurfaces=String(smooth);
      repaint();
    };
    // Do not repair suspect anatomy by stretching it to fit a reference box.
    // The independently packaged legacy HD family mesh is the safe fallback.
    const validate = (node,id) => {
      const result=inspectDetailAlignment(node,coarse.get(id));
      if(!result.accepted) {
        const error=new Error('Detail geometry failed alignment/edge check');
        error.overlap=result.overlap;
        error.edgeRatio=result.edgeRatio;
        throw error;
      }
      return result;
    };
    const loadCandidate = async id => {
      let ultra, rejected;
      try {
        ultra=prepare(await decode(base+'/ultra/'+id+'.glb'),id);
        group.add(ultra);
        const result=validate(ultra,id);
        ultra.userData={...ultra.userData,detailTier:'ultra',alignment:result};
        nodes.set(id,ultra);
        return ultra;
      } catch(error) {
        rejected=error;
        if(ultra) {
          group.remove(ultra);
          // This single-neuron download owns its geometry. Shared HD buffers
          // and the shared activity material must never be disposed here.
          ultra.traverse(child=>{if(child.isMesh) child.geometry.dispose();});
        }
      }
      const entry=hdForId.get(id);
      if(!entry) throw rejected;
      let wrapper;
      try {
        const family=await familyScene(hdBase,entry,loader);
        const matches=[];
        family.traverse(node=>{if(node.name===id) matches.push(node);});
        if(matches.length!==1) throw Error('Missing or ambiguous HD neuron ID');
        // Keep the HD GLB's genuine quantization and ancestor transforms.
        family.updateWorldMatrix(true,true);
        const original=matches[0];
        const node=original.clone(true);
        original.matrixWorld.decompose(node.position,node.quaternion,node.scale);
        node.updateMatrix();
        wrapper=new THREE.Group();
        wrapper.add(node);
        prepare(wrapper,id);
        group.add(wrapper);
        const result=validate(wrapper,id);
        wrapper.userData={...wrapper.userData,detailTier:'hd',alignment:result,
          rejectedOverlap:rejected.overlap,rejectedEdgeRatio:rejected.edgeRatio};
        nodes.set(id,wrapper);
        return wrapper;
      } catch(error) {
        if(wrapper) group.remove(wrapper);
        console.warn('HD fallback rejected',id,error.message);
        // Keep the original error so the failed ultra alignment remains visible.
        throw rejected;
      }
    };
    this.loadDetail=async rawId=>{
      const id=String(rawId);
      if(!/^\d+$/.test(id)||!coarse.has(id)) return;
      wanted=id;
      if(this.renderMode!=='surface') return;
      const ticket=++generation;
      if(active!==id){active=null;reconcile();}
      for(const key of ['ultraError','ultraOverlap','detailOverlap','detailEdgeRatio','detailTier'])
        delete this.container.dataset[key];
      status.textContent='Loading detail mesh…';
      try {
        if(!cache.has(id)) cache.set(id,loadCandidate(id).catch(error=>{cache.delete(id);throw error;}));
        const node=await cache.get(id);
        if(ticket!==generation||wanted!==id||this.renderMode!=='surface') return;
        const {detailTier,alignment,rejectedOverlap}=node.userData;
        active=id; reconcile();
        this.container.dataset.detailTier=detailTier;
        this.container.dataset.detailOverlap=String(alignment.overlap);
        this.container.dataset.detailEdgeRatio=String(alignment.edgeRatio);
        if(detailTier==='ultra') {
          this.container.dataset.ultraOverlap=String(alignment.overlap);
          status.textContent='Ultra detail · '+id;
          status.removeAttribute('title');
        } else {
          this.container.dataset.ultraError=id;
          if(Number.isFinite(rejectedOverlap)) this.container.dataset.ultraOverlap=String(rejectedOverlap);
          status.textContent='HD detail · '+id+' (ultra rejected)';
          status.title='Original ultra mesh failed validation or was unavailable. Showing the independently packaged, alignment-checked HD mesh.';
        }
      } catch (error) {
        if(ticket===generation && wanted===id) {
          this.container.dataset.ultraError=id;
          if (Number.isFinite(error.overlap)) this.container.dataset.ultraOverlap=String(error.overlap);
          status.textContent='Detail unavailable · overview retained';
          status.title='Ultra and HD detail could not be validated. The overview was retained.';
          console.warn('Detail mesh rejected',id,error.message);
        }
      }
    };
    toggle.onclick=async()=>{
      const ticket=++overviewGeneration;
      if(smooth||toggle.getAttribute('aria-pressed')==='true'){
        smooth=false;toggle.setAttribute('aria-pressed','false');reconcile();return;
      }
      toggle.setAttribute('aria-pressed','true');
      status.textContent='Loading smooth overview (29 MiB)…';
      try {
        if(!overviewPromise) overviewPromise=decode(base+'/overview_smooth.glb').then(scene=>{
          const matched=new Map();
          scene.traverse(child=>{
            if(!child.isMesh) return;
            let parent=child;
            while(parent&&!coarse.has(parent.name)) parent=parent.parent;
            if(!parent) throw Error('Unmapped overview neuron');
            matched.set(parent.name,parent);
          });
          if(matched.size!==coarse.size) throw Error('Incomplete smooth overview');
          // This bundle was generated with the same ultra processing pipeline.
          // Validate every named surface before allowing it to replace the overview.
          group.add(scene);
          try {
            for(const [id,node] of matched) {
              validate(node,id);
              prepare(node,id);
            }
          } catch(error) {
            group.remove(scene);
            throw error;
          }
          overview=matched;
        }).catch(error=>{overviewPromise=null;throw error;});
        await overviewPromise;
        if(ticket!==overviewGeneration) return;
        smooth=true;reconcile();status.textContent='Smooth overview loaded';
      } catch {
        if(ticket===overviewGeneration){toggle.setAttribute('aria-pressed','false');status.textContent='Smooth overview unavailable · original retained';}
      }
    };
    const detailAtTarget=()=>{
      if(this.renderMode!=='surface'||this.camera.position.distanceTo(this.controls.target)>=this.fitDistance*.7) return;
      let nearest=null,distance=Infinity;
      for(const record of this.records){
        const visible=this.paint?.selected?this.paint.selected.has(record.id):this.paint?.families.has(record.family);
        if(!visible) continue;
        const d=record.center.distanceToSquared(this.controls.target);
        if(d<distance){nearest=record;distance=d;}
      }
      if(nearest) this.loadDetail(nearest.id);
    };
    this.controls.addEventListener('end',detailAtTarget);
    this.updateUltraControls();
    for(const id of this.earlyRequests) this.loadDetail(id);
  }

  async loadMeshes(base, manifest) {
    const [{ GLTFLoader }, { DRACOLoader }, { MeshoptDecoder }] = await Promise.all([
      import('../vendor/addons/loaders/GLTFLoader.js'),
      import('../vendor/addons/loaders/DRACOLoader.js'),
      import('../vendor/addons/libs/meshopt_decoder.module.js'),
    ]);
    await MeshoptDecoder.ready;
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
    const sphere = new THREE.SphereGeometry(1, 24, 16);
    const attach = (id, node) => {
      const material = new THREE.MeshStandardMaterial({ roughness: 0.52, metalness: 0, flatShading: false, side: THREE.DoubleSide });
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
        child.geometry = smoothNeuronGeometry(child.geometry);
        child.material = material;
        if (region && !this.somata.has(id)) {
          const soma = new THREE.Mesh(sphere, new THREE.MeshStandardMaterial({roughness: 0.7,flatShading:false}));
          soma.position.fromArray(region.center);
          soma.scale.setScalar(region.radius);
          somaGroup.add(soma);
          this.somata.set(id,soma);
          recordMap.get(id).center.fromArray(this.bundle.norm.transform(region.center));
        }
        found = true;
      });
      if (found) {
        materialsById.set(id, [material]);
        coarse.set(id, node);
        this.activeNodes.set(id,node);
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
      if (!manifest.hd || this.ultraManifest) draco.dispose();
    }
    if (!materialsById.size) return;
    this.meshes = materialsById;
    this.meshGroup = group;
    group.visible = this.renderMode === 'surface';
    this.scene.add(group, somaGroup);
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'scene-grid-toggle';
    toggle.style.right = '9rem';
    toggle.textContent = 'Surface';
    toggle.setAttribute('aria-pressed', 'false');
    const refresh = () => {
      this.lines.visible = true;
      toggle.setAttribute('aria-pressed', String(group.visible));
      if (this.paint) this.color(this.paint.families, this.paint.selected, this.paint.intensities, this.paint.difference);
      this.requestRender();
    };
    this.surfaceButton = toggle;
    toggle.addEventListener('click', () => this.setRenderMode('surface'));
    const files = this.ultraManifest ? null : manifest.hd?.files;
    if (files) {
      const badge = document.createElement('span');
      badge.className = 'scene-label';
      badge.style.left = '.6rem';
      badge.style.right = 'auto';
      badge.setAttribute('role', 'status');
      badge.hidden = true;
      this.container.append(badge);
      const pending = new Map();
      const available = new Map();
      const fileForId = new Map();
      for (const [family, entry] of Object.entries(files)) {
        for (const id of entry.ids) fileForId.set(String(id), family);
      }
      const detail = document.createElement('button');
      detail.type = 'button';
      detail.className = 'scene-grid-toggle';
      detail.style.right = 'auto';
      detail.style.left = '.6rem';
      detail.style.bottom = '2rem';
      detail.textContent = 'High detail';
      detail.setAttribute('aria-pressed', 'true');
      this.container.append(detail);
      let wanted = null;
      let active = null;
      const repaint = () => {
        if (this.paint) this.color(this.paint.families, this.paint.selected, this.paint.intensities, this.paint.difference);
        this.requestRender();
      };
      const restoreOverview = () => {
        if (active !== null) {
          available.get(active).visible = false;
          this.activeNodes.set(active, coarse.get(active));
          active = null;
        }
        delete this.container.dataset.hdNeuron;
        repaint();
      };
      const activate = id => {
        if (!this.highDetail || wanted !== id || !available.has(id)) return;
        restoreOverview();
        coarse.get(id).visible = false;
        this.activeNodes.set(id, available.get(id));
        active = id;
        this.container.dataset.hdNeuron = id;
        repaint();
      };
      this.loadDetail = async rawId => {
        const id = String(rawId);
        const family = fileForId.get(id);
        if (!family) return;
        wanted = id;
        if (!this.highDetail || this.renderMode !== 'surface') return;
        if (active !== id) restoreOverview();
        if (available.has(id)) {
          available.get(id).traverse(child => { if (child.isMesh) child.geometry = smoothNeuronGeometry(child.geometry); });
          activate(id); return;
        }
        if (!pending.has(family)) {
          const entry = files[family];
          badge.textContent = 'HD loading…';
          badge.hidden = false;
          pending.set(family, (async () => {
            const scene = await familyScene(base, entry, loader);
            const expected = new Set(entry.ids.map(String));
            const matched = new Map();
            scene.traverse(child => {
              if (!child.isMesh) return;
              let parent = child;
              while (parent && !expected.has(parent.name)) parent = parent.parent;
              if (!parent || !coarse.has(parent.name)) throw Error('Unexpected HD mesh');
              child.material = materialsById.get(parent.name)[0];
              matched.set(parent.name,parent);
            });
            if (matched.size !== expected.size) throw Error('Incomplete HD family');
            // Keep downloaded family surfaces hidden until individually selected.
            for (const [id,node] of matched) { node.visible = false; available.set(id,node); }
            group.add(scene);
          })().finally(() => {
            pending.delete(family);
            badge.hidden = pending.size === 0;
          }));
        }
        try {
          await pending.get(family);
          if (wanted === id && this.highDetail) {
            available.get(id).traverse(child => {
              if (child.isMesh) child.geometry = smoothNeuronGeometry(child.geometry);
            });
            activate(id);
          }
        } catch {
          // A failed asset request must not replace the overview.
          if (wanted === id) { badge.textContent = 'HD unavailable'; badge.hidden = false; }
        }
      };
      detail.addEventListener('click', () => {
        this.highDetail = !this.highDetail;
        detail.setAttribute('aria-pressed', String(this.highDetail));
        if (!this.highDetail) restoreOverview();
        else if (wanted !== null) this.loadDetail(wanted);
      });
      const detailAtTarget = () => {
        if (this.camera.position.distanceTo(this.controls.target) >= this.fitDistance * 0.7) return;
        let nearest, distance = Infinity;
        for (const record of this.records) {
          const visible = this.paint?.selected ? this.paint.selected.has(record.id) : this.paint?.families.has(record.family);
          if (!visible) continue;
          const d = record.center.distanceToSquared(this.controls.target);
          if (d < distance) { nearest = record; distance = d; }
        }
        if (nearest) this.loadDetail(nearest.id);
      };
      this.controls.addEventListener('end', detailAtTarget);
      for (const id of this.earlyRequests) this.loadDetail(id);
    }
    if (this.ultraManifest) this.installUltra(loader, group, coarse, materialsById, recordMap, base, manifest.hd?.files);
    this.container.dataset.meshReady = 'true';
    this.earlyRequests.clear();
    this.container.append(toggle);
    refresh();
  }
}
