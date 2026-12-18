/**
 * Data loaders and schema validators for NeuroOS static demo site.
 */

import { inflate } from './gzip.mjs';
import { decodeQuantizedSkeletons, decodeSkeletonBundle, matchAnatomy, normalizeSkeletons, parseObjMesh } from './anatomy.mjs';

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

  const compressed = manifest.compressed && typeof DecompressionStream !== 'undefined';
  const file = (compressed ? manifest.compressed : manifest.bundle).file;
  const response = await fetch(`${baseUrl}/${file}`);
  if (!response.ok) throw Error('Failed to fetch '+file);
  const skeletons = compressed
    ? decodeQuantizedSkeletons(await inflate(response),manifest)
    : decodeSkeletonBundle(await response.arrayBuffer(),matched);
  const norm = normalizeSkeletons(skeletons.values());
  const neuronsById = new Map(neurons.map((n) => [String(n.id), n]));

  const regions = [];
  if (loadRegions && manifest.regions) {
    await Promise.all(Object.entries(manifest.regions).map(async ([name,info]) => {
      const file = info.meshopt?.file ?? info.file;
      const response = await fetch(`${baseUrl}/${file}`);
      if (!response.ok) return;
      if (!info.meshopt) {
        regions.push({name,positions:parseObjMesh(await response.text(),norm.transform)});
        return;
      }
      const [{GLTFLoader},{MeshoptDecoder}] = await Promise.all([
        import('../vendor/addons/loaders/GLTFLoader.js'),
        import('../vendor/addons/libs/meshopt_decoder.module.js'),
      ]);
      const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
      const {scene} = await loader.parseAsync(await response.arrayBuffer(),baseUrl+'/');
      scene.updateMatrixWorld(true);
      scene.traverse(child => {
        if (!child.isMesh) return;
        const g = child.geometry.index ? child.geometry.toNonIndexed() : child.geometry.clone();
        g.applyMatrix4(child.matrixWorld);
        g.translate(...norm.center.map(x=>-x));
        g.scale(norm.scale,norm.scale,norm.scale);
        regions.push({name,positions:g.attributes.position.array});
      });
    }));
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
