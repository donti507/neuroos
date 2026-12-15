import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../vendor/three.module.js';
import { smoothNeuronGeometry, FrameBudget } from '../js/surface-quality.mjs';
test('smooth normals retain triangle positions and preserve a sharp crease',()=>{
  const geometry=new THREE.BufferGeometry();
  geometry.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0,1,0,0,0,1,0,0,0,1],3));
  geometry.setIndex([0,1,2,0,3,1]);
  const out=smoothNeuronGeometry(geometry), p=out.getAttribute('position'), n=out.getAttribute('normal');
  assert.deepEqual([...p.array],[...geometry.toNonIndexed().getAttribute('position').array]);
  assert.deepEqual([n.getX(0),n.getY(0),n.getZ(0)],[0,0,1]);
  assert.deepEqual([n.getX(3),n.getY(3),n.getZ(3)],[0,1,0]);
  assert.equal(geometry.getAttribute('normal'),undefined);
  assert.equal(smoothNeuronGeometry(geometry),out);
});
test('coincident corners on a shallow crease share smooth unit normals',()=>{
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0,1,0,0,0,1,0,0,0,0,1,0,0,0,1,0.5],3));
  const n=smoothNeuronGeometry(g).getAttribute('normal');
  assert.ok(Math.abs(n.getY(0)-n.getY(3))<1e-6);
  assert.ok(Math.abs(n.getZ(0)-n.getZ(3))<1e-6);
  assert.ok(Math.abs(Math.hypot(n.getX(0),n.getY(0),n.getZ(0))-1)<1e-6);
});
test('mobile budget requires sustained slow frames and ignores idle',()=>{
  const f=new FrameBudget();
  for(let i=0;i<11;i++) assert.equal(f.add(40),false);
  assert.equal(f.add(40),true);
  assert.equal(f.add(500),false);
  for(let i=0;i<20;i++) assert.equal(f.add(16),false);
});
