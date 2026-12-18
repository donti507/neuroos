import * as THREE from '../vendor/three.module.min.js';

// Ultra positions are already physical micrometres. The overview's local
// quantization transform belongs to its encoded vertices, not to the ultra
// vertices. Both must inherit the same anatomical-to-world group matrix.
export function boxOverlap(a,b) {
  const volume=box=>{const v=box.getSize(new THREE.Vector3());return v.x*v.y*v.z;};
  const intersection=a.clone().intersect(b);
  const i=intersection.isEmpty()?0:volume(intersection);
  const union=volume(a)+volume(b)-i;
  return union>0?i/union:0;
}
export function alignUltraMesh(ultra, overview, group) {
  group.updateWorldMatrix(true,false);
  overview.updateWorldMatrix(true,true);
  const reference=new THREE.Box3().setFromObject(overview,true);
  // Attach in the same micrometre coordinate frame as the decoded overview.
  // Never apply the overview's quantization scale/offset to physical vertices.
  group.add(ultra);
  ultra.updateWorldMatrix(true,true);
  const measured=new THREE.Box3().setFromObject(ultra,true);
  return boxOverlap(reference,measured);
}

export const DETAIL_MIN_IOU = 0.9;
