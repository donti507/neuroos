import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import test from 'node:test';

const site = path.resolve(import.meta.dirname, '..');
const forbidden = [
  ['109', '4821'].join(''),
  ['v0.0', '.9'].join(''),
  ['google', 'usercontent'].join(''),
];

test('site contains no mock-up DOI, release, or image host', async () => {
  const pending = [site];
  const matches = [];
  while (pending.length) {
    const directory = pending.pop();
    for (const entry of await readdir(directory, { withFileTypes: true })) {
      const location = path.join(directory, entry.name);
      if (entry.isDirectory()) {
        pending.push(location);
      } else if (entry.isFile()) {
        const contents = await readFile(location);
        for (const token of forbidden) {
          if (contents.includes(token) || entry.name.includes(token)) {
            matches.push(`${path.relative(site, location)} contains ${token}`);
          }
        }
      }
    }
  }
  assert.deepEqual(matches.sort(), []);
});
