export function aggregateChanges(diff, neurons) {
  const columns = diff?.columns ?? [];
  const pre = columns.indexOf('pre_id');
  const post = columns.indexOf('post_id');
  const original = columns.indexOf('old_weight');
  const swapped = columns.indexOf('new_weight');
  if ([pre, post, original, swapped].includes(-1)) return { types: [], cells: new Map(), peak: 0 };
  const cells = new Map();
  const types = new Set();
  for (const edge of diff.edges ?? []) {
    const sourceId = String(edge[pre]);
    const targetId = String(edge[post]);
    const source = neurons.get(sourceId)?.type;
    const target = neurons.get(targetId)?.type;
    if (!source || !target || !Number.isFinite(edge[original]) || !Number.isFinite(edge[swapped])) continue;
    const key = cellKey(source, target);
    let cell = cells.get(key);
    if (!cell) {
      cell = { change: 0, ids: new Set(), edges: 0 };
      cells.set(key, cell);
    }
    cell.change += edge[swapped] - edge[original];
    cell.edges++;
    cell.ids.add(sourceId);
    cell.ids.add(targetId);
    types.add(source);
    types.add(target);
  }
  return {
    types: [...types].sort(),
    cells,
    peak: Math.max(0, ...Array.from(cells.values(), cell => Math.abs(cell.change))),
  };
}

export const cellKey = (source, target) => JSON.stringify([source, target]);

export function epgWedges(activity, neurons) {
  return (activity?.neuron_ids ?? []).map((id, index) => ({ index, angle: activity.ring_angles?.[index], id: String(id) }))
    .filter(({ id, angle }) => neurons.get(id)?.family === 'EPG' && Number.isFinite(angle))
    .sort((a, b) => a.angle - b.angle);
}
