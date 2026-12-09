/**
 * Main controller for NeuroOS static 3D demo site.
 */

import { FAMILY_COLORS, loadAnatomyBundle, loadDemoCase } from './data.mjs';
import { radToDeg, renderCompassDial, renderFailureGrid, renderReportCards, wrapRad } from './charts.mjs';
import { MergedSkeletonView } from './scene3d.mjs';

const tooltip = document.getElementById('hover-tooltip');
function handleHover(neuron, x, y) {
  if (!neuron) {
    tooltip.style.display = 'none';
    return;
  }
  tooltip.textContent = `bodyId: ${neuron.id} | type: ${neuron.type || neuron.family || 'unknown'}`;
  tooltip.style.left = `${x + 12}px`;
  tooltip.style.top = `${y + 12}px`;
  tooltip.style.display = 'block';
}

function renderLegend(container) {
  container.innerHTML = Object.entries(FAMILY_COLORS)
    .filter(([k]) => k !== 'OTHER')
    .map(([fam, rgb]) => {
      const hex = `rgb(${Math.round(rgb[0] * 255)}, ${Math.round(rgb[1] * 255)}, ${Math.round(rgb[2] * 255)})`;
      return `<span class="legend-item"><span class="dot" style="background:${hex}"></span>${fam}</span>`;
    })
    .join('');
}

async function main() {
  const mcnsBundle = await loadAnatomyBundle('./data/anatomy/mcns', 'mcns-model.manifest.json', { loadRegions: true });

  // 1. Hero 3D male CNS view
  new MergedSkeletonView(document.getElementById('hero-canvas'), mcnsBundle, { onHover: handleHover });
  renderLegend(document.getElementById('hero-legend'));

  // 2. Side-by-side Original vs Swapped views
  const origView = new MergedSkeletonView(document.getElementById('orig-canvas'), mcnsBundle, { onHover: handleHover });
  const swapView = new MergedSkeletonView(document.getElementById('swap-canvas'), mcnsBundle, { onHover: handleHover });

  // 5. Wiring diff 3D view
  const diffView = new MergedSkeletonView(document.getElementById('diff-canvas'), mcnsBundle, { dimBackground: true });

  const caseSelect = document.getElementById('case-select');
  const playBtn = document.getElementById('play-btn');
  const slider = document.getElementById('step-slider');
  const stepLabel = document.getElementById('step-label');
  const origDial = document.getElementById('orig-dial');
  const swapDial = document.getElementById('swap-dial');
  const origAngleText = document.getElementById('orig-angle-text');
  const swapAngleText = document.getElementById('swap-angle-text');
  const bumpDiffText = document.getElementById('bump-diff-text');

  let currentCase = null;
  let currentStep = 0;
  let playing = false;
  let lastTick = 0;

  function applyStep(step) {
    if (!currentCase) return;
    currentStep = Math.max(0, Math.min(currentCase.activity.original.length - 1, step));
    slider.value = String(currentStep);
    stepLabel.textContent = `Step ${currentStep + 1} / ${currentCase.activity.original.length}`;

    origView.setActivity(currentCase.activity.original[currentStep], currentCase.activity.neuron_ids);
    swapView.setActivity(currentCase.activity.swapped[currentStep], currentCase.activity.neuron_ids);

    const aOrig = currentCase.outcomes.bump_angle_original_rad[currentStep];
    const aSwap = currentCase.outcomes.bump_angle_swapped_rad[currentStep];
    renderCompassDial(origDial, aOrig, '#38bdf8', 'Original');
    renderCompassDial(swapDial, aSwap, '#fbbf24', 'Swapped');
    origAngleText.textContent = Number.isFinite(aOrig) ? `${radToDeg(aOrig).toFixed(1)}°` : 'lost';
    swapAngleText.textContent = Number.isFinite(aSwap) ? `${radToDeg(aSwap).toFixed(1)}°` : 'lost';
  }

  async function selectCase(caseId) {
    currentCase = await loadDemoCase(caseId, './data/demo');
    slider.max = String(currentCase.activity.original.length - 1);

    const endIdx = currentCase.outcomes.bump_angle_original_rad.length - 1;
    const endOrig = currentCase.outcomes.bump_angle_original_rad[endIdx];
    const endSwap = currentCase.outcomes.bump_angle_swapped_rad[endIdx];
    if (Number.isFinite(endOrig) && Number.isFinite(endSwap)) {
      const diffDeg = radToDeg(wrapRad(endSwap - endOrig));
      bumpDiffText.textContent = `End difference (step ${endIdx + 1}): ${diffDeg.toFixed(2)}° (swapped − original)`;
    } else {
      bumpDiffText.textContent = `End difference (step ${endIdx + 1}): bump lost`;
    }

    renderFailureGrid(
      document.getElementById('failure-grid'),
      document.getElementById('failure-counts'),
      currentCase.outcomes.failure_types,
      currentCase.outcomes.failure_counts
    );
    diffView.setWiringDiffEdges(currentCase.diffEdges.edges);
    renderReportCards(document.getElementById('report-cards'), currentCase.report);

    applyStep(0);
  }

  function tick(ts) {
    if (!playing) return;
    if (currentCase && ts - lastTick > 100) {
      lastTick = ts;
      applyStep((currentStep + 1) % currentCase.activity.original.length);
    }
    requestAnimationFrame(tick);
  }

  playBtn.addEventListener('click', () => {
    playing = !playing;
    playBtn.textContent = playing ? 'Pause' : 'Play';
    if (playing) {
      lastTick = performance.now();
      requestAnimationFrame(tick);
    }
  });

  slider.addEventListener('input', () => {
    playing = false;
    playBtn.textContent = 'Play';
    applyStep(parseInt(slider.value, 10));
  });

  caseSelect.addEventListener('change', () => {
    selectCase(caseSelect.value);
  });

  // 7. Toggle "Show the other fly (FlyWire)"
  const toggleBtn = document.getElementById('toggle-flywire-btn');
  const flywirePanel = document.getElementById('flywire-panel');
  let flywireLoaded = false;
  toggleBtn.addEventListener('click', async () => {
    const isHidden = flywirePanel.classList.toggle('hidden');
    toggleBtn.textContent = isHidden ? 'Show the other fly (FlyWire)' : 'Hide FlyWire panel';
    if (!isHidden && !flywireLoaded) {
      flywireLoaded = true;
      const fwBundle = await loadAnatomyBundle('./data/anatomy/flywire', 'manifest.json');
      new MergedSkeletonView(document.getElementById('flywire-canvas'), fwBundle, { onHover: handleHover });
    }
  });

  await selectCase(caseSelect.value);
}

main().catch((err) => {
  console.error(err);
  const banner = document.createElement('pre');
  banner.style.color = '#fb7185';
  banner.style.padding = '1rem';
  banner.textContent = `Error loading demo site: ${err.message}`;
  document.body.prepend(banner);
});
