import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { decodeSkeletonBundle, decodeQuantizedSkeletons } from '../js/anatomy.mjs';
import { inflate } from '../js/gzip.mjs';

const read = file => readFile(new URL('../data/anatomy/mcns/'+file,import.meta.url));
const manifest = JSON.parse(await read('mcns-model.manifest.json'));

test('all MCNS points stay within 0.05 µm and connectivity is exact',async () => {
  const source = decodeSkeletonBundle(Uint8Array.from(await read(manifest.bundle.file)).buffer,manifest.neurons);
  const bytes = await read(manifest.compressed.file);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),manifest.compressed.sha256);
  const buffer = await inflate(new Response(bytes));
  const decoded = decodeQuantizedSkeletons(buffer,manifest);
  assert.equal(decoded.size,source.size);
  let count=0, max=0;
  for (const [id,original] of source) {
    const {vertices,edges} = decoded.get(id);
    // Map display indices back to the source by walking its adjacency lists.
    const adjacency = Array.from({length:original.vertices.length/3},()=>[]);
    const directed = new Set();
    for (let j=0; j<original.edges.length; j+=2) {
      const a=original.edges[j], b=original.edges[j+1];
      adjacency[a].push(b);
      adjacency[b].push(a);
      directed.add(a*adjacency.length+b);
    }
    const order = [], visited = new Set();
    function visit(i) {
      if (visited.has(i)) return;
      visited.add(i);
      order.push(i);
      for (const neighbor of adjacency[i]) visit(neighbor);
    }
    adjacency.forEach((_,i)=>visit(i));
    assert.equal(edges.length,original.edges.length);
    for (let j=0; j<edges.length; j+=2) {
      assert.ok(directed.delete(order[edges[j]]*adjacency.length+order[edges[j+1]]));
    }
    assert.equal(directed.size,0);
    const ref = original.vertices;
    assert.equal(vertices.length,ref.length);
    for (let i=0; i<ref.length; i+=3) {
      const j = order[i/3]*3;
      max = Math.max(max,Math.hypot(vertices[i]-ref[j],vertices[i+1]-ref[j+1],vertices[i+2]-ref[j+2]));
      count++;
    }
  }
  console.log({count,max});
  assert.ok(max<=0.05);
  assert.throws(()=>decodeQuantizedSkeletons(buffer.slice(0,-1),manifest));
});

test('home counters match the source manifests and simulation',async () => {
  const counts = JSON.parse(await read('../counts.json'));
  assert.equal(counts.mcns,manifest.circuit_neurons);
  assert.equal(counts.flywire,JSON.parse(await read('../flywire/manifest.json')).circuit_neurons);
  const outcomes = JSON.parse(await read('../../demo/B/outcomes.json'));
  const activity = JSON.parse(await read('../../demo/B/activity.json'));
  assert.equal(outcomes.bump_angle_original_rad.length,activity.original.length);
});

test('each region uses meshopt with the original triangle count',async () => {
  for (const {file,meshopt} of Object.values(manifest.regions)) {
    const bytes = await read(meshopt.file);
    assert.equal(createHash('sha256').update(bytes).digest('hex'),meshopt.sha256);
    const gltf = JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
    assert.ok(gltf.extensionsRequired.includes('EXT_meshopt_compression'));
    const triangles = (await read(file)).toString().match(/^f /gm).length;
    assert.equal(gltf.accessors[gltf.meshes[0].primitives[0].indices].count,triangles*3);
  }
});
