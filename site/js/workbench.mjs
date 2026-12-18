import { sourceButton } from './neuron-links.mjs';
import { palette } from './theme-palette.mjs';
import { familyOf } from './anatomy.mjs';
import { FAILURE_COLORS, FAMILY_COLORS, loadAnatomyBundle } from './data.mjs';
import { aggregateChanges, cellKey, epgWedges } from './connectivity.mjs';
import { anatomy, anatomyFile, caseFile, cases, element, json, link, missing, number, reportCards } from './pages.mjs';

const anatomyCache = new Map();
const defaultFamilies = () => new Set(['EPG']);
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let colors = palette();
const heatMargin = 72;

function lazyView(container, dataset, onSelect, onReady) {
  if (!container) return;
  if (!container.querySelector('.viewer-placeholder, .anatomy-preview')) container.append(element('span', 'Loading anatomy…'));
  const observer = new IntersectionObserver(async ([entry]) => {
    if (!entry.isIntersecting) return;
    observer.disconnect();
    try {
      const base = `data/anatomy/${dataset}`;
      if (!anatomyCache.has(dataset)) {
        anatomyCache.set(dataset, loadAnatomyBundle(base, anatomy[dataset].manifest, { loadRegions: true }));
      }
      const [{ AnatomyView, buildGeometry, prepareHomeTubes }, bundle] = await Promise.all([import('./scene3d.mjs'), anatomyCache.get(dataset)]);
      const [batch] = await Promise.all([
        buildGeometry(bundle),
        container.querySelector('.anatomy-preview') && prepareHomeTubes(bundle,defaultFamilies()),
      ]);
      // Do not detach the canvas holding an active touch or pointer capture.
      const preview = container.querySelector('.anatomy-preview');
      if (preview) await preview.whenReleased();
      const view = new AnatomyView(container, bundle, onSelect, batch);
      onReady(view);
      async function loadSurfaces() {
        const [manifest, ultra] = await Promise.all([json(`${base}/meshes/manifest.json`),json(`${base}/meshes_ultra/manifest.json`)]);
        if(ultra?.units==='micrometers' && ultra.dataset==='male-cns:v1.0'){
          view.ultraManifest=ultra; view.ultraBase=base+'/meshes_ultra';
          const panel=container.closest('[data-workbench]')?.querySelector('[data-mesh-info]');
          if(panel) panel.textContent=`${ultra.dataset} · ${ultra.source} · ${ultra.units} · Ultra LOD ${ultra.ultra_lod} · Overview LOD ${ultra.overview_lod} · Processing: ${ultra.processing}`;
        }
        if (manifest?.file || Array.isArray(manifest?.meshes)) {
          await view.loadMeshes(`${base}/meshes`, manifest).catch(() => {
            container.dataset.meshFallback = 'lines';
          });
        }
      }
      if (dataset !== 'mcns') return;
      if (!container.closest('.hero')) return await loadSurfaces();
      const surface = element('button','Surface','scene-grid-toggle');
      surface.style.right = '9rem';
      surface.onclick = async () => {
        surface.disabled = true;
        surface.textContent = 'Loading…';
        await loadSurfaces().catch(console.warn);
        if (view.meshGroup) {
          surface.remove();
          view.setRenderMode('surface');
        } else {
          surface.textContent = 'Retry Surface';
          surface.disabled = false;
        }
      };
      container.append(surface);
    } catch (error) {
      console.warn(error);
      const fallback = element('img');
      fallback.src = 'media/neuroos_hero.png';
      fallback.alt = 'Male CNS compass render';
      if (container.closest('.hero')) {
        if (container.querySelector('.anatomy-preview')) {
          container.dataset.unavailable = 'true';
          return;
        }
        const message = element('span', '3D viewer unavailable. Open Explore 3D to retry.');
        message.setAttribute('role','status'); container.replaceChildren(message);
      } else if (dataset === 'mcns') container.replaceChildren(fallback);
      else container.replaceChildren(element('span', missing));
      container.dataset.unavailable = 'true';
    }
  }, { rootMargin: '100px' });
  observer.observe(container);
}

export function mountAnatomyViews() {
  for (const container of document.querySelectorAll('[data-anatomy]')) {
    const dataset = container.dataset.anatomy;
    const detail = container.parentElement.querySelector('[data-neuron-detail]');
    let view;
    const select = id => {
      const record = view.records.find(item => item.id === id);
      view.color(new Set([record.family]), new Set([id]));
      view.loadDetail(id);
      detail.replaceChildren(
        link(`${dataset === 'flywire' ? 'Root' : 'Body'} ID ${id}`, `neuron.html?dataset=${dataset}&id=${id}`),
        sourceButton(dataset, id),
      );
    };
    lazyView(container, dataset, detail ? select : null, ready => {
      view = ready;
      view.color(defaultFamilies());
    });
  }
}

function drawHeatmap(canvas, { types, cells, peak }, selected) {
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = colors.plot;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.font = '12px system-ui';
  ctx.textBaseline = 'middle';
  if (!types.length) {
    ctx.fillStyle = colors.muted;
    ctx.fillText(missing, canvas.width / 2, canvas.height / 2);
    return;
  }
  const pitch = (canvas.width - heatMargin - 2) / types.length;
  types.forEach((source, row) => {
    const y = heatMargin + row * pitch;
    ctx.fillStyle = colors.muted;
    ctx.textAlign = 'right';
    ctx.fillText(source, heatMargin - 5, y + pitch / 2, heatMargin - 9);
    ctx.save();
    ctx.translate(heatMargin + (row + 0.5) * pitch, heatMargin - 5);
    ctx.rotate(-Math.PI / 3);
    ctx.textAlign = 'left';
    ctx.fillText(source, 0, 0, heatMargin - 8);
    ctx.restore();
    types.forEach((target, col) => {
      const key = cellKey(source, target);
      const change = cells.get(key)?.change;
      const saturation = peak ? Math.sqrt(Math.abs(change ?? 0) / peak) : 0;
      const x = heatMargin + col * pitch;
      ctx.fillStyle = change
        ? `rgba(${change > 0 ? '251,91,99' : '67,145,250'},${0.18 + 0.82 * saturation})`
        : colors.grid;
      ctx.fillRect(x, y, pitch - 1, pitch - 1);
      if (key === selected) {
        ctx.strokeStyle = colors.warm;
        ctx.lineWidth = 2;
        ctx.strokeRect(x + 1, y + 1, pitch - 3, pitch - 3);
      }
    });
  });
}

function activityColor(value, peak, wiring) {
  if (!Number.isFinite(value)) return colors.plot;
  const light = Math.max(0, Math.min(1, value / peak));
  const hue = wiring === 'original' ? 237 : 39;
  const shade = colors.light ? 92 - 58 * Math.sqrt(light) : 13 + 61 * Math.sqrt(light);
  return `hsl(${hue} 76% ${shade}%)`;
}

function plotRing(canvas, wedges, frames, step, peak, wiring) {
  const ctx = canvas.getContext('2d');
  const center = canvas.width / 2;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!wedges.length || !frames?.[step]) {
    ctx.fillStyle = colors.muted;
    ctx.fillText(missing, center, center);
    return;
  }
  const orbit = Math.PI * 2;
  for (const [i, wedge] of wedges.entries()) {
    const previous = i ? wedges[i - 1].angle : wedges.at(-1).angle - orbit;
    const next = i < wedges.length - 1 ? wedges[i + 1].angle : wedges[0].angle + orbit;
    const start = (wedge.angle + previous) / 2 - Math.PI / 2;
    const end = (wedge.angle + next) / 2 - Math.PI / 2;
    if (end <= start) continue;
    ctx.beginPath();
    ctx.arc(center, center, center * 0.9, start, end);
    ctx.arc(center, center, center * 0.55, end, start, true);
    ctx.closePath();
    ctx.fillStyle = activityColor(frames[step][wedge.index], peak, wiring);
    ctx.fill();
    ctx.strokeStyle = colors.plot;
    ctx.stroke();
  }
  ctx.fillStyle = colors.ink;
  ctx.textAlign = 'center';
  ctx.font = '20px system-ui';
  ctx.fillText('EB', center, center + 7);
}

function overlayRing(canvas, wedges, activity, step, peak) {
  const ctx = canvas.getContext('2d');
  const center = canvas.width / 2;
  const tau = 2 * Math.PI;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  ctx.translate(center, center);
  ctx.strokeStyle = '#283244';
  for (let tick = 0; tick < 48; tick++) {
    ctx.beginPath();
    ctx.moveTo(0, -center * .84);
    ctx.lineTo(0, -center * (tick % 4 ? .858 : .89));
    ctx.stroke();
    ctx.rotate(tau / 48);
  }
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '22px system-ui';
  ctx.fillStyle = '#a8b7c8';
  ctx.fillText(wedges.length ? 'EB' : missing, 0, 0);
  for (const [wiring, radius, hue] of [['original', .73, '#7C83FF'], ['swapped', .60, '#FFB547']]) {
    const row = activity?.[wiring]?.[step];
    ctx.lineWidth = center * .065;
    ctx.strokeStyle = '#27303d';
    ctx.beginPath(); ctx.arc(0,0,center*radius,0,tau); ctx.stroke();
    if (!row) continue;
    ctx.strokeStyle = ctx.shadowColor = hue;
    for (const [i,wedge] of wedges.entries()) {
      const prev = i ? wedges[i-1].angle : wedges.at(-1).angle-tau;
      const next = i+1 < wedges.length ? wedges[i+1].angle : wedges[0].angle+tau;
      const value = row[wedge.index];
      if (!Number.isFinite(value)) continue;
      const firing = Math.min(1,Math.sqrt(Math.max(0,value/peak)));
      ctx.shadowBlur = firing * 15;
      ctx.globalAlpha = firing;
      ctx.beginPath();
      ctx.arc(0,0,center*radius,(prev+wedge.angle-Math.PI)/2,(wedge.angle+next-Math.PI)/2);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.shadowBlur = 0;
  }
  ctx.restore();
}

function kymograph(canvas, wedges, frames, peak, wiring) {
  const layer = document.createElement('canvas');
  layer.width = canvas.width;
  layer.height = canvas.height;
  const ctx = layer.getContext('2d');
  ctx.fillStyle = colors.plot;
  ctx.fillRect(0, 0, layer.width, layer.height);
  if (!wedges.length || !frames?.length) {
    ctx.fillStyle = colors.muted;
    ctx.fillText(missing, layer.width / 2, layer.height / 2);
    return layer;
  }
  const dx = layer.width / frames.length;
  const dy = layer.height / wedges.length;
  for (const [i, wedge] of wedges.entries()) {
    for (const [time, frame] of frames.entries()) {
      ctx.fillStyle = activityColor(frame[wedge.index], peak, wiring);
      ctx.fillRect(Math.floor(time * dx), Math.floor(i * dy), Math.ceil(dx), Math.ceil(dy));
    }
  }
  return layer;
}

export async function mountWorkbench() {
  const root = document.querySelector('[data-workbench]');
  const find = name => root.querySelector(`[data-${name}]`);
  const explore = root.dataset.workbench === 'explore';
  const selector = find('case-select');
  const time = find('timeline');
  const play = find('play');
  const differenceToggle = find('difference');
  differenceToggle.addEventListener('change', paint);
  const canvas = find('heatmap');
  const families = defaultFamilies();
  const views = new Map();
  const activityLayers = new Map();
  let activeCase = 'B';
  let activity, outcomes, report, firingPeak = 1, wedges = [];
  let changes = { types: [], cells: new Map(), peak: 0 };
  let neurons = new Map();
  let selection;
  let highlighted;
  let timer;
  let startTime;
  let startStep;
  let selectedNeuron;
  let request = 0;

  const meta = await Promise.all(cases.map(id => caseFile(id, 'report')));
  for (const [i, id] of cases.entries()) {
    const report = meta[i];
    const [source,,,noise] = (report?.source_network ?? missing).split('|');
    const networks = { mcns: 'Male CNS', mcns_neuprint: 'Male CNS (neuPrint)', fafb: 'FlyWire' };
    const name = `${id}: ${networks[source] ?? source ?? missing} → ${networks[report?.target_version] ?? missing}${noise ? (Number(noise) === 0 ? ' (clean)' : ' (noisy)') : ''}`;
    const option = element('option', name);
    option.value = id;
    selector.append(option);
    if (!explore) {
      const button = element('button', null, 'card');
      button.type = 'button';
      button.value = id;
      button.append(element('h3', name), element('small', `${meta[i]?.source_network ?? missing} → ${meta[i]?.target_version ?? missing}`));
      button.addEventListener('click', () => showCase(id));
      find('cases').append(button);
    }
  }
  if (!explore) find('case-picker').hidden = true;
  selector.addEventListener('change', () => showCase(selector.value));
  for (const family of Object.keys(FAMILY_COLORS)) {
    const button = element('button', family);
    button.type = 'button';
    button.setAttribute('aria-pressed', families.has(family));
    button.addEventListener('click', () => {
      if (families.has(family)) families.delete(family);
      else families.add(family);
      button.setAttribute('aria-pressed', families.has(family));
      clearSelection();
    });
    find('families').append(button);
  }

  for (const [name, preset] of [['front', 'front'], ['top', 'top']]) {
    find(name)?.addEventListener('click', () => views.forEach(view => view.preset(preset)));
  }

  const metadata = await anatomyFile('mcns', 'neurons.json');
  neurons = new Map((metadata ?? []).map(neuron => [String(neuron.id), neuron]));
  if (explore) {
    const search = find('neuron-search');
    const options = document.querySelector('#neuron-ids');
    for (const [id, neuron] of neurons) {
      const option = element('option', neuron.type);
      option.value = id;
      options.append(option);
    }
    search.addEventListener('change', () => inspect(search.value.trim()));
  }

  for (const container of root.querySelectorAll('[data-scene]')) {
    lazyView(container, 'mcns', inspect, view => {
      views.set(container.dataset.scene, view);
      paint();
      if (selectedNeuron) view.loadDetail(selectedNeuron);
    });
  }

  canvas.addEventListener('click', event => {
    const rect = canvas.getBoundingClientRect();
    const pitch = (canvas.width - heatMargin - 2) / changes.types.length;
    const col = Math.floor(((event.clientX - rect.left) * canvas.width / rect.width - heatMargin) / pitch);
    const row = Math.floor(((event.clientY - rect.top) * canvas.height / rect.height - heatMargin) / pitch);
    if (!changes.types[row] || !changes.types[col]) return;
    find('pre').value = changes.types[row];
    find('post').value = changes.types[col];
    chooseCell();
  });
  find('pre').addEventListener('change', chooseCell);
  find('post').addEventListener('change', chooseCell);
  find('clear').addEventListener('click', clearSelection);
  time.addEventListener('input', () => {
    stop();
    paint();
  });
  for (const plot of root.querySelectorAll('[data-kymo]')) {
    plot.addEventListener('click', event => {
      const rect = plot.getBoundingClientRect();
      if (!activity?.original?.length) return;
      time.value = Math.min(Number(time.max), Math.floor((event.clientX - rect.left) / rect.width * activity.original.length));
      stop();
      paint();
    });
  }

  function tick(now) {
    startTime ??= now;
    const end = Number(time.max);
    const step = Math.min(end, startStep + Math.floor((now - startTime) * 60 / 1000));
    if (step !== Number(time.value)) {
      time.value = step;
      paint();
    }
    if (step === end) stop();
    else timer = requestAnimationFrame(tick);
  }

  function stop() {
    cancelAnimationFrame(timer);
    timer = undefined;
    play.textContent = 'Play';
  }

  play.addEventListener('click', () => {
    if (timer !== undefined) stop();
    else {
      if (time.value === time.max) time.value = 0;
      play.textContent = 'Pause';
      startStep = Number(time.value);
      startTime = undefined;
      timer = requestAnimationFrame(tick);
    }
  });
  motion.addEventListener('change', event => { if (event.matches) stop(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });

  function inspect(id) {
    const target = find('neuron-detail');
    const neuron = neurons.get(id);
    selectedNeuron = neuron ? id : undefined;
    if (!target) {
      highlighted = neuron ? new Set([id]) : undefined;
      paint();
      if (neuron) views.forEach(view => view.loadDetail(id));
      return;
    }
    if (!neuron) {
      target.textContent = missing;
      return;
    }
    find('neuron-search').value = id;
    highlighted = new Set([id]);
    selection = undefined;
    drawHeatmap(canvas, changes);
    find('cell').textContent = missing;
    paint();
    views.forEach(view => view.loadDetail(id));
  }

  function clearSelection() {
    selection = undefined;
    selectedNeuron = undefined;
    highlighted = undefined;
    if (explore) {
      find('neuron-search').value = '';
      find('neuron-detail').textContent = 'Select a neuron in the scene.';
    }
    find('cell').textContent = missing;
    drawHeatmap(canvas, changes);
    paint();
  }

  function chooseCell() {
    const source = find('pre').value;
    const target = find('post').value;
    selection = cellKey(source, target);
    selectedNeuron = undefined;
    if (explore) {
      find('neuron-search').value = '';
      find('neuron-detail').textContent = 'Select a neuron in the scene.';
    }
    const cell = changes.cells.get(selection);
    highlighted = cell?.ids;
    find('cell').textContent = cell
      ? `${source} → ${target} · net Δ ${number(cell.change, 5)} · ${number(cell.edges)} changed connections`
      : missing;
    drawHeatmap(canvas, changes, selection);
    paint();
  }

  function paint() {
    const step = Number(time.value);
    const length = activity?.original?.length;
    find('step').textContent = length ? `${step + 1} / ${length}` : missing;
    if (!explore) overlayRing(find('overlay-ring'), wedges, activity, step, firingPeak);
    for (const wiring of ['original', 'swapped']) {
      const frames = activity?.[wiring];
      const row = frames?.[step];
      const view = views.get(wiring);
      if (view) {
        const difference = differenceToggle.checked && (explore || wiring === 'swapped');
        const values = row && new Map(activity.neuron_ids.map((id, i) => {
          const value = difference ? activity.swapped[step][i] - activity.original[step][i] : Math.max(0, row[i]);
          return [String(id), value / firingPeak];
        }));
        view.color(families, highlighted, values, difference);
      }
      const ring = root.querySelector(`[data-ring="${wiring}"]`);
      if (ring) plotRing(ring, wedges, frames, step, firingPeak, wiring);
      const plot = root.querySelector(`[data-kymo="${wiring}"]`);
      const ctx = plot.getContext('2d');
      const layer = activityLayers.get(wiring);
      if (layer) ctx.drawImage(layer, 0, 0);
      if (length) {
        ctx.fillStyle = colors.ink;
        ctx.fillRect((step + 0.5) * plot.width / length, 0, 1, plot.height);
      }
    }
    if (selectedNeuron && explore) {
      const index = activity?.neuron_ids?.map(String).indexOf(selectedNeuron) ?? -1;
      const neuron = neurons.get(selectedNeuron);
      const panel = find('neuron-detail');
      // Keep links focused and clickable as the activity timeline advances.
      if (panel.querySelector('[data-profile]')?.dataset.profile !== selectedNeuron) {
        const profile = link('Neuron profile', `neuron.html?id=${encodeURIComponent(selectedNeuron)}`);
        profile.dataset.profile = selectedNeuron;
        const values = element('div');
        values.dataset.firing = '';
        panel.replaceChildren(
          element('h3', neuron.type ?? familyOf(neuron)),
          element('p', `Body ID ${selectedNeuron}`),
          values, profile, sourceButton('mcns', selectedNeuron),
        );
      }
      panel.querySelector('[data-firing]').replaceChildren(
        element('p', `Ring angle ${number(activity?.ring_angles?.[index])} rad`),
        element('p', `Original firing ${number(activity?.original?.[step]?.[index])}`),
        element('p', `Swapped firing ${number(activity?.swapped?.[step]?.[index])}`),
      );
    }
  }

  function rebuildActivityLayers() {
  for (const wiring of ['original', 'swapped']) {
    activityLayers.set(wiring, kymograph(root.querySelector(`[data-kymo="${wiring}"]`), wedges, activity?.[wiring], firingPeak, wiring));
  }
  }

  window.addEventListener('neuroos-theme', () => {
    colors = palette();
    rebuildActivityLayers();
    drawHeatmap(canvas, changes, selection);
    paint();
  });

  async function showCase(id) {
    const currentRequest = ++request;
    stop();
    activeCase = id;
    selector.value = id;
    for (const button of find('cases')?.querySelectorAll('button') ?? []) {
      button.setAttribute('aria-pressed', button.value === activeCase);
    }
    const result = await Promise.all(['activity', 'outcomes', 'report', 'diff_edges'].map(name => caseFile(id, name)));
    if (currentRequest !== request) return;
    let diff;
    [activity, outcomes, report, diff] = result;
    time.max = Math.max(0, (activity?.original?.length ?? 0) - 1);
    time.value = 0;
    play.disabled = !activity?.original?.length;
    time.disabled = play.disabled;
    firingPeak = 0;
    for (const frames of [activity?.original, activity?.swapped]) {
      for (const frame of frames ?? []) {
        for (const v of frame) if (Number.isFinite(v) && v > firingPeak) firingPeak = v;
      }
    }
    firingPeak ||= 1;
    wedges = epgWedges(activity, neurons);
    rebuildActivityLayers();
    changes = aggregateChanges(diff, neurons);
    for (const name of ['pre', 'post']) {
      find(name).replaceChildren(...changes.types.map(type => element('option', type)));
      find(name).disabled = changes.types.length === 0;
    }
    if (!explore) {
      const original = outcomes?.bump_angle_original_rad?.at(-1);
      const swapped = outcomes?.bump_angle_swapped_rad?.at(-1);
      const separation = Number.isFinite(original) && Number.isFinite(swapped)
        ? Math.abs(Math.atan2(Math.sin(swapped - original), Math.cos(swapped - original))) * 180 / Math.PI
        : null;
      find('separation').textContent = Number.isFinite(separation) ? `${number(separation, 1)}°` : missing;
      find('network').textContent = `${report?.source_network ?? missing} → ${report?.target_version ?? missing}`;
      find('failures').replaceChildren(...(outcomes?.failure_types ?? []).map((type, i) => {
        const cell = element('span', null, 'failure-cell');
        cell.title = `Trial ${i + 1}: ${type}`;
        cell.style.background = FAILURE_COLORS[type] ?? '#64748b';
        return cell;
      }));
      find('counts').textContent = outcomes?.failure_counts
        ? Object.entries(outcomes.failure_counts).map(([type, count]) => `${type} ${number(count)}`).join(' · ')
        : missing;
      find('reports').replaceChildren(...reportCards(report));
    }
    if (selectedNeuron) inspect(selectedNeuron);
    else clearSelection();
  }

  await showCase(activeCase);
  const fromURL = new URLSearchParams(location.search).get('id');
  if (explore && fromURL) inspect(fromURL);
}
