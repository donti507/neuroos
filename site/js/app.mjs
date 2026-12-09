/**
 * Main controller for NeuroOS v2 3D demo site:
 * Hero (bloom + auto-rotate), Scroll Story (5 steps), Difference View,
 * Click-a-neuron Inspector + Hover partner highlight, and Explore the data.
 */

import { FAMILIES } from './anatomy.mjs';
import { FAMILY_COLORS, loadAnatomyBundle, loadDemoCase } from './data.mjs';
import {
  radToDeg,
  renderCompassDial,
  renderFailureGrid,
  renderNeuronSparkline,
  renderReportCards,
  wrapRad,
} from './charts.mjs';
import { MergedSkeletonView } from './scene3d.mjs';

const tooltip = document.getElementById('hover-tooltip');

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

  let currentCase = null;
  let currentStep = 0;
  let latestStep = 0;
  let latestEdges = null;
  let playing = false;
  let diffMode = false;
  let lastTick = 0;
  let partnerIndex = new Map();

  function buildPartnerIndex(edges) {
    const idx = new Map();
    for (const [preId, postId, oldW, newW] of edges || []) {
      const dw = newW - oldW;
      const a = String(preId);
      const b = String(postId);
      if (!idx.has(a)) idx.set(a, []);
      if (!idx.has(b)) idx.set(b, []);
      idx.get(a).push({ id: b, dir: 'out', dw, absDw: Math.abs(dw) });
      idx.get(b).push({ id: a, dir: 'in', dw, absDw: Math.abs(dw) });
    }
    for (const list of idx.values()) {
      list.sort((x, y) => y.absDw - x.absDw);
    }
    return idx;
  }

  // Click-a-neuron inspector
  const inspDrawer = document.getElementById('neuron-inspector');
  const inspType = document.getElementById('insp-type');
  const inspId = document.getElementById('insp-id');
  const inspSpark = document.getElementById('insp-sparkline');
  const inspNeuprint = document.getElementById('insp-neuprint');
  const inspCodex = document.getElementById('insp-codex');
  const inspPartners = document.getElementById('insp-partners');
  document.getElementById('insp-close').addEventListener('click', () => {
    inspDrawer.classList.add('hidden');
  });

  function openNeuronInspector(neuron) {
    if (!neuron) return;
    const bid = String(neuron.id);
    inspType.textContent = neuron.type || neuron.family || 'unknown';
    inspId.textContent = `bodyId: ${bid}`;
    inspNeuprint.href = `https://neuprint.janelia.org/results?dataset=male-cns:v1.0&qt=findneurons&qr%5B0%5D%5Bcode%5D=fn&qr%5B0%5D%5Bpm%5D%5BbodyIds%5D=${encodeURIComponent(bid)}`;
    inspCodex.href = `https://codex.flywire.ai/app/search?q=${encodeURIComponent(bid)}`;

    if (currentCase) {
      const nIdx = currentCase.activity.neuron_ids.indexOf(bid);
      if (nIdx >= 0) {
        const origSeries = currentCase.activity.original.map((row) => row[nIdx]);
        const swapSeries = currentCase.activity.swapped.map((row) => row[nIdx]);
        renderNeuronSparkline(inspSpark, origSeries, swapSeries);
      }
    }

    const partners = (partnerIndex.get(bid) || []).slice(0, 6);
    inspPartners.innerHTML = partners.length
      ? partners
          .map((p) => {
            const pInfo = mcnsBundle.neuronsById.get(p.id);
            const pType = pInfo?.type || 'unknown';
            const sign = p.dw >= 0 ? '+' : '';
            return `<li>${p.dir === 'out' ? '→' : '←'} ${p.id} (${pType}) Δw=${sign}${p.dw.toFixed(4)}</li>`;
          })
          .join('')
      : '<li>No changed edges in current diff</li>';

    inspDrawer.classList.remove('hidden');
  }

  function makeHoverHandler(getView) {
    let lastHovered = null;
    return (neuron, x, y) => {
      if (!neuron) {
        tooltip.style.display = 'none';
        if (lastHovered !== null) {
          lastHovered = null;
          const v = getView();
          if (v && v === heroView) v.colorByType();
        }
        return;
      }
      tooltip.textContent = `bodyId: ${neuron.id} | type: ${neuron.type || neuron.family || 'unknown'}`;
      tooltip.style.left = `${x + 12}px`;
      tooltip.style.top = `${y + 12}px`;
      tooltip.style.display = 'block';

      if (lastHovered !== neuron.id) {
        lastHovered = neuron.id;
        const v = getView();
        if (v && v === heroView) {
          const topIds = (partnerIndex.get(String(neuron.id)) || []).slice(0, 12).map((p) => p.id);
          v.highlightPartners(neuron.id, topIds);
        }
      }
    };
  }

  // 1. Hero 3D male CNS view (bloom + autoRotate)
  let heroView = null;
  heroView = new MergedSkeletonView(document.getElementById('hero-canvas'), mcnsBundle, {
    useBloom: true,
    autoRotate: true,
    lineWidth: 2.0,
    onHover: makeHoverHandler(() => heroView),
    onClick: openNeuronInspector,
  });
  renderLegend(document.getElementById('hero-legend'));

  function makeLazyView(container, options, onReady) {
    let instance = null;
    const obs = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting) && !instance) {
          obs.disconnect();
          instance = new MergedSkeletonView(container, mcnsBundle, {
            ...options,
            onHover: makeHoverHandler(() => instance),
            onClick: openNeuronInspector,
          });
          if (onReady) onReady(instance);
        }
      },
      { rootMargin: '150px' }
    );
    obs.observe(container);
    return () => instance;
  }

  // 3. Sticky Scroll Story 3D view
  let storyView = null;
  const storyContainer = document.getElementById('story-canvas');
  const getStoryView = makeLazyView(storyContainer, { useBloom: true, lineWidth: 2.0 }, (v) => {
    storyView = v;
    activateStoryStep(activeStoryStep);
  });

  // Explore 3D views
  function sharedFrameMax(stepIdx) {
    if (!currentCase) return 0.5;
    const o = currentCase.activity.original[stepIdx];
    const s = currentCase.activity.swapped[stepIdx];
    let m = 0.01;
    for (let i = 0; i < o.length; i++) if (o[i] > m) m = o[i];
    for (let i = 0; i < s.length; i++) if (s[i] > m) m = s[i];
    return m;
  }

  function renderExploreCanvases() {
    if (!currentCase) return;
    const oRow = currentCase.activity.original[latestStep];
    const sRow = currentCase.activity.swapped[latestStep];
    const ids = currentCase.activity.neuron_ids;
    const fMax = sharedFrameMax(latestStep);
    getOrigView()?.setActivity(oRow, ids, fMax);
    if (diffMode) {
      getSwapView()?.setDifference(oRow, sRow, ids);
    } else {
      getSwapView()?.setActivity(sRow, ids, fMax);
    }
  }

  const getOrigView = makeLazyView(document.getElementById('orig-canvas'), {}, () => renderExploreCanvases());
  const getSwapView = makeLazyView(document.getElementById('swap-canvas'), {}, () => renderExploreCanvases());
  const getDiffView = makeLazyView(document.getElementById('diff-canvas'), { dimBackground: true }, (v) => {
    if (latestEdges) v.setWiringDiffEdges(latestEdges);
  });

  // Story step controller
  const storySteps = Array.from(document.querySelectorAll('.story-step'));
  const storyPill = document.getElementById('story-pill');
  const storyMetric = document.getElementById('story-metric');
  const storyReportPreview = document.getElementById('story-report-preview');
  let activeStoryStep = 'a';
  let storyTimer = null;

  function clearStoryTimer() {
    if (storyTimer) {
      clearInterval(storyTimer);
      storyTimer = null;
    }
  }

  function activateStoryStep(stepKey) {
    activeStoryStep = stepKey;
    clearStoryTimer();
    storySteps.forEach((el) => el.classList.toggle('active', el.dataset.step === stepKey));
    storyReportPreview.classList.toggle('hidden', stepKey !== 'e');

    const v = getStoryView();
    if (!v) return;
    v.setWiringDiffEdges(null);

    if (stepKey === 'a') {
      storyPill.textContent = 'Step a · Compass cell types';
      v.setCameraPreset([0, 0.3, 3.25], [0, 0, 0]);
      let idx = 0;
      const cycle = () => {
        const fam = FAMILIES[idx % FAMILIES.length];
        storyMetric.textContent = `Highlighting: ${fam}`;
        v.highlightFamily(fam);
        idx += 1;
      };
      cycle();
      if (!v._slowRenderer) {
        storyTimer = setInterval(cycle, 1100);
      }
    } else if (stepKey === 'b') {
      storyPill.textContent = 'Step b · Top-down EB heading bump';
      v.setCameraPreset([0, 2.55, 0.35], [0, 0, 0]);
      if (currentCase) {
        let s = 0;
        const stepB = () => {
          const fMax = sharedFrameMax(s);
          v.setActivity(currentCase.activity.original[s], currentCase.activity.neuron_ids, fMax);
          const ang = currentCase.outcomes.bump_angle_original_rad[s];
          storyMetric.textContent = `Step ${s + 1}/200 · Original bump: ${Number.isFinite(ang) ? radToDeg(ang).toFixed(1) + '°' : 'lost'}`;
          s = (s + 8) % currentCase.activity.original.length;
        };
        stepB();
        if (!v._slowRenderer) {
          storyTimer = setInterval(stepB, 140);
        }
      }
    } else if (stepKey === 'c') {
      storyPill.textContent = 'Step c · Swapped FlyWire edges';
      v.setCameraPreset([0, 0.35, 3.1], [0, 0, 0]);
      v.colorByType();
      if (latestEdges) v.setWiringDiffEdges(latestEdges);
      storyMetric.textContent = `${currentCase ? currentCase.diffEdges.n_changed : 0} changed edges (top 200 shown: red = stronger, blue = weaker)`;
    } else if (stepKey === 'd') {
      storyPill.textContent = 'Step d · Bump drift (Swapped − Original)';
      v.setCameraPreset([0, 1.8, 2.2], [0, 0, 0]);
      if (currentCase) {
        let s = 199;
        const stepD = () => {
          v.setDifference(currentCase.activity.original[s], currentCase.activity.swapped[s], currentCase.activity.neuron_ids);
          const aO = currentCase.outcomes.bump_angle_original_rad[s];
          const aS = currentCase.outcomes.bump_angle_swapped_rad[s];
          const d = Number.isFinite(aO) && Number.isFinite(aS) ? `${radToDeg(wrapRad(aS - aO)).toFixed(2)}°` : 'lost';
          storyMetric.textContent = `Step ${s + 1}/200 · Drift Δθ: ${d}`;
          s = (s + 8) % currentCase.activity.original.length;
        };
        stepD();
        if (!v._slowRenderer) {
          storyTimer = setInterval(stepD, 140);
        }
      }
    } else if (stepKey === 'e') {
      storyPill.textContent = 'Step e · Audited NeuroOS report';
      v.setCameraPreset([0, 0.3, 3.25], [0, 0, 0]);
      v.colorByType();
      storyMetric.textContent = 'VERIFIED vs EXPERIMENTAL labels from report.json';
      if (currentCase) {
        renderReportCards(storyReportPreview, currentCase.report);
        for (const card of storyReportPreview.querySelectorAll('.report-card')) {
          card.classList.add('fly-in');
        }
      }
    }
  }

  const stepObs = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (e.isIntersecting) {
          activateStoryStep(e.target.dataset.step);
          break;
        }
      }
    },
    { threshold: 0.6 }
  );
  storySteps.forEach((el) => {
    stepObs.observe(el);
    el.addEventListener('click', () => activateStoryStep(el.dataset.step));
  });

  // Explore controls
  const caseSelect = document.getElementById('case-select');
  const rawCaseText = document.getElementById('raw-case-id');
  const playBtn = document.getElementById('play-btn');
  const diffModeBtn = document.getElementById('diff-mode-btn');
  const swapPanelTitle = document.getElementById('swap-panel-title');
  const slider = document.getElementById('step-slider');
  const stepLabel = document.getElementById('step-label');
  const origDial = document.getElementById('orig-dial');
  const swapDial = document.getElementById('swap-dial');
  const origAngleText = document.getElementById('orig-angle-text');
  const swapAngleText = document.getElementById('swap-angle-text');
  const bumpDiffText = document.getElementById('bump-diff-text');

  function applyStep(step) {
    if (!currentCase) return;
    currentStep = Math.max(0, Math.min(currentCase.activity.original.length - 1, step));
    latestStep = currentStep;
    slider.value = String(currentStep);
    stepLabel.textContent = `Step ${currentStep + 1} / ${currentCase.activity.original.length}`;

    renderExploreCanvases();

    const aOrig = currentCase.outcomes.bump_angle_original_rad[currentStep];
    const aSwap = currentCase.outcomes.bump_angle_swapped_rad[currentStep];
    renderCompassDial(origDial, aOrig, '#6366f1', 'Original');
    renderCompassDial(swapDial, aSwap, '#fbbf24', 'Swapped');
    origAngleText.textContent = Number.isFinite(aOrig) ? `${radToDeg(aOrig).toFixed(1)}°` : 'lost';
    swapAngleText.textContent = Number.isFinite(aSwap) ? `${radToDeg(aSwap).toFixed(1)}°` : 'lost';
  }

  async function selectCase(caseId) {
    currentCase = await loadDemoCase(caseId, './data/demo');
    slider.max = String(currentCase.activity.original.length - 1);
    rawCaseText.textContent = `${currentCase.activity.source_network} → ${currentCase.activity.target_version} (scale=${currentCase.activity.scale})`;

    latestEdges = currentCase.diffEdges.edges;
    partnerIndex = buildPartnerIndex(latestEdges);
    getDiffView()?.setWiringDiffEdges(latestEdges);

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
    renderReportCards(document.getElementById('report-cards'), currentCase.report);
    applyStep(0);
    if (storyView) activateStoryStep(activeStoryStep);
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

  diffModeBtn.addEventListener('click', () => {
    diffMode = !diffMode;
    diffModeBtn.classList.toggle('active-toggle', diffMode);
    diffModeBtn.textContent = diffMode ? 'Difference View: On' : 'Difference View: Off';
    swapPanelTitle.textContent = diffMode
      ? 'Difference View (Swapped − Original: red = more, blue = less)'
      : 'FlyWire wiring swapped in';
    renderExploreCanvases();
  });

  slider.addEventListener('input', () => {
    playing = false;
    playBtn.textContent = 'Play';
    applyStep(parseInt(slider.value, 10));
  });

  caseSelect.addEventListener('change', () => selectCase(caseSelect.value));

  // Lazy-load FlyWire
  const toggleBtn = document.getElementById('toggle-flywire-btn');
  const flywirePanel = document.getElementById('flywire-panel');
  const flywireCanvas = document.getElementById('flywire-canvas');
  let flywireLoaded = false;
  let flywireView = null;
  toggleBtn.addEventListener('click', async () => {
    const isHidden = flywirePanel.classList.toggle('hidden');
    toggleBtn.textContent = isHidden ? 'Show the other fly (FlyWire)' : 'Hide FlyWire panel';
    if (!isHidden && !flywireLoaded) {
      flywireLoaded = true;
      toggleBtn.disabled = true;
      toggleBtn.textContent = 'Loading FlyWire (433 neurons)...';
      try {
        const fwBundle = await loadAnatomyBundle('./data/anatomy/flywire', 'manifest.json');
        flywireView = new MergedSkeletonView(flywireCanvas, fwBundle, {
          onHover: makeHoverHandler(() => flywireView),
          onClick: openNeuronInspector,
        });
        toggleBtn.textContent = 'Hide FlyWire panel';
      } catch (err) {
        flywireLoaded = false;
        flywireCanvas.textContent = `Error loading FlyWire: ${err.message}`;
        toggleBtn.textContent = 'Show the other fly (FlyWire)';
      } finally {
        toggleBtn.disabled = false;
      }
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
