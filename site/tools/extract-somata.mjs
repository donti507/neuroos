// Run from any directory with Node to regenerate the display regions for this
// meshopt/quantized Male CNS bundle. Values are in source micrometers.
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { MeshoptDecoder } from '../vendor/addons/libs/meshopt_decoder.module.js';
import { decodeSkeletonBundle } from '../js/anatomy.mjs';
import { somaRegion } from './soma.mjs';

const base = new URL('../data/anatomy/mcns/', import.meta.url);
const read = file => readFile(new URL(file, base));
const manifest = JSON.parse(await read('mcns-model.manifest.json'));
const skeletons = decodeSkeletonBundle(Uint8Array.from(await read(manifest.bundle.file)).buffer, manifest.neurons);
const mesh = JSON.parse(await read('meshes/manifest.json'));
const glb = await read('meshes/' + mesh.file);
if (createHash('sha256').update(glb).digest('hex') !== mesh.sha256) throw Error('Mesh checksum mismatch');
const jsonEnd = 20 + glb.readUInt32LE(12);
const doc = JSON.parse(glb.subarray(20, jsonEnd));
const binary = glb.subarray(jsonEnd + 8);
await MeshoptDecoder.ready;
const views = doc.bufferViews.map(view => {
  const ext = view.extensions.EXT_meshopt_compression;
  const data = new Uint8Array(ext.count * ext.byteStride);
  MeshoptDecoder.decodeGltfBuffer(data, ext.count, ext.byteStride,
    binary.subarray(ext.byteOffset, ext.byteOffset + ext.byteLength), ext.mode, ext.filter);
  return new DataView(data.buffer);
});
function unpack(index, dimensions) {
  const a = doc.accessors[index];
  if (a.componentType !== 5123) throw Error('Expected unsigned short accessor');
  const view = views[a.bufferView];
  const stride = doc.bufferViews[a.bufferView].byteStride ?? dimensions*2;
  return Float64Array.from({ length: a.count * dimensions }, (_, i) =>
    view.getUint16((a.byteOffset ?? 0) + Math.floor(i/dimensions)*stride + i%dimensions*2, true));
}
const regions = {};
for (const parent of doc.nodes.filter(node => skeletons.has(node.name))) {
  const node = doc.nodes[parent.children[0]];
  const primitive = doc.meshes[node.mesh].primitives[0];
  const positions = unpack(primitive.attributes.POSITION, 3).map((value, i) =>
    value * node.scale[i%3] + node.translation[i%3]);
  const region = somaRegion(skeletons.get(parent.name).vertices, positions, unpack(primitive.indices, 1));
  if (region) regions[parent.name] = region;
}
await writeFile(new URL('meshes/soma-regions.json', base), JSON.stringify({ sha256: mesh.sha256, regions })+'\n');
