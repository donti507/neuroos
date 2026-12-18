import * as THREE from '../vendor/three.module.min.js';

// Rendering-only geometry. Use exact coincident coordinates as shared vertices
// for normal accumulation; retain the original triangle positions verbatim.
const cache = new WeakMap();
export function smoothNeuronGeometry(source, crease = Math.PI / 3) {
  if (cache.has(source)) return cache.get(source);
  const out = source.index ? source.toNonIndexed() : source.clone();
  const pos = out.getAttribute('position');
  if (pos.count % 3) throw new Error('Expected triangle geometry');
  const shared = new Map(), ids = new Uint32Array(pos.count);
  const normals = [], faces = [];
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  for (let i=0; i<pos.count; i++) {
    const key = [pos.getX(i),pos.getY(i),pos.getZ(i)].join(',');
    if (!shared.has(key)) { shared.set(key, normals.length); normals.push([]); }
    ids[i] = shared.get(key);
  }
  for (let i=0; i<pos.count; i+=3) {
    a.fromBufferAttribute(pos,i); b.fromBufferAttribute(pos,i+1); c.fromBufferAttribute(pos,i+2);
    const n = new THREE.Vector3().subVectors(b,a).cross(c.sub(a)).normalize();
    faces.push(n);
    for(let k=0;k<3;k++) normals[ids[i+k]].push(n);
  }
  const result = new Float32Array(pos.count*3), sum = new THREE.Vector3();
  const threshold = Math.cos(crease);
  for(let i=0;i<pos.count;i++) {
    const face = faces[Math.floor(i/3)];
    sum.set(0,0,0);
    for(const n of normals[ids[i]]) if(face.dot(n)>=threshold-1e-8) sum.add(n);
    if(sum.lengthSq()===0) sum.copy(face);
    sum.normalize().toArray(result,i*3);
  }
  out.setAttribute('normal',new THREE.BufferAttribute(result,3));
  cache.set(source,out); cache.set(out,out);
  return out;
}

// Ignore isolated renders and idle gaps; disable expensive AO after a sustained
// sequence of active animation frames below 30 FPS, not after a single stall.
export class FrameBudget {
  constructor() { this.samples=[]; }
  add(ms) {
    if (!(ms>0) || ms>250) { this.samples=[]; return false; }
    this.samples.push(ms);
    if(this.samples.length>12) this.samples.shift();
    return this.samples.length===12 && this.samples.reduce((a,b)=>a+b,0)/12 > 1000/30;
  }
}
