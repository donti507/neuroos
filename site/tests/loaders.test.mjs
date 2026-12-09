import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';

import { decodeSkeletonBundle, matchAnatomy, normalizeSkeletons, parseObjMesh } from '../js/anatomy.mjs';
import { validateDemoCaseSchema } from '../js/data.mjs';

const SITE_DIR = path.resolve(import.meta.dirname, '..');

test('mcns-model.ctsk decode counts match mcns-model.manifest.json and matchAnatomy accepts it', () => {
  const mcnsDir = path.join(SITE_DIR, 'data', 'anatomy', 'mcns');
  const manifest = JSON.parse(fs.readFileSync(path.join(mcnsDir, 'mcns-model.manifest.json'), 'utf8'));
  const neurons = JSON.parse(fs.readFileSync(path.join(mcnsDir, 'neurons.json'), 'utf8'));
  const matched = matchAnatomy(manifest, neurons);
  assert.equal(matched.length, manifest.circuit_neurons);

  const raw = fs.readFileSync(path.join(mcnsDir, manifest.bundle.file));
  const buf = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength);
  const skeletons = decodeSkeletonBundle(buf, matched);
  assert.equal(skeletons.size, manifest.circuit_neurons);

  const norm = normalizeSkeletons(skeletons.values());
  assert.ok(Number.isFinite(norm.scale) && norm.scale > 0);

  const ebObj = fs.readFileSync(path.join(mcnsDir, 'regions', 'EB.obj'), 'utf8');
  const ebPos = parseObjMesh(ebObj, norm.transform);
  assert.ok(ebPos.length > 0 && ebPos.length % 9 === 0);
});

test('flywire-783.ctsk decode counts match manifest.json and matchAnatomy accepts it', () => {
  const fwDir = path.join(SITE_DIR, 'data', 'anatomy', 'flywire');
  const manifest = JSON.parse(fs.readFileSync(path.join(fwDir, 'manifest.json'), 'utf8'));
  const neurons = JSON.parse(fs.readFileSync(path.join(fwDir, 'neurons.json'), 'utf8'));
  const matched = matchAnatomy(manifest, neurons);
  assert.equal(matched.length, manifest.circuit_neurons);

  const raw = fs.readFileSync(path.join(fwDir, manifest.bundle.file));
  const buf = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength);
  const skeletons = decodeSkeletonBundle(buf, matched);
  assert.equal(skeletons.size, manifest.circuit_neurons);
});

test('demo JSON bundles A, B, C validate against demo schema', () => {
  const demoRoot = path.join(SITE_DIR, 'data', 'demo');
  for (const c of ['A', 'B', 'C']) {
    const dir = path.join(demoRoot, c);
    const bundle = {
      activity: JSON.parse(fs.readFileSync(path.join(dir, 'activity.json'), 'utf8')),
      outcomes: JSON.parse(fs.readFileSync(path.join(dir, 'outcomes.json'), 'utf8')),
      diffEdges: JSON.parse(fs.readFileSync(path.join(dir, 'diff_edges.json'), 'utf8')),
      report: JSON.parse(fs.readFileSync(path.join(dir, 'report.json'), 'utf8')),
    };
    validateDemoCaseSchema(bundle);
  }
});
