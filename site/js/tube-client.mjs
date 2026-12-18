import * as THREE from '../vendor/three.module.min.js';

let worker, sequence = 0;
const jobs = new Map();
const cache = new WeakMap();

function startWorker() {
  const thread = new Worker(new URL('./tube-worker.mjs',import.meta.url),{type:'module'});
  thread.onmessage = ({data}) => {
    const resolve = jobs.get(data.key);
    jobs.delete(data.key);
    if (data.error) console.warn(data.error);
    if (!data.position) return resolve(null);
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position',new THREE.BufferAttribute(data.position,3));
    geometry.setAttribute('normal',new THREE.BufferAttribute(data.normal,3));
    geometry.setIndex(new THREE.BufferAttribute(data.index,1));
    geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3().fromArray(data.center),data.radius);
    resolve(geometry);
  };
  thread.onerror = () => {
    for (const resolve of jobs.values()) resolve(null);
    jobs.clear();
    thread.terminate();
    worker = null;
  };
  return thread;
}

// Comparison panels share immutable geometry, including work still in flight.
export function requestTube(skeleton,{center,scale},segments) {
  if (!cache.has(skeleton)) cache.set(skeleton,new Map());
  const levels = cache.get(skeleton);
  if (!levels.has(segments)) levels.set(segments,new Promise(resolve => {
    worker ??= startWorker();
    const key = ++sequence;
    // Raw CTSK views may share a whole dataset buffer. Copy only this neuron.
    const vertices = skeleton.vertices.slice(), edges = skeleton.edges.slice();
    worker.postMessage({key,skeleton:{...skeleton,vertices,edges},center,scale,segments},
      [vertices.buffer,edges.buffer]);
    jobs.set(key,resolve);
  }));
  return levels.get(segments);
}
