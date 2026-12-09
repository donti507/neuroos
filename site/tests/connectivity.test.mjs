import assert from 'node:assert/strict';
import test from 'node:test';
import { aggregateChanges, cellKey, epgWedges } from '../js/connectivity.mjs';

const neurons = new Map([
  ['1', { family: 'EPG', type: 'EPG' }],
  ['2', { family: 'ER', type: 'ER1' }],
  ['3', { family: 'EPG', type: 'EPG' }],
]);
test('signed type changes follow the named edge columns and retain participants', () => {
  const columns = ['pre_id', 'post_id', 'old_weight', 'new_weight'];
  const edges = [['1', '2', 4, 9], ['3', '2', 4, 1], ['2', '1', 7, 2]];
  const { cells, peak, types } = aggregateChanges({ columns, edges }, neurons);
  assert.deepEqual(types, ['EPG', 'ER1']);
  assert.deepEqual(cells.get(cellKey('EPG', 'ER1')), { change: 2, ids: new Set(['1', '2', '3']), edges: 2 });
  assert.equal(cells.get(cellKey('ER1', 'EPG')).change, -5);
  assert.equal(peak, 5);
});

test('EPG wedges follow their ring angles and exclude ring-family neurons', () => {
  const wedges = epgWedges({ neuron_ids: ['1', '2', '3'], ring_angles: [1, null, -1] }, neurons);
  assert.deepEqual(wedges.map(({ index }) => index), [2, 0]);
});
