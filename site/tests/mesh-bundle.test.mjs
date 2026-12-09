import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

test('the 434 named mesh parents match every demo activity bundle', async () => {
  const base = new URL('../data/anatomy/mcns/meshes/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('manifest.json', base)));
  const bytes = await readFile(new URL(manifest.file, base));
  assert.equal(createHash('sha256').update(bytes).digest('hex'), manifest.sha256);
  assert.equal(bytes.toString('ascii', 0, 4), 'glTF');
  assert.equal(bytes.toString('ascii', 16, 20), 'JSON');
  const gltf = JSON.parse(bytes.toString('utf8', 20, 20 + bytes.readUInt32LE(12)));
  const parents = gltf.nodes.filter(node => /^\d+$/.test(node.name));
  const names = parents.map(node => node.name).sort();
  assert.equal(names.length, 434);
  assert.equal(new Set(names).size, 434);
  for (const parent of parents) {
    assert.equal(parent.children.length, 1, parent.name);
    assert.ok(gltf.meshes[gltf.nodes[parent.children[0]].mesh], parent.name);
  }
  for (const id of ['A', 'B', 'C']) {
    const url = new URL(`../data/demo/${id}/activity.json`, import.meta.url);
    const activity = JSON.parse(await readFile(url));
    assert.deepEqual(names, activity.neuron_ids.map(String).sort(), id);
  }
});
