import test from 'node:test';
import assert from 'node:assert/strict';
import { skeletonPaths, radiusAt, neuronTubes, DEFAULT_RADIUS_UM } from '../js/tubes.mjs';
import { normalizeSkeletons } from '../js/anatomy.mjs';
const skeleton={id:'1',packed:true,vertices:new Float32Array([0,0,0,1,0,0,2,1,0,1,1,0,5,0,0,6,0,0]),edges:new Uint32Array([0,1,1,2,1,3,4,5])};
test('paths preserve branches and disconnected components exactly',()=>{
  const {paths,joints}=skeletonPaths(skeleton);
  const edges=paths.flatMap(p=>p.slice(1).map((v,i)=>[p[i],v].sort((a,b)=>a-b).join(','))).sort();
  assert.deepEqual(edges,['0,1','1,2','1,3','4,5']);
  assert.ok(joints.includes(1));
});
test('cycles are covered once',()=>{
  const s={...skeleton,edges:new Uint32Array([0,1,1,2,2,0])};
  const {paths}=skeletonPaths(s);
  assert.equal(paths.reduce((n,p)=>n+p.length-1,0),3);
});
test('radii use valid values or explicit rendering fallback',()=>{
  assert.equal(radiusAt(skeleton,0),DEFAULT_RADIUS_UM);
  assert.equal(radiusAt({...skeleton,radii:[0.8]},0),0.8);
  assert.equal(radiusAt({...skeleton,radii:[-1]},0),0.35);
});
test('tube geometry is finite and does not mutate skeleton arrays',()=>{
  const v=[...skeleton.vertices], e=[...skeleton.edges];
  const g=neuronTubes(skeleton,normalizeSkeletons([skeleton]),6);
  assert.ok(g.index.count>0);
  assert.ok(g.getAttribute('position').array.every(Number.isFinite));
  assert.ok(g.getAttribute('normal').array.every(Number.isFinite));
  assert.deepEqual([...skeleton.vertices],v);
  assert.deepEqual([...skeleton.edges],e);
});
