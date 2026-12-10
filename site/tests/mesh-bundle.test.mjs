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

test('HD family GLBs partition the 434 activity IDs and preserve the declared geometry', async () => {
  const base = new URL('../data/anatomy/mcns/meshes/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('manifest.json', base)));
  const activity = JSON.parse(await readFile(new URL('../data/demo/A/activity.json', import.meta.url)));
  const names = [];
  assert.deepEqual(Object.keys(manifest.hd.files).sort(), ['Delta7', 'EPG', 'ER', 'PEG', 'PEN']);
  for (const [family, entry] of Object.entries(manifest.hd.files)) {
    const bytes = await readFile(new URL(entry.file, base));
    assert.equal(bytes.length, entry.bytes, family);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), entry.sha256, family);
    const gltf = JSON.parse(bytes.toString('utf8', 20, 20 + bytes.readUInt32LE(12)));
    const parents = gltf.nodes.filter(node => /^\d+$/.test(node.name));
    assert.deepEqual(parents.map(parent => parent.name).sort(), [...entry.ids].sort(), family);
    for (const parent of parents) {
      const mesh = gltf.meshes[gltf.nodes[parent.children[0]].mesh];
      assert.ok(mesh.primitives.every(p => p.attributes.NORMAL !== undefined), parent.name);
    }
    names.push(...entry.ids);
  }
  assert.equal(names.length, 434);
  assert.deepEqual(names.sort(), activity.neuron_ids.map(String).sort());
});
