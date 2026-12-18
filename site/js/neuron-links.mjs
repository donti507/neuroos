// neuPrint Explorer's Find Neurons query accepts a dataset and an exact body ID.
function neuPrint(dataset, id) {
  const params = new URLSearchParams({
    dataset, 'qr[0][code]': 'fn', 'qr[0][ds]': dataset,
    'qr[0][pm][dataset]': dataset, 'qr[0][pm][neuron_id]': id, tab: '0',
  });
  return `https://neuprint.janelia.org/results?${params}`;
}

export const sources = {
  mcns: { name: 'Male CNS', url: id => neuPrint('male-cns:v1.0', id) },
  hemibrain: { name: 'Hemibrain', url: id => neuPrint('hemibrain:v1.2.1', id) },
  flywire: {
    name: 'FlyWire',
    url: id => `https://codex.flywire.ai/app/cell_details?dataset=fafb&root_id=${id}`,
  },
};

export function neuronDestination(dataset, id) {
  // Root IDs exceed Number.MAX_SAFE_INTEGER. Never round-trip them through Number.
  if (!Object.hasOwn(sources, dataset) || typeof id !== 'string' || !/^[1-9]\d*$/.test(id)) return null;
  return {
    href: sources[dataset].url(id),
    label: dataset === 'flywire' ? 'Open in FlyWire Codex' : 'Open in neuPrint',
  };
}

export function sourceButton(dataset, id) {
  const destination = neuronDestination(dataset, id);
  const a = document.createElement('a');
  a.className = 'button';
  a.textContent = destination.label;
  a.href = destination.href;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a;
}
