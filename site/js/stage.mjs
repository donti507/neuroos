import * as THREE from '../vendor/three.module.min.js';
import { RoomEnvironment } from '../vendor/addons/environments/RoomEnvironment.js';
import { mergeVertices } from '../vendor/addons/utils/BufferGeometryUtils.js';

export function lightStage(view) {
  const { renderer, scene } = view;
  scene.fog = new THREE.FogExp2(0x05070d, 0.105);
  const room = new RoomEnvironment();
  const generator = new THREE.PMREMGenerator(renderer);
  const environment = generator.fromScene(room, 0.05);
  scene.environment = environment.texture;
  view.environmentTarget = environment;
  scene.environmentIntensity = 0.55;
  generator.dispose();
  room.dispose();
  const rim = new THREE.DirectionalLight(0xc9d1ff, 1.15);
  rim.position.set(-2, 1, -3);
  scene.add(rim);

  const gl = renderer.getContext();
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const gpu = info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL);
  view.container.dataset.ao = 'unsupported';
  if ((gpu && /swiftshader|llvmpipe|software/i.test(gpu)) || !renderer.extensions.has('EXT_color_buffer_float')) return;
  import('../vendor/addons/postprocessing/SSAOPass.js').then(({ SSAOPass }) => {
    const pass = new SSAOPass(scene, view.camera, 1, 1, 12);
    pass.renderToScreen = true;
    pass.kernelRadius = 3;
    pass.minDistance = 0.001;
    pass.maxDistance = 0.02;
    pass.setSize(Math.max(1, Math.round((view.width || 1)*0.75)), Math.max(1, Math.round((view.height || 1)*0.75)));
    view.ao = pass;
    view.container.dataset.ao = 'enabled';
    view.requestRender();
  }).catch(() => { view.container.dataset.ao = 'unsupported'; });
}

export function glassRegion(positions) {
  const source = new THREE.BufferGeometry();
  source.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const geometry = mergeVertices(source);
  geometry.computeVertexNormals();
  const material = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    vertexShader: `varying vec3 n, eye;
      void main() {
        vec4 mv = modelViewMatrix * vec4(position,1.);
        n = normalMatrix * normal; eye = -mv.xyz;
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `varying vec3 n, eye;
      void main() {
        float edge = pow(1.0 - abs(dot(normalize(n),normalize(eye))), 3.5);
        gl_FragColor = vec4(.54,.63,.72,.16*edge);
      }`
  });
  const mesh = new THREE.Mesh(geometry,material);
  mesh.renderOrder = 2;
  return mesh;
}

// Render only firing surfaces into a small target. A blurred copy supplies the
// halo; skeleton ribbons and glass never contribute to this pass.
export function activityHalo() {
  const target = new THREE.WebGLRenderTarget(1, 1);
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const material = new THREE.ShaderMaterial({
    uniforms: { source: { value: target.texture }, texel: { value: new THREE.Vector2() } },
    vertexShader: `varying vec2 coord; void main(){coord=uv; gl_Position=vec4(position.xy,0.,1.);}`,
    fragmentShader: `varying vec2 coord; uniform sampler2D source; uniform vec2 texel;
      void main(){
        vec3 glow=vec3(0.);
        for(int x=-2;x<=2;x++) for(int y=-2;y<=2;y++){
          vec2 offset=vec2(float(x),float(y));
          glow+=texture2D(source,coord+offset*texel).rgb*exp(-dot(offset,offset)*.42);
        }
        gl_FragColor=vec4(glow*.018,0.);
      }`,
    transparent: true, depthTest: false, depthWrite: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2,2),material);
  scene.add(quad);
  return (view) => {
    const { renderer } = view;
    const w = Math.max(1, Math.round(view.width/4)), h = Math.max(1,Math.round(view.height/4));
    target.setSize(w,h);
    material.uniforms.texel.value.set(1/w,1/h);
    const mask = view.camera.layers.mask;
    view.camera.layers.set(1);
    renderer.setRenderTarget(target);
    renderer.render(view.scene,view.camera);
    view.camera.layers.mask = mask;
    renderer.setRenderTarget(null);
    renderer.autoClear = false;
    renderer.render(scene,camera);
    renderer.autoClear = true;
  };
}
