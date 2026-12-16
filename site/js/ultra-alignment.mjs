import * as THREE from '../vendor/three.module.js';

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
  group.updateWorldMatrix(true,true);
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
// Display QA guard, not a biological assertion: triangles more than three
// times the maximum overview edge indicate possible processing spikes.
export const DETAIL_MAX_EDGE_RATIO = 3;

export function maxTriangleEdge(node) {
  node.updateWorldMatrix(true,true);
  let longest=0, triangles=0;
  const a=new THREE.Vector3(), b=new THREE.Vector3(), c=new THREE.Vector3();
  node.traverse(mesh=>{
    if(!mesh.isMesh) return;
    const pos=mesh.geometry.getAttribute('position'), index=mesh.geometry.getIndex();
    if(!pos) {longest=Infinity;return;}
    const count=index ? index.count : pos.count;
    if(count%3!==0) {longest=Infinity;return;}
    const vertex=(out,i)=>out.fromBufferAttribute(pos,index?index.getX(i):i).applyMatrix4(mesh.matrixWorld);
    for(let i=0;i<count;i+=3){
      vertex(a,i);vertex(b,i+1);vertex(c,i+2);
      const edge=Math.max(a.distanceTo(b),b.distanceTo(c),c.distanceTo(a));
      if(!Number.isFinite(edge)) {longest=Infinity;return;}
      longest=Math.max(longest,edge);
      triangles++;
    }
  });
  return triangles ? longest : Infinity;
}

// Both candidates must already be in the same anatomical-to-world group.
// Inspect positions as decoded, including any genuine GLB node transforms.
export function inspectDetailAlignment(candidate,reference) {
  candidate.updateWorldMatrix(true,true);
  reference.updateWorldMatrix(true,true);
  const overlap=boxOverlap(new THREE.Box3().setFromObject(reference,true),new THREE.Box3().setFromObject(candidate,true));
  if(!Number.isFinite(overlap)||overlap<=DETAIL_MIN_IOU)
    return {accepted:false,overlap,edgeRatio:null};
  const referenceEdge=maxTriangleEdge(reference), candidateEdge=maxTriangleEdge(candidate);
  const edgeRatio=candidateEdge/referenceEdge;
  return {accepted:Number.isFinite(edgeRatio)&&referenceEdge>0&&candidateEdge>0&&edgeRatio<=DETAIL_MAX_EDGE_RATIO,overlap,edgeRatio};
}
