import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../vendor/three.module.js';
import { alignUltraMesh, boxOverlap, inspectDetailAlignment, maxTriangleEdge } from '../js/ultra-alignment.mjs';
test('physical ultra mesh inherits world frame without applying quantization twice',()=>{
 const group=new THREE.Group();group.position.set(-2,-3,-4);group.scale.setScalar(.01);
 const coarse=new THREE.Mesh(new THREE.BoxGeometry(2,2,2));coarse.scale.set(10,20,30);coarse.position.set(100,200,300);group.add(coarse);
 const ultra=new THREE.Mesh(new THREE.BoxGeometry(20,40,60).translate(100,200,300));
 assert.ok(alignUltraMesh(ultra,coarse,group)>.999);
 assert.deepEqual(ultra.scale.toArray(),[1,1,1]);
 ultra.position.x=1000;group.updateMatrixWorld(true);
 assert.equal(boxOverlap(new THREE.Box3().setFromObject(coarse,true),new THREE.Box3().setFromObject(ultra,true)),0);
});

test('an in-bounds spike still fails triangle-edge QA',()=>{
 const group=new THREE.Group();
 const reference=new THREE.Mesh(new THREE.BoxGeometry(10,10,10,20,20,20));
 const spike=new THREE.Mesh(new THREE.BoxGeometry(10,10,10));
 group.add(reference,spike);
 const result=inspectDetailAlignment(spike,reference);
 assert.ok(result.overlap>.999);
 assert.ok(result.edgeRatio>3);
 assert.equal(result.accepted,false);
 assert.ok(maxTriangleEdge(reference)<1);
});
test('a higher-detail mesh in the genuine coordinate frame passes',()=>{
 const group=new THREE.Group();group.scale.setScalar(.01);
 const reference=new THREE.Mesh(new THREE.BoxGeometry(20,40,60,2,2,2));
 const detail=new THREE.Mesh(new THREE.BoxGeometry(20,40,60,8,8,8));
 group.add(reference,detail);
 const result=inspectDetailAlignment(detail,reference);
 assert.equal(result.accepted,true);
 assert.ok(result.overlap>.999);
 assert.ok(result.edgeRatio<1);
});
