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
    <rect x="0" y="0" width="${w}" height="${h}" rx="6" fill="var(--plot)" stroke="var(--line)" />
    <path d="${toPath(origSeries)}" fill="none" stroke="var(--accent)" stroke-width="1.8" />
    <path d="${toPath(swapSeries)}" fill="none" stroke="var(--warm)" stroke-width="1.8" />
  `;
}
