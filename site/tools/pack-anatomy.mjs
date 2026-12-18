// Run with Node 22 and gltfpack 1.3.0 on PATH. The source files stay intact.
import { readFile, writeFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
import { decodeSkeletonBundle, normalizeSkeletons, familyOf } from '../js/anatomy.mjs';
import { colors } from '../js/home-view.mjs';
import { skeletonPaths } from '../js/tubes.mjs';

const root = new URL('../data/anatomy/mcns/', import.meta.url);
const file = name => new URL(name, root);
const json = async name => JSON.parse(await readFile(file(name)));
const metadata = (file, bytes) => ({
  file, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex'),
});
const manifestName = 'mcns-model.manifest.json';
const manifest = await json(manifestName);
const raw = await readFile(file(manifest.bundle.file));
if (metadata('',raw).sha256 !== manifest.bundle.sha256) throw Error('Source checksum mismatch');
const skeletons = decodeSkeletonBundle(Uint8Array.from(raw).buffer, manifest.neurons);
const norm = normalizeSkeletons(skeletons.values());
const offset = norm.center.map(x => Math.round(x));
const scale = 0.05; // 3D worst case sqrt(3)*scale/2 < 0.04331 µm.
const neurons = new Map((await json('neurons.json')).map(n => [n.id,n]));
const families = Object.keys(colors);
const paths = families.map(()=>[]);
const somata = families.map(()=>[]);
const {regions} = await json('meshes/soma-regions.json');
const packPoint = p => p.map(x=>Math.round(x*16384));
// MCNS is a forest. Encode each tree in preorder with child counts, one
// orientation bit per edge and parent-relative int16 coordinate deltas.
// Separate byte planes so gzip sees long runs of zero high bytes.
const count = manifest.display_vertices;
const data = Buffer.alloc(8+7*count);
data.write('CTSKQ002');
let cursor = 0;
for (const [id, skeleton] of skeletons) {
  const {vertices,edges} = skeleton;
  const neighbors = Array.from({length:vertices.length/3},()=>[]);
  for (let i=0; i<edges.length; i+=2) {
    const a=edges[i], b=edges[i+1];
    neighbors[a].push({index:b,reverse:false});
    neighbors[b].push({index:a,reverse:true});
  }
  const seen = new Set();
  const stack = [];
  for (let root=0; root<neighbors.length; root++) {
    if (seen.has(root)) continue;
    stack.push({index:root,parent:-1});
    while (stack.length) {
      const {index,parent,reverse} = stack.pop();
      if (seen.has(index)) throw Error('Cycle in '+id);
      seen.add(index);
      const children = neighbors[index].filter(child => child.index!==parent);
      if (children.length>127) throw Error('Too many branches');
      data[8+cursor] = children.length | (reverse ? 128 : 0);
      for (let k=0; k<3; k++) {
        const q = i => Math.round((vertices[i*3+k]-offset[k])/scale);
        const delta = q(index)-(parent<0 ? 0 : q(parent));
        if (delta < -32768 || delta > 32639 || Math.abs(q(index))>32767) throw Error('int16 overflow');
        const low = 8+cursor+(1+2*k)*count;
        data[low] = delta & 255;
        data[low+count] = (delta+128)>>8;
      }
      cursor++;
      for (const child of children.reverse()) stack.push({...child,parent:index});
    }
  }
  const family = families.indexOf(familyOf(neurons.get(id)));
  if (family<0) throw Error('Missing family for '+id);
  const soma = regions[id];
  if (soma) somata[family].push(...packPoint(norm.transform(soma.center)),Math.round(soma.radius*norm.scale*16384));
  // Retain long limbs across all six families, without joining branches.
  const point = i => norm.transform(skeleton.vertices.subarray(i*3,i*3+3));
  for (const path of skeletonPaths(skeleton).paths) {
    let a = point(path[0]);
    for (let i=1; i<path.length; i++) {
      const b = point(path[i]);
      if (Math.hypot(...b.map((x,k)=>x-a[k]))<norm.scale*7) continue;
      paths[family].push(...packPoint(a),...packPoint(b));
      a = b;
    }
  }
}
if (cursor!==count) throw Error('Vertex count mismatch');
const compressed = gzipSync(data, {level:9});
manifest.compressed = {...metadata('mcns-model.ctsk.gz',compressed), scale, offset};
await writeFile(file(manifest.compressed.file),compressed);
const flywire = await json('../flywire/manifest.json');
await writeFile(file('../counts.json'),JSON.stringify({
  mcns:manifest.circuit_neurons, flywire:flywire.circuit_neurons,
})+'\n');
// Per family: line vertex and soma counts, xyz endpoints, then xyzr somata.
const preview = paths.flatMap((lines,i)=>[lines.length/3,somata[i].length/4,...lines,...somata[i]]);
const light = gzipSync(new Int16Array(preview), {level:9});
await writeFile(file('preview.bin.gz'),light);
console.log('Full bytes', compressed.length, 'Preview bytes', light.length, 'Segments',paths.map(p=>p.length/6));
for (const [name, region] of Object.entries(manifest.regions)) {
  const output = 'regions/'+name+'.glb';
  execFileSync('gltfpack', ['-i',fileURLToPath(file(region.file)), '-o',fileURLToPath(file(output)), '-cc','-noq']);
  region.meshopt = metadata(output, await readFile(file(output)));
}
await writeFile(file(manifestName), JSON.stringify(manifest,null,1)+'\n');
