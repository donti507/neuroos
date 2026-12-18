import { sources, sourceButton, neuronDestination } from './neuron-links.mjs';
import { palette } from './theme-palette.mjs';
import { FAILURE_COLORS } from './data.mjs';

export const missing = '—';
export const number = (x, digits = 3) => Number.isFinite(x) ? Intl.NumberFormat('en', { maximumFractionDigits: digits }).format(x) : missing;
export const cases = ['A', 'B', 'C'];
export const anatomy = {
  mcns: { name: 'Male CNS', manifest: 'mcns-model.manifest.json' },
  flywire: { name: 'FlyWire', manifest: 'manifest.json' },
};
const resources = new Map();

export function json(path) {
  if (!resources.has(path)) {
    resources.set(path, fetch(path).then(response => response.ok ? response.json() : null).catch(() => null));
  }
  return resources.get(path);
}

export const caseFile = (id, name) => json(`data/demo/${id}/${name}.json`);
export const anatomyFile = (id, name = anatomy[id].manifest) => json(`data/anatomy/${id}/${name}`);

export function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (className) node.className = className;
  return node;
}

export function link(label, href) {
  const node = element('a', label);
  node.href = href;
  return node;
}

export function badge(status) {
  const valid = ['VERIFIED', 'EXPERIMENTAL', 'NEGATIVE'].includes(status);
  return element('span', valid ? status : missing, valid ? `badge badge-${status.toLowerCase()}` : 'badge');
}

const sections = {
  wiring_difference: ['Wiring difference', 'excess_mean', 'Mean excess'],
  drift_prediction: ['Drift prediction', 'median_abs_change_rad', 'Median absolute change (rad)'],
  bump_loss_early_warning: ['Bump-loss early warning', 'median_prob_any_loss', 'Median loss probability'],
  failure_type_simulation: ['Failure type', 'counts', 'Outcomes'],
};

export function reportCards(report) {
  return Object.entries(sections).map(([key, [title, metric, label]]) => {
    const data = report?.sections?.[key];
    const value = data?.[metric];
    const article = element('article', null, 'card report-card');
    article.append(badge(data?.label), element('h3', title));
    if (value && typeof value === 'object') {
      const outcomes = element('dl', null, 'report-outcomes');
      for (const [type, count] of Object.entries(value)) {
        const row = element('div');
        row.append(element('dt', type), element('dd', number(count)));
        outcomes.append(row);
      }
      article.append(outcomes);
    } else {
      article.append(element('strong', number(value), 'metric'), element('p', label));
    }
    if (data?.reason) article.append(element('p', data.reason, 'report-note'));
    return article;
  });
}

async function home() {
  const [mcns, flywire, activity, outcomes] = await Promise.all([
    anatomyFile('mcns'), anatomyFile('flywire'), caseFile('B', 'activity'), caseFile('B', 'outcomes'),
  ]);
  document.querySelector('#home-metrics').replaceChildren(
    ...[
      [mcns?.circuit_neurons, 'Male CNS neurons'],
      [flywire?.circuit_neurons, 'FlyWire neurons'],
      [activity?.original?.length, 'Simulation steps'],
      [outcomes?.failure_types?.length, 'Starting headings'],
    ].map(([value, name]) => {
      const card = element('article', null, 'card');
      card.append(element('strong', number(value), 'metric'), element('p', name));
      return card;
    }),
  );
}

async function findings() {
  const data = await json('data/findings.json');
  if (!Array.isArray(data)) return;
  document.querySelector('#findings-list').replaceChildren(...data.map(entry => {
    const card = element('article', null, 'card');
    card.append(
      badge(entry.status), element('h2', entry.title), element('strong', number(entry.value), 'metric'),
      element('p', entry.metric), link(entry.source.figure, `https://arxiv.org/abs/${entry.source.arxiv}`),
      element('p', entry.source.evidence),
    );
    return card;
  }));
}

async function statistics() {
  const records = await Promise.all(cases.map(async id => ({
    id, report: await caseFile(id, 'report'), outcomes: await caseFile(id, 'outcomes'),
  })));
  const points = records.map(({ id, report }) => ({
    id, x: report?.sections?.wiring_difference?.excess_mean,
    y: report?.sections?.drift_prediction?.median_abs_change_rad,
    warning: report?.sections?.bump_loss_early_warning,
  }));
  const values = document.querySelector('#stats-values');
  const warning = document.querySelector('#stats-warning');
  const canvas = document.querySelector('#stats-scatter');
  const ctx = canvas.getContext('2d');
  function drawScatter() {
    const colors = palette();
    ctx.fillStyle = colors.plot;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = colors.grid;
    for (let row = 1; row <= 4; row++) {
      const y = 24 + row * (canvas.height - 50) / 5;
      ctx.beginPath();
      ctx.moveTo(32, y);
      ctx.lineTo(canvas.width - 22, y);
      ctx.stroke();
    }
    ctx.strokeStyle = colors.muted;
    ctx.beginPath();
    ctx.moveTo(32, 24);
    ctx.lineTo(32, canvas.height - 26);
    ctx.lineTo(canvas.width - 22, canvas.height - 26);
    ctx.stroke();
    const valid = points.filter(({ x, y }) => Number.isFinite(x) && Number.isFinite(y));
    if (valid.length) {
      const lowX = Math.min(0, ...valid.map(point => point.x));
      const spreadX = Math.max(0, ...valid.map(point => point.x)) - lowX || 1;
      const maxY = Math.max(0, ...valid.map(point => point.y)) || 1;
      for (const { id, x, y } of valid) {
        const px = 38 + (x - lowX) / spreadX * (canvas.width - 82);
        const py = canvas.height - 34 - y / maxY * (canvas.height - 70);
        ctx.beginPath();
        ctx.arc(px, py, 5, 0, 2 * Math.PI);
        ctx.fillStyle = colors.accent;
        ctx.fill();
        ctx.font = '14px system-ui';
        ctx.fillText(id, px + 9, py + 4);
      }
    }
  }
  drawScatter();
  window.addEventListener('neuroos-theme', drawScatter);
  values.replaceChildren(...points.map(({ id, x, y }) => element('p', `Case ${id} · ${number(x)} excess · ${number(y)} rad`)));
  warning.replaceChildren(...points.map(point => {
    const value = point.warning?.median_prob_any_loss;
    const row = element('div', null, 'record');
    row.append(badge(point.warning?.label), element('strong', `Case ${point.id} · ${number(value)}`));
    if (Number.isFinite(value)) {
      const bar = element('span');
      bar.style.width = `${100 * value}%`;
      bar.style.background = 'var(--warm)';
      row.append(bar);
    }
    return row;
  }));
  const charts = document.querySelector('#statistics-list');
  const reports = document.querySelector('#statistics-reports');
  charts.replaceChildren();
  reports.replaceChildren();
  for (const { id, report, outcomes } of records) {
    const card = element('section', null, 'card');
    card.append(element('h2', `Case ${id} · Failure types`));
    const total = outcomes?.failure_types?.length;
    const counts = element('div', null, 'stat-bars');
    for (const [type, color] of Object.entries(FAILURE_COLORS)) {
      const count = outcomes?.failure_counts?.[type];
      const row = element('div', `${type} · ${number(count)}`);
      if (Number.isFinite(count) && total > 0) {
        const bar = element('span');
        bar.style.width = `${100 * count / total}%`;
        bar.style.background = color;
        row.append(bar);
      }
      counts.append(row);
    }
    card.append(counts);
    const drift = outcomes?.drift_rad;
    const plot = element('canvas');
    plot.width = 480;
    plot.height = 144;
    plot.setAttribute('aria-label', 'Absolute drift by starting heading, in radians');
    card.append(element('h3', 'Drift by starting heading'));
    if (drift?.some(Number.isFinite)) {
      const ctx = plot.getContext('2d');
      const peak = Math.max(...drift.filter(Number.isFinite).map(Math.abs));
      function drawDrift() {
        const colors = palette();
        ctx.fillStyle = colors.plot;
        ctx.fillRect(0, 0, plot.width, plot.height);
        drift.forEach((value, i) => {
          if (!Number.isFinite(value)) return;
          const height = Math.abs(value) / (peak || 1) * 125;
          ctx.fillStyle = colors.accent;
          ctx.fillRect(i * 480 / drift.length, 140 - height, 480 / drift.length - 1, height);
        });
      }
      drawDrift();
      window.addEventListener('neuroos-theme', drawDrift);
      card.append(plot, element('p', `Maximum absolute drift ${number(peak)} rad`));
    } else card.append(element('p', missing));
    charts.append(card);
    const group = element('section');
    group.append(element('h3', `Case ${id}`));
    const grid = element('div', null, 'grid four');
    grid.append(...reportCards(report));
    group.append(grid);
    reports.append(group);
  }
}

async function datasets(target) {
  target.replaceChildren(...await Promise.all(Object.entries(anatomy).map(async ([id, meta]) => {
    const data = await anatomyFile(id);
    const article = element('article', null, 'card');
    article.append(
      element('h2', data?.dataset ?? meta.name), element('strong', number(data?.circuit_neurons), 'metric'),
      element('p', `Circuit neurons · ${data?.coordinate_units ?? missing} · ${data?.license ?? missing}`),
      element('p', data?.attribution ?? missing),
      link('Reference manifest', `data/anatomy/${id}/${meta.manifest}`),
    );
    return article;
  })));
}

async function downloads() {
  const manifest = await json('data/demo/manifest.json');
  const target = document.querySelector('#data-downloads');
  if (!manifest) {
    target.textContent = missing;
    return;
  }
  for (const id of cases) {
    const row = element('div', null, 'toolbar record');
    row.append(element('strong', `Case ${id}`));
    for (const name of ['report', 'outcomes', 'activity', 'diff_edges']) {
      const download = link(name.replace('_', ' '), `data/demo/${id}/${name}.json`);
      download.download = `${id}-${name}.json`;
      row.append(download);
    }
    target.append(row);
  }
}

async function neuronPage() {
  const params = new URLSearchParams(location.search);
  const id = params.get('id');
  const target = document.querySelector('#neuron-profile');
  let dataset = params.get('dataset') || 'mcns';
  if (!id || !neuronDestination(dataset, id)) {
    target.textContent = id ? 'Enter a numeric neuron ID and select its dataset.' : 'Choose a dataset and enter a neuron ID.';
    return;
  }
  const lookup = async key => (await anatomyFile(key, 'neurons.json'))?.find(n => n.id === id);
  let neuron = dataset === 'hemibrain' ? null : await lookup(dataset);
  if (!neuron && !params.has('dataset')) {
    neuron = await lookup('flywire');
    if (neuron) dataset = 'flywire';
  }
  document.querySelector('[name=dataset]').value = dataset;
  document.querySelector('[name=id]').value = id;
  document.querySelector('#neuron-heading').textContent = `Neuron ${id}`;
  const actions = element('div', null, 'actions');
  actions.append(sourceButton(dataset, id));
  target.replaceChildren(element('h2', sources[dataset].name), actions);
  if (!neuron) {
    target.append(element('p', 'No local profile for this ID. Check the source database for details.'));
    return;
  }
  target.append(element('p', `Type ${neuron.type ?? missing} · Family ${neuron.family ?? missing}`));
  if (dataset === 'flywire') {
    target.append(element('p', `Ring angle ${number(neuron.angle)} rad`));
    return;
  }
  actions.append(link('Inspect in 3D', `explore.html?id=${id}`));
  const [activity, report] = await Promise.all([caseFile('B', 'activity'), caseFile('B', 'report')]);
  const index = activity?.neuron_ids?.map(String).indexOf(id) ?? -1;
  target.append(
    element('p', `Ring angle ${number(activity?.ring_angles?.[index] ?? neuron.angle)} rad`),
    element('p', `Final firing · original ${number(activity?.original?.at(-1)?.[index])} · swapped ${number(activity?.swapped?.at(-1)?.[index])}`),
    element('p', report?.source_network ?? missing),
  );
  if (index >= 0) {
    const { renderNeuronSparkline } = await import('./charts.mjs');
    const chart = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    chart.setAttribute('viewBox', '0 0 280 84');
    chart.setAttribute('aria-label', 'Original and swapped firing over time');
    chart.style.maxWidth = '40rem';
    renderNeuronSparkline(chart, activity.original.map(row => row[index]), activity.swapped.map(row => row[index]));
    target.append(chart);
  }
}

const menu = document.querySelector('.menu');
menu.addEventListener('click', () => {
  const open = document.querySelector('#primary-nav').classList.toggle('open');
  menu.setAttribute('aria-expanded', open);
});

switch (document.body.dataset.page) {
  case 'index':
    home();
    import('./workbench.mjs').then(module => module.mountAnatomyViews());
    break;
  case 'findings': findings(); break;
  case 'statistics': statistics(); break;
  case 'data': datasets(document.querySelector('#data-list')); downloads(); break;
  case 'neuron': neuronPage(); break;
  case 'compare':
    datasets(document.querySelector('#compare-data'));
    import('./workbench.mjs').then(module => module.mountAnatomyViews());
    break;
  case 'explore':
  case 'experiments':
    import('./workbench.mjs').then(module => module.mountWorkbench());
    break;
}
