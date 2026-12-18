import { neuronTubes } from './tubes.mjs';

self.onmessage = ({data:{key,skeleton,center,scale,segments}}) => {
  try {
    const transform = p => center.map((v,k)=>(p[k]-v)*scale);
    const geometry = neuronTubes(skeleton,{scale,transform},segments);
    if (!geometry) return self.postMessage({key});
    const position = geometry.attributes.position.array;
    const normal = geometry.attributes.normal.array;
    const index = geometry.index.array;
    const sphere = geometry.boundingSphere;
    self.postMessage({key,position,normal,index,center:sphere.center.toArray(),radius:sphere.radius},
      [position.buffer,normal.buffer,index.buffer]);
  } catch (error) {
    self.postMessage({key,error:String(error)});
  }
};
