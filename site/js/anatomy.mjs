/**
 * CTSK0001 binary skeleton bundle decoder, validator, and anatomy matcher.
 * Reused from ConnectomeTwin (web/js/anatomy.mjs), generalized for mcns-model.ctsk.
 */

export const FAMILIES = ['EPG', 'PEN_a', 'PEN_b', 'PEG', 'Delta7', 'ER'];

export function familyOf(neuron) {
  const type = String(neuron?.family || neuron?.type || '');
  if (/^EPGt?/.test(type)) return 'EPG';
  if (/^PEN_a/.test(type)) return 'PEN_a';
  if (/^PEN_b/.test(type)) return 'PEN_b';
  if (/^PEN/.test(type)) return 'PEN_a';
  if (/^PEG/.test(type)) return 'PEG';
  if (/^Delta7/.test(type)) return 'Delta7';
  if (/^ER/.test(type)) return 'ER';
  return 'OTHER';
}

export const vertexCount = (value) => (value.packed ? value.vertices.length / 3 : value.vertices.length);
export const edgeCount = (value) => (value.packed ? value.edges.length / 2 : value.edges.length);
export const vertexAt = (value, index) => (value.packed ? value.vertices.subarray(index * 3, index * 3 + 3) : value.vertices[index]);
export const edgeAt = (value, index) => (value.packed ? value.edges.subarray(index * 2, index * 2 + 2) : value.edges[index]);

export function validateSkeleton(value, expectedId) {
  if (value.id !== expectedId) throw new Error('Anatomy ID does not match the circuit neuron');
  if (value.packed) {
    if (
      !(value.vertices instanceof Float32Array) ||
      value.vertices.length % 3 ||
      !value.vertices.length ||
      !(value.edges instanceof Uint32Array) ||
      value.edges.length % 2
    ) {
      throw new Error('Invalid packed skeleton geometry');
    }
    for (const coordinate of value.vertices) {
      if (!Number.isFinite(coordinate)) throw new Error('Invalid anatomical coordinate');
    }
    for (let k = 0; k < value.edges.length; k += 2) {
      if (
        value.edges[k] >= vertexCount(value) ||
        value.edges[k + 1] >= vertexCount(value) ||
        value.edges[k] === value.edges[k + 1]
      ) {
        throw new Error('Invalid anatomical edge');
      }
    }
  } else {
    if (!Array.isArray(value.vertices) || !value.vertices.length || !Array.isArray(value.edges)) {
      throw new Error('Missing skeleton geometry');
    }
    if (value.vertices.some((p) => !Array.isArray(p) || p.length !== 3 || p.some((v) => !Number.isFinite(v)))) {
      throw new Error('Invalid anatomical coordinate');
    }
    if (
      value.edges.some(
        (edge) =>
          !Array.isArray(edge) ||
          edge.length !== 2 ||
          edge.some((v) => !Number.isInteger(v) || v < 0 || v >= value.vertices.length) ||
          edge[0] === edge[1]
      )
    ) {
      throw new Error('Invalid anatomical edge');
    }
  }
  return value;
}

export function decodeSkeletonBundle(buffer, entries) {
  if (!(buffer instanceof ArrayBuffer) || buffer.byteLength < 8 || new TextDecoder().decode(new Uint8Array(buffer, 0, 8)) !== 'CTSK0001') {
    throw new Error('Invalid anatomical bundle header');
  }
  if (new Uint8Array(new Uint32Array([1]).buffer)[0] !== 1) throw new Error('Unsupported byte order');
  const view = new DataView(buffer);
  const result = new Map();
  const ranges = [];
  for (const item of entries) {
    if (
      !Number.isSafeInteger(item.offset) ||
      item.offset < 8 ||
      item.offset % 4 ||
      !Number.isSafeInteger(item.bytes) ||
      item.bytes < 8 ||
      item.offset + item.bytes > buffer.byteLength
    ) {
      throw new Error('Invalid anatomical bundle range');
    }
    const n = view.getUint32(item.offset, true);
    const m = view.getUint32(item.offset + 4, true);
    if (!n || n !== item.vertices || m !== item.edges || 8 + n * 12 + m * 8 !== item.bytes || result.has(item.id)) {
      throw new Error('Anatomical bundle counts do not match the manifest');
    }
    const value = {
      id: item.id,
      packed: true,
      vertices: new Float32Array(buffer, item.offset + 8, n * 3),
      edges: new Uint32Array(buffer, item.offset + 8 + n * 12, m * 2),
    };
    result.set(item.id, validateSkeleton(value, item.id));
    ranges.push([item.offset, item.offset + item.bytes]);
  }
  ranges.sort((a, b) => a[0] - b[0]);
  for (let i = 1; i < ranges.length; i++) {
    if (ranges[i][0] < ranges[i - 1][1]) throw new Error('Overlapping anatomical bundle ranges');
  }
  return result;
}

/** Match by exact string IDs; accepts flywire-783(-overview).ctsk and mcns-model.ctsk. */
export function matchAnatomy(manifest, neurons) {
  const ids = new Set(neurons.map((n) => String(n.id ?? n)));
  return (manifest.neurons || [])
    .filter((item) => ids.has(String(item.id)))
    .map((item) => {
      const packed =
        manifest.bundle?.format === 'ct-skeletons-v1' &&
        /^(?:flywire-783(?:-overview)?|mcns-model)\.ctsk$/.test(manifest.bundle.file) &&
        Number.isSafeInteger(item.offset) &&
        Number.isSafeInteger(item.bytes);
      if (!/^\d+$/.test(item.id) || (!packed && item.file !== `${item.id}.json`)) {
        throw new Error('Unsafe anatomy file in manifest');
      }
      return item;
    });
}

export function normalizeSkeletons(skeletons) {
  const minimum = [Infinity, Infinity, Infinity];
  const maximum = [-Infinity, -Infinity, -Infinity];
  for (const s of skeletons) {
    for (let i = 0; i < vertexCount(s); i++) {
      const p = vertexAt(s, i);
      for (let k = 0; k < 3; k++) {
        minimum[k] = Math.min(minimum[k], p[k]);
        maximum[k] = Math.max(maximum[k], p[k]);
      }
    }
  }
  if (!Number.isFinite(minimum[0])) throw new Error('No anatomical coordinates available');
  const center = minimum.map((v, k) => (v + maximum[k]) / 2);
  const scale = 2.4 / Math.max(1e-6, ...maximum.map((v, k) => v - minimum[k]));
  return {
    center,
    scale,
    size: maximum.map((v, k) => (v - minimum[k]) * scale),
    transform: (p) => [
      (p[0] - center[0]) * scale,
      (p[1] - center[1]) * scale,
      (p[2] - center[2]) * scale,
    ],
  };
}

/** Minimal Wavefront OBJ parser returning { positions: Float32Array, indices: Uint32Array } for triangles. */
export function parseObjMesh(text, transform) {
  const rawVerts = [];
  const positions = [];
  for (const line of text.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    if (trimmed.startsWith('v ')) {
      const parts = trimmed.split(/\s+/);
      const p = [parseFloat(parts[1]), parseFloat(parts[2]), parseFloat(parts[3])];
      rawVerts.push(transform ? transform(p) : p);
    } else if (trimmed.startsWith('f ')) {
      const parts = trimmed.split(/\s+/).slice(1);
      const idx = parts.map((tok) => {
        const i = parseInt(tok.split('/')[0], 10);
        return i < 0 ? rawVerts.length + i : i - 1;
      });
      for (let k = 1; k + 1 < idx.length; k++) {
        const a = rawVerts[idx[0]];
        const b = rawVerts[idx[k]];
        const c = rawVerts[idx[k + 1]];
        if (a && b && c) {
          positions.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
        }
      }
    }
  }
  return new Float32Array(positions);
}

// The display bundle stores a forest in preorder. Nodes are renumbered
// within each neuron, keeping the first vertex and directed connectivity.
export function decodeQuantizedSkeletons(buffer, manifest) {
  const bytes = new Uint8Array(buffer);
  const signed = new Int8Array(buffer);
  const { scale, offset } = manifest.compressed;
  const count = manifest.display_vertices;
  if (new TextDecoder().decode(bytes.subarray(0,8)) !== 'CTSKQ002' ||
      bytes.length !== 8+7*count || !(scale > 0) || offset.length !== 3) {
    throw Error('Invalid compressed skeleton header');
  }
  let cursor = 8;
  const result = new Map();
  for (const {id,vertices:n,edges:m} of manifest.neurons) {
    if (!Number.isSafeInteger(n) || !Number.isSafeInteger(m) || n<=0 || m<0 ||
        m>=n || cursor+n>8+count || result.has(id)) throw Error('Invalid compressed skeleton counts');
    const vertices = new Float32Array(3*n);
    const edges = new Uint32Array(2*m);
    const parents = [];
    let edge = 0;
    for (let i=0; i<n; i++,cursor++) {
      const parent = parents.pop();
      const flags = bytes[cursor];
      if (parent!==undefined) {
        edges[edge++] = flags & 128 ? i : parent;
        edges[edge++] = flags & 128 ? parent : i;
      }
      for (let j=0; j<(flags&127); j++) parents.push(i);
      if (parents.length>n-i-1) throw Error('Invalid branch count');
      for (let k=0; k<3; k++) {
        const low = cursor+(1+2*k)*count;
        const delta = signed[low]+256*signed[low+count];
        // Accumulate in integer space so long paths incur no rounding drift.
        vertices[3*i+k] = delta+(parent===undefined ? 0 : vertices[3*parent+k]);
      }
    }
    if (edge!==edges.length) throw Error('Invalid compressed edge count');
    for (let j=0; j<vertices.length; j++) vertices[j]=vertices[j]*scale+offset[j%3];
    result.set(id,validateSkeleton({id,packed:true,vertices,edges},id));
  }
  if (cursor!==8+count) throw Error('Unexpected skeleton bytes');
  return result;
}
