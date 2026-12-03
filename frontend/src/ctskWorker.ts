/// <reference lib="webworker" />

export interface DecodedCTSK {
  nNeurons: number;
  totalSegments: number;
  positions: Float32Array;
  anchors: Float32Array;
  owners: Uint32Array;
  neuronSegmentRanges: Uint32Array; // [startSeg, count] pairs
  center: [number, number, number];
  scale: number;
  extentUm: number;
  decodeMs: number;
}

self.onmessage = (ev: MessageEvent<ArrayBuffer>) => {
  const t0 = performance.now();
  const buf = ev.data;
  const view = new DataView(buf);
  const magic = String.fromCharCode(...new Uint8Array(buf, 0, 8));
  if (magic !== "CTSK0001") {
    throw new Error(`Invalid CTSK magic: ${magic}`);
  }

  // Pass 1: count totals and compute bounding box
  let off = 8;
  let nNeurons = 0;
  let totalSegs = 0;
  let minX = Infinity, minY = Infinity, minZ = Infinity;
  let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;

  const entries: Array<{ nV: number; nE: number; vOff: number; eOff: number }> = [];
  while (off < buf.byteLength) {
    const nV = view.getUint32(off, true);
    const nE = view.getUint32(off + 4, true);
    const vOff = off + 8;
    const eOff = vOff + nV * 12;
    const coords = new Float32Array(buf, vOff, nV * 3);
    for (let i = 0; i < nV; i++) {
      const x = coords[i * 3];
      const y = coords[i * 3 + 1];
      const z = coords[i * 3 + 2];
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
      if (z < minZ) minZ = z; if (z > maxZ) maxZ = z;
    }
    entries.push({ nV, nE, vOff, eOff });
    nNeurons++;
    totalSegs += nE;
    off = eOff + nE * 8;
  }

  const cx = 0.5 * (minX + maxX);
  const cy = 0.5 * (minY + maxY);
  const cz = 0.5 * (minZ + maxZ);
  const extent = Math.max(maxX - minX, maxY - minY, maxZ - minZ, 1e-6);
  const scale = 2.4 / extent;

  const positions = new Float32Array(totalSegs * 6);
  const anchors = new Float32Array(nNeurons * 3);
  const owners = new Uint32Array(totalSegs);
  const ranges = new Uint32Array(nNeurons * 2);

  let segCursor = 0;
  for (let ni = 0; ni < nNeurons; ni++) {
    const { nV, nE, vOff, eOff } = entries[ni];
    const coords = new Float32Array(buf, vOff, nV * 3);
    const edges = new Uint32Array(buf, eOff, nE * 2);

    // Anchor at mean vertex position
    let ax = 0, ay = 0, az = 0;
    for (let i = 0; i < nV; i++) {
      ax += (coords[i * 3] - cx) * scale;
      ay += (coords[i * 3 + 1] - cy) * scale;
      az += (coords[i * 3 + 2] - cz) * scale;
    }
    const inv = nV > 0 ? 1 / nV : 1;
    anchors[ni * 3] = ax * inv;
    anchors[ni * 3 + 1] = ay * inv;
    anchors[ni * 3 + 2] = az * inv;

    ranges[ni * 2] = segCursor;
    ranges[ni * 2 + 1] = nE;

    for (let ei = 0; ei < nE; ei++) {
      const a = edges[ei * 2];
      const b = edges[ei * 2 + 1];
      const pOff = (segCursor + ei) * 6;
      positions[pOff] = (coords[a * 3] - cx) * scale;
      positions[pOff + 1] = (coords[a * 3 + 1] - cy) * scale;
      positions[pOff + 2] = (coords[a * 3 + 2] - cz) * scale;
      positions[pOff + 3] = (coords[b * 3] - cx) * scale;
      positions[pOff + 4] = (coords[b * 3 + 1] - cy) * scale;
      positions[pOff + 5] = (coords[b * 3 + 2] - cz) * scale;
      owners[segCursor + ei] = ni;
    }
    segCursor += nE;
  }

  const msg: DecodedCTSK = {
    nNeurons,
    totalSegments: totalSegs,
    positions,
    anchors,
    owners,
    neuronSegmentRanges: ranges,
    center: [cx, cy, cz],
    scale,
    extentUm: extent,
    decodeMs: performance.now() - t0,
  };
  (self as DedicatedWorkerGlobalScope).postMessage(msg, [
    positions.buffer,
    anchors.buffer,
    owners.buffer,
    ranges.buffer,
  ]);
};
