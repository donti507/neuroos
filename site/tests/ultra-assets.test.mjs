import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import * as THREE from '../vendor/three.module.js';
import { MeshoptDecoder } from '../vendor/addons/libs/meshopt_decoder.module.js';
import { inspectDetailAlignment, maxTriangleEdge } from '../js/ultra-alignment.mjs';

const root=new URL('../data/anatomy/mcns/',import.meta.url);
const manifest=JSON.parse(await readFile(new URL('meshes/manifest.json',root)));
await MeshoptDecoder.ready;

// Decode shipped meshopt buffers directly (no browser, no WebGL).
// Retain the glTF accessor layout and genuine child quantization transform.
async function mesh(path,id,expectedSha) {
  const b=await readFile(new URL(path,root));
  if(expectedSha) assert.equal(createHash('sha256').update(b).digest('hex'),expectedSha);
  assert.equal(b.toString('ascii',0,4),'glTF');
  const n=b.readUInt32LE(12),j=JSON.parse(b.toString('utf8',20,20+n));
  const top=id ? j.nodes.find(x=>x.name===id) : j.nodes[j.scenes[j.scene].nodes[0]];
  assert.ok(top,'named neuron exists');
  const child=top.children ? j.nodes[top.children[0]] : top;
  const p=j.meshes[child.mesh].primitives[0];
  const decode=accessor=>{
    const a=j.accessors[accessor],v=j.bufferViews[a.bufferView],e=v.extensions.EXT_meshopt_compression;
    const out=new Uint8Array(e.count*e.byteStride);
    MeshoptDecoder.decodeGltfBuffer(out,e.count,e.byteStride,b.subarray(28+n+e.byteOffset,28+n+e.byteOffset+e.byteLength),e.mode,e.filter);
    return {a,v,out:new DataView(out.buffer)};
  };
  const pos=decode(p.attributes.POSITION),idx=decode(p.indices);
  const vertices=new Float32Array(pos.a.count*3),indices=new Uint32Array(idx.a.count);
  for(let i=0;i<pos.a.count;i++) for(let k=0;k<3;k++){
    const offset=(pos.a.byteOffset??0)+i*pos.v.byteStride;
    assert.ok(pos.a.componentType===5126||pos.a.componentType===5123);
    vertices[i*3+k]=pos.a.componentType===5126 ? pos.out.getFloat32(offset+4*k,true) : pos.out.getUint16(offset+2*k,true);
  }
  for(let i=0;i<indices.length;i++){
    assert.ok(idx.a.componentType===5123||idx.a.componentType===5125);
    const stride=idx.a.componentType===5123?2:4,offset=(idx.a.byteOffset??0)+i*stride;
    indices[i]=stride===2 ? idx.out.getUint16(offset,true) : idx.out.getUint32(offset,true);
    assert.ok(indices[i]<pos.a.count);
  }
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.BufferAttribute(vertices,3));
  g.setIndex(new THREE.BufferAttribute(indices,1));
  const result=new THREE.Mesh(g);
  if(child.translation) result.position.fromArray(child.translation);
  if(child.scale) result.scale.fromArray(child.scale);
  if(child.rotation) result.quaternion.fromArray(child.rotation);
  return result;
}
test('real 14507: rebuilt ultra and HD both align with the overview',async()=>{
 const id='14507',entry=manifest.hd.files.EPG;
 const metadata=JSON.parse(await readFile(new URL('meshes_ultra/manifest.json',root)));
 assert.ok(entry.ids.includes(id));
 const [coarse,hd,ultra]=await Promise.all([
   mesh('meshes/'+manifest.file,id,manifest.sha256),
   mesh('meshes/'+entry.file,id,entry.sha256),
   mesh('meshes_ultra/ultra/'+id+'.glb',null,metadata.overrides[id].sha256)
 ]);
 const group=new THREE.Group();group.position.set(-2,-3,-4);group.scale.setScalar(.01);group.add(coarse,hd,ultra);
 for(const candidate of [ultra,hd]){
   const result=inspectDetailAlignment(candidate,coarse);
   assert.ok(result.overlap>.9,JSON.stringify(result));
   assert.ok(result.accepted && result.edgeRatio<1,JSON.stringify(result));
 }
 assert.ok(ultra.geometry.index.count>hd.geometry.index.count);
 assert.ok(hd.geometry.index.count>coarse.geometry.index.count);
});

test('reject a spiked ultra surface and validate the matching HD fallback',async()=>{
 const id='10539',entry=Object.values(manifest.hd.files).find(e=>e.ids.includes(id));
 const [coarse,hd,ultra]=await Promise.all([
   mesh('meshes/'+manifest.file,id,manifest.sha256),
   mesh('meshes/'+entry.file,id,entry.sha256),
   mesh('meshes_ultra/ultra/'+id+'.glb',null)
 ]);
 assert.equal(inspectDetailAlignment(ultra,coarse).accepted,false);
 assert.ok(maxTriangleEdge(ultra)>3*maxTriangleEdge(coarse));
 assert.ok(inspectDetailAlignment(hd,coarse).accepted);
});
