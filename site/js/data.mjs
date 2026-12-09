/**
 * Data loaders and schema validators for NeuroOS static demo site.
 */

import { decodeSkeletonBundle, matchAnatomy, normalizeSkeletons, parseObjMesh } from './anatomy.mjs';

export const FAMILY_COLORS = {
  EPG: [0.22, 0.74, 0.97],     // #38bdf8 cyan
  PEN_a: [0.98, 0.75, 0.14],   // #fbbf24 amber
  PEN_b: [0.98, 0.57, 0.24],   // #fb923c orange
  PEG: [0.20, 0.83, 0.60],     // #34d399 emerald
  Delta7: [0.65, 0.55, 0.98],  // #a78bfa violet
  ER: [0.98, 0.44, 0.52],      // #fb7185 rose
  OTHER: [0.58, 0.64, 0.72],   // #94a3b8 slate
};

export const FAILURE_COLORS = {
  intact: '#34d399',
  drift: '#fbbf24',
  collapse: '#fb7185',
  runaway: '#c084fc',
};

export function validateDemoCaseSchema(bundle) {
  const { activity, outcomes, diffEdges, report } = bundle;
  if (!activity || !Array.isArray(activity.neuron_ids) || !Array.isArray(activity.original) || !Array.isArray(activity.swapped)) {
    throw new Error('Invalid activity.json schema');
  }
  if (activity.original.length !== activity.swapped.length || activity.original.length === 0) {
    throw new Error('activity.json original/swapped step mismatch');
  }
  if (!outcomes || !Array.isArray(outcomes.bump_angle_original_rad) || !Array.isArray(outcomes.bump_angle_swapped_rad) || !Array.isArray(outcomes.failure_types)) {
    throw new Error('Invalid outcomes.json schema');
  }
  if (!diffEdges || !Array.isArray(diffEdges.edges) || !Array.isArray(diffEdges.columns)) {
    throw new Error('Invalid diff_edges.json schema');
  }
  if (!report || !report.sections || !report.sections.wiring_difference || !report.sections.drift_prediction || !report.sections.bump_loss_early_warning || !report.sections.failure_type_simulation) {
    throw new Error('Invalid report.json schema');
  }
  return bundle;
}

export async function loadAnatomyBundle(baseUrl, manifestFilename = 'manifest.json', { loadRegions = false } = {}) {
  const [manifestResp, neuronsResp] = await Promise.all([
    fetch(`${baseUrl}/${manifestFilename}`),
    fetch(`${baseUrl}/neurons.json`),
  ]);
  if (!manifestResp.ok) throw new Error(`Failed to fetch ${baseUrl}/${manifestFilename}: ${manifestResp.status}`);
  if (!neuronsResp.ok) throw new Error(`Failed to fetch ${baseUrl}/neurons.json: ${neuronsResp.status}`);

  const manifest = await manifestResp.json();
  const neurons = await neuronsResp.json();
  const matched = matchAnatomy(manifest, neurons);

  const ctskResp = await fetch(`${baseUrl}/${manifest.bundle.file}`);
  if (!ctskResp.ok) throw new Error(`Failed to fetch ${baseUrl}/${manifest.bundle.file}: ${ctskResp.status}`);
  const buffer = await ctskResp.arrayBuffer();

  const skeletons = decodeSkeletonBundle(buffer, matched);
  const norm = normalizeSkeletons(skeletons.values());
  const neuronsById = new Map(neurons.map((n) => [String(n.id), n]));

  const regions = [];
  if (loadRegions && manifest.regions) {
    const regionEntries = Object.entries(manifest.regions);
    const texts = await Promise.all(
      regionEntries.map(async ([name, info]) => {
        const resp = await fetch(`${baseUrl}/${info.file}`);
        if (!resp.ok) return [name, null];
        return [name, await resp.text()];
      })
    );
    for (const [name, text] of texts) {
      if (text) {
        regions.push({ name, positions: parseObjMesh(text, norm.transform) });
      }
    }
  }

  return { manifest, neurons, neuronsById, matched, skeletons, norm, regions };
}

export async function loadDemoCase(caseId, basePath = './data/demo') {
  const dir = `${basePath}/${caseId}`;
  const [actR, outR, diffR, repR] = await Promise.all([
    fetch(`${dir}/activity.json`),
    fetch(`${dir}/outcomes.json`),
    fetch(`${dir}/diff_edges.json`),
    fetch(`${dir}/report.json`),
  ]);
  for (const [name, r] of [['activity.json', actR], ['outcomes.json', outR], ['diff_edges.json', diffR], ['report.json', repR]]) {
    if (!r.ok) throw new Error(`Missing demo file ${dir}/${name} (HTTP ${r.status})`);
  }
  const [activity, outcomes, diffEdges, report] = await Promise.all([
    actR.json(),
    outR.json(),
    diffR.json(),
    repR.json(),
  ]);
  return validateDemoCaseSchema({ activity, outcomes, diffEdges, report });
}
