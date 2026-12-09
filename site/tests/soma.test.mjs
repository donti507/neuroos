import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { somaRegion } from '../tools/soma.mjs';

test('opposing cube walls recover the central clearance and reject an exterior sample', () => {
  const vertices = [-2,-2,-2, 2,-2,-2, 2,2,-2, -2,2,-2, -2,-2,2, 2,-2,2, 2,2,2, -2,2,2];
  const triangles = [0,1,2, 0,2,3, 4,5,6, 4,6,7, 0,1,5, 0,5,4, 3,2,6, 3,6,7, 1,2,6, 1,6,5, 0,3,7, 0,7,4];
  assert.deepEqual(somaRegion(Float32Array.of(0,0,1, 0,0,0, 3,0,0), vertices, triangles),
    { center: [0,0,0], radius: 2 });
  assert.equal(somaRegion(Float32Array.of(3,0,0), vertices, triangles), null);
});

test('each coarse neuron surface has a finite soma region bound to its mesh version', async () => {
  const base = new URL('../data/anatomy/mcns/meshes/', import.meta.url);
  const load = async file => JSON.parse(await readFile(new URL(file, base)));
  const manifest = await load('manifest.json');
  const { regions, sha256 } = await load(manifest.soma_regions);
  assert.equal(sha256, manifest.sha256);
  assert.deepEqual(Object.keys(regions).sort(), manifest.neurons.map(n => n.id).sort());
  for (const { center, radius } of Object.values(regions)) {
    assert.ok(center.length === 3 && center.every(Number.isFinite));
    assert.ok(Number.isFinite(radius) && radius > 0);
  }
});
