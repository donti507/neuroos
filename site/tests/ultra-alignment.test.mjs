import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../vendor/three.module.js';
import { alignUltraMesh, boxOverlap } from '../js/ultra-alignment.mjs';
test('physical ultra mesh inherits world frame without applying quantization twice',()=>{
 const group=new THREE.Group();group.position.set(-2,-3,-4);group.scale.setScalar(.01);
 const coarse=new THREE.Mesh(new THREE.BoxGeometry(2,2,2));coarse.scale.set(10,20,30);coarse.position.set(100,200,300);group.add(coarse);
 const ultra=new THREE.Mesh(new THREE.BoxGeometry(20,40,60).translate(100,200,300));
 assert.ok(alignUltraMesh(ultra,coarse,group)>.999);
 assert.deepEqual(ultra.scale.toArray(),[1,1,1]);
 ultra.position.x=1000;group.updateMatrixWorld(true);
 assert.equal(boxOverlap(new THREE.Box3().setFromObject(coarse,true),new THREE.Box3().setFromObject(ultra,true)),0);
});
