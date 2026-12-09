import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

test('paper findings have a value, status, and traceable source', async () => {
  const findings = JSON.parse(await readFile(new URL('../data/findings.json', import.meta.url), 'utf8'));
  assert.ok(Array.isArray(findings) && findings.length > 0);
  for (const entry of findings) {
    assert.ok(Number.isFinite(entry.value), entry.title);
    assert.ok(['VERIFIED', 'EXPERIMENTAL', 'NEGATIVE'].includes(entry.status), entry.title);
    assert.equal(entry.source?.arxiv, '2610.29205', entry.title);
    assert.ok(entry.source?.figure?.trim(), entry.title);
    assert.ok(entry.source?.evidence?.trim(), entry.title);
  }
});
