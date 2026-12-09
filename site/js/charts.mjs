/**
 * 2D SVG/DOM renderers for compass dials, failure grid, and report cards.
 */

import { FAILURE_COLORS } from './data.mjs';

export function wrapRad(angle) {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

export function radToDeg(rad) {
  return (rad * 180) / Math.PI;
}

export function fmtSig3(val) {
  if (val === null || val === undefined) return 'n/a';
  if (typeof val === 'number') {
    if (!Number.isFinite(val)) return 'nan';
    return Number(val.toPrecision(3)).toString();
  }
  return String(val);
}

export function renderCompassDial(svgEl, angleRad, color, labelText) {
  const cx = 64;
  const cy = 64;
  const r = 48;
  const valid = Number.isFinite(angleRad);
  const x2 = valid ? cx + r * Math.cos(angleRad - Math.PI / 2) : cx;
  const y2 = valid ? cy + r * Math.sin(angleRad - Math.PI / 2) : cy;
  const degText = valid ? `${radToDeg(angleRad).toFixed(1)}°` : 'lost';

  svgEl.innerHTML = `
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="#0f172a" stroke="#334155" stroke-width="2" />
    <line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy - r + 6}" stroke="#64748b" stroke-width="1.5" />
    <line x1="${cx + r}" y1="${cy}" x2="${cx + r - 6}" y2="${cy}" stroke="#64748b" stroke-width="1.5" />
    <line x1="${cx}" y1="${cy + r}" x2="${cx}" y2="${cy + r - 6}" stroke="#64748b" stroke-width="1.5" />
    <line x1="${cx - r}" y1="${cy}" x2="${cx - r + 6}" y2="${cy}" stroke="#64748b" stroke-width="1.5" />
    ${valid ? `<line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${color}" stroke-width="3.5" stroke-linecap="round" />` : ''}
    <circle cx="${cx}" cy="${cy}" r="4" fill="${color}" />
    <text x="${cx}" y="${cy + 26}" text-anchor="middle" fill="#e2e8f0" font-size="11" font-family="monospace">${degText}</text>
    <text x="${cx}" y="124" text-anchor="middle" fill="#94a3b8" font-size="10">${labelText}</text>
  `;
}

export function renderFailureGrid(containerEl, countsEl, failureTypes, failureCounts) {
  containerEl.innerHTML = '';
  failureTypes.forEach((ft, idx) => {
    const cell = document.createElement('div');
    cell.className = 'failure-cell';
    cell.style.backgroundColor = FAILURE_COLORS[ft] || '#64748b';
    const deg = (-180 + (idx * 360) / failureTypes.length).toFixed(1);
    cell.title = `Start ${idx} (${deg}°): ${ft}`;
    containerEl.appendChild(cell);
  });

  countsEl.innerHTML = Object.entries(failureCounts)
    .map(
      ([k, v]) =>
        `<span class="count-pill"><span class="dot" style="background:${FAILURE_COLORS[k] || '#64748b'}"></span>${k}: <strong>${v}</strong></span>`
    )
    .join('');
}

const VALIDATED_RANGES = {
  wiring_difference: 'Measurement (Fix A depth-matched)',
  drift_prediction: 'Validated: noise_level == 0.0 and scale <= 0.02',
  bump_loss_early_warning: 'Validated: noise_level == 0.5 or p3_networks.csv set B',
  failure_type_simulation: 'Measurement (200-step settled-ring amplitude check)',
};

export function renderReportCards(containerEl, report) {
  const s = report.sections;
  const cards = [
    {
      key: 'wiring_difference',
      title: '1. Wiring Difference',
      sec: s.wiring_difference,
      value: `excess = ${fmtSig3(s.wiring_difference.excess_mean)} (floor ${fmtSig3(s.wiring_difference.noise_floor_mean)})`,
    },
    {
      key: 'drift_prediction',
      title: '2. Drift Prediction (H1)',
      sec: s.drift_prediction,
      value: `median |Δθ| = ${fmtSig3(s.drift_prediction.median_abs_change_rad)} rad, max = ${fmtSig3(s.drift_prediction.max_abs_change_rad)} rad (valid ${fmtSig3(s.drift_prediction.valid_fraction * 100)}%)`,
    },
    {
      key: 'bump_loss_early_warning',
      title: '3. Bump-Loss Early Warning (P3)',
      sec: s.bump_loss_early_warning,
      value: `median P(loss) = ${fmtSig3(s.bump_loss_early_warning.median_prob_any_loss)}, frac > 0.5 = ${fmtSig3(s.bump_loss_early_warning.fraction_gt_0_5)}`,
    },
    {
      key: 'failure_type_simulation',
      title: '4. Failure Type (200-Step Sim)',
      sec: s.failure_type_simulation,
      value: `intact ${s.failure_type_simulation.counts.intact} / drift ${s.failure_type_simulation.counts.drift} / collapse ${s.failure_type_simulation.counts.collapse} / runaway ${s.failure_type_simulation.counts.runaway}`,
    },
  ];

  containerEl.innerHTML = cards
    .map(({ key, title, sec, value }) => {
      const badgeClass =
        sec.label === 'VERIFIED'
          ? 'badge-verified'
          : sec.label === 'NEGATIVE'
          ? 'badge-negative'
          : 'badge-experimental';
      const reasonHtml = sec.reason ? `<p class="card-reason">${sec.reason}</p>` : '';
      return `
        <article class="report-card">
          <div class="card-head">
            <h3>${title}</h3>
            <span class="status-badge ${badgeClass}">${sec.label}</span>
          </div>
          <p class="card-value">${value}</p>
          <p class="card-range">${VALIDATED_RANGES[key]}</p>
          ${reasonHtml}
          <p class="card-meta">${sec.disclaimer}</p>
        </article>
      `;
    })
    .join('');
}

export function renderNeuronSparkline(svgEl, origSeries, swapSeries) {
  const w = 280;
  const h = 84;
  const pad = 6;
  const n = Math.min(origSeries.length, swapSeries.length);
  if (!n) {
    svgEl.innerHTML = '';
    return;
  }
  let maxV = 0.2;
  for (let i = 0; i < n; i++) {
    if (origSeries[i] > maxV) maxV = origSeries[i];
    if (swapSeries[i] > maxV) maxV = swapSeries[i];
  }
  const toPath = (arr) =>
    arr
      .slice(0, n)
      .map((v, i) => {
        const x = pad + (i / Math.max(1, n - 1)) * (w - 2 * pad);
        const y = h - pad - (Math.max(0, v) / maxV) * (h - 2 * pad);
        return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');

  svgEl.innerHTML = `
    <rect x="0" y="0" width="${w}" height="${h}" rx="6" fill="#090d16" stroke="#1e293b" />
    <path d="${toPath(origSeries)}" fill="none" stroke="#6366f1" stroke-width="1.8" />
    <path d="${toPath(swapSeries)}" fill="none" stroke="#fbbf24" stroke-width="1.8" />
  `;
}
