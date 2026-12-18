import assert from 'node:assert/strict';
import test from 'node:test';
import { readFile, readdir } from 'node:fs/promises';
import { neuronDestination } from '../js/neuron-links.mjs';

const read = path => readFile(new URL(path, import.meta.url), 'utf8');

test('neuPrint Find Neurons uses the selected dataset and exact body ID', () => {
  for (const [source, dataset] of [['mcns', 'male-cns:v1.0'], ['hemibrain', 'hemibrain:v1.2.1']]) {
    const url = new URL(neuronDestination(source, '14507').href);
    assert.equal(url.origin + url.pathname, 'https://neuprint.janelia.org/results');
    assert.equal(url.searchParams.get('dataset'), dataset);
    assert.equal(url.searchParams.get('qr[0][ds]'), dataset);
    assert.equal(url.searchParams.get('qr[0][pm][neuron_id]'), '14507');
  }
});

test('FlyWire IDs preserve every digit and invalid lookups cannot generate links', () => {
  const id = '720575940604708832';
  const url = new URL(neuronDestination('flywire', id).href);
  assert.equal(url.origin + url.pathname, 'https://codex.flywire.ai/app/cell_details');
  assert.equal(url.searchParams.get('root_id'), id);
  assert.equal(url.searchParams.get('dataset'), 'fafb');
  assert.equal(neuronDestination('flywire', Number(id)), null);
  assert.equal(neuronDestination('mcns', '14507&x=3'), null);
  assert.equal(neuronDestination('constructor', '123'), null);
});

test('model guide matches the documented examples and action inputs', async () => {
  const html = await read('../own-model.html');
  const blocks = [...html.matchAll(/<pre[^>]*><code>([\s\S]*?)<\/code>/g)].map(m => m[1]);
  assert.equal(blocks.length, 3);
  assert.equal(blocks[0], 'pip install neuroos');
  assert.ok((await read('../../docs/OWN_MODEL.md')).includes(blocks[1]));
  assert.ok((await read('../../docs/GITHUB_ACTION.md')).includes(blocks[2]));
  const action = await read('../../action.yml');
  for (const [, input] of blocks[2].matchAll(/^          ([\w-]+):/gm)) {
    assert.ok(action.includes('\n  ' + input + ':\n'), input);
  }
  for (const file of ['CALIBRATION.md', 'L4_RESULTS.md']) assert.ok(html.includes('/docs/' + file));
});

test('the model guide is in every primary navigation menu', async () => {
  for (const name of await readdir(new URL('../', import.meta.url))) {
    if (!name.endsWith('.html')) continue;
    const nav = (await read('../' + name)).match(/<nav id="primary-nav".*?<\/nav>/)?.[0];
    assert.ok(nav?.includes('href="own-model.html"'), name);
  }
});
