import * as THREE from '../vendor/three.module.min.js';
import { mergeGeometries } from '../vendor/addons/utils/BufferGeometryUtils.js';
import { vertexAt, vertexCount, edgeAt, edgeCount } from './anatomy.mjs';

export const DEFAULT_RADIUS_UM = 0.35;
export function radiusAt(skeleton, i) {
  const r = skeleton.radii?.[i] ?? skeleton.radius?.[i] ?? (typeof skeleton.radius === 'number' ? skeleton.radius : undefined);
  return Number.isFinite(r) && r > 0 ? r : DEFAULT_RADIUS_UM;
}

// Split at branches and endpoints; preserve all edges, including disconnected
// components and cycles. Edge indices, rather than vertex visits, track coverage.
export function skeletonPaths(skeleton) {
  const n=vertexCount(skeleton), m=edgeCount(skeleton);
  const adjacent=Array.from({length:n},()=>[]);
  for(let i=0;i<m;i++) {
    const [a,b]=edgeAt(skeleton,i);
    adjacent[a].push([b,i]); adjacent[b].push([a,i]);
  }
  const used=new Uint8Array(m), paths=[];
  const walk=(start,next,edge)=>{
    const path=[start]; let v=next, e=edge;
    while(!used[e]) {
      used[e]=1; path.push(v);
      if(v===start || adjacent[v].length!==2) break;
      const candidate=adjacent[v].find(([,id])=>!used[id]);
      if(!candidate) break;
      [v,e]=candidate;
    }
    paths.push(path);
  };
  for(let i=0;i<n;i++) if(adjacent[i].length!==2)
    for(const [next,e] of adjacent[i]) if(!used[e]) walk(i,next,e);
  for(let i=0;i<m;i++) if(!used[i]) {const [a,b]=edgeAt(skeleton,i);walk(a,b,i);}
  return {paths,joints:adjacent.map((v,i)=>v.length!==2?i:-1).filter(i=>i>=0)};
}

const cache=new WeakMap();
export function neuronTubes(skeleton, norm, radialSegments=6) {
  let levels=cache.get(skeleton);
  if(!levels) {levels=new Map();cache.set(skeleton,levels);}
  if(levels.has(radialSegments)) return levels.get(radialSegments);
  const {paths,joints}=skeletonPaths(skeleton), parts=[];
  const point=i=>new THREE.Vector3().fromArray(norm.transform(vertexAt(skeleton,i)));
  const radius=i=>radiusAt(skeleton,i)*norm.scale;
  for(const path of paths) {
    // Drop consecutive coincident points only in the display curve; CTSK stays untouched.
    const ids=path.filter((id,i)=>i===0||point(id).distanceToSquared(point(path[i-1]))>1e-20);
    if(ids.length<2) continue;
    const points=ids.map(point), closed=ids[0]===ids.at(-1)&&ids.length>3;
    if(closed) {ids.pop();points.pop();}
    const curve=new THREE.CatmullRomCurve3(points,closed,'centripetal');
    const segments=Math.max(2,points.length-(closed?0:1));
    const geometry=new THREE.TubeGeometry(curve,segments,1,radialSegments,closed);
    // TubeGeometry uses arc-length sampling. Map each ring back to the
    // curve parameter to interpolate the original per-vertex radii.
    const pos=geometry.getAttribute('position');
    for(let i=0;i<=segments;i++) {
      const t=curve.getUtoTmapping(i/segments), f=t*(closed?ids.length:ids.length-1);
      const a=Math.min(ids.length-1,Math.floor(f)), b=closed?(a+1)%ids.length:Math.min(ids.length-1,a+1);
      const r=THREE.MathUtils.lerp(radius(ids[a]),radius(ids[b]),f-Math.floor(f));
      const center=curve.getPointAt(i/segments);
      for(let j=0;j<=radialSegments;j++) {
        const k=i*(radialSegments+1)+j;
        pos.setXYZ(k,center.x+(pos.getX(k)-center.x)*r,center.y+(pos.getY(k)-center.y)*r,center.z+(pos.getZ(k)-center.z)*r);
      }
    }
    geometry.computeVertexNormals();
    parts.push(geometry);
  }
  for(const i of joints) {
    const p=point(i), r=radius(i);
    const joint=new THREE.SphereGeometry(r,radialSegments,4);
    joint.translate(p.x,p.y,p.z); parts.push(joint);
  }
  const merged=parts.length?mergeGeometries(parts):null;
  for(const g of parts) g.dispose();
  if(merged) {merged.computeBoundingSphere();levels.set(radialSegments,merged);}
  return merged;
}
