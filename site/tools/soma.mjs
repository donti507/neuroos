// Estimate the thickest enclosed part of a neuron along its sampled centerline.
// For each axis, index centerline samples by their projection onto the other
// two axes. Rasterize the surface onto those samples to find opposing walls.
export function somaRegion(samples, positions, indices) {
  const count = samples.length / 3;
  const clearance = new Float32Array(count).fill(Infinity);
  for (let axis = 0; axis < 3; axis++) {
    const u = (axis + 1) % 3, v = (axis + 2) % 3;
    const bins = new Map();
    const bin = x => Math.floor(x / 4);
    const key = (x, y) => x + ',' + y;
    for (let i = 0; i < count; i++) {
      const k = key(bin(samples[3*i+u]), bin(samples[3*i+v]));
      if (!bins.has(k)) bins.set(k, []);
      bins.get(k).push(i);
    }
    const below = new Float32Array(count).fill(Infinity);
    const above = below.slice();
    for (let i = 0; i < indices.length; i += 3) {
      const a = 3*indices[i], b = 3*indices[i+1], c = 3*indices[i+2];
      const x = positions[a+u], y = positions[a+v];
      const bx = positions[b+u]-x, by = positions[b+v]-y;
      const cx = positions[c+u]-x, cy = positions[c+v]-y;
      const det = bx*cy-by*cx;
      if (Math.abs(det) < 1e-10) continue;
      for (let h = bin(x+Math.min(0,bx,cx)); h <= bin(x+Math.max(0,bx,cx)); h++) {
        for (let k = bin(y+Math.min(0,by,cy)); k <= bin(y+Math.max(0,by,cy)); k++) {
          const bucket = bins.get(key(h,k));
          if (!bucket) continue;
          for (const j of bucket) {
            const dx = samples[3*j+u]-x, dy = samples[3*j+v]-y;
            const s = (dx*cy-dy*cx)/det, t = (bx*dy-by*dx)/det;
            if (s < 0 || t < 0 || s+t > 1) continue;
            const dz = positions[a+axis] + s*(positions[b+axis]-positions[a+axis])
              + t*(positions[c+axis]-positions[a+axis]) - samples[3*j+axis];
            const side = dz < 0 ? below : above;
            side[j] = Math.min(side[j], Math.abs(dz));
          }
        }
      }
    }
    for (let j = 0; j < count; j++) {
      clearance[j] = Number.isFinite(below[j]+above[j]) ? Math.min(clearance[j], below[j], above[j]) : 0;
    }
  }
  let best = 0;
  for (let i = 1; i < count; i++) if (clearance[i] > clearance[best]) best = i;
  if (!clearance[best]) return null;
  return { center: Array.from(samples.subarray(3*best,3*best+3)), radius: clearance[best] };
}
