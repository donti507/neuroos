import './menu.mjs';
import { inflate } from './gzip.mjs';

// A small line pass can run before Three.js and the full-resolution bundle arrive.
async function preview() {
  const scene = document.querySelector('.hero .scene');
  const poster = scene.querySelector('.viewer-placeholder img');
  const points = new Int16Array(await inflate(await fetch('data/anatomy/mcns/preview.bin.gz')));
  if (!points.length || points.length % 6) throw Error('Invalid preview');
  const canvas = document.createElement('canvas');
  canvas.className = 'anatomy-preview';
  canvas.style.pointerEvents = 'none';
  const gl = canvas.getContext('webgl', {antialias:true, preserveDrawingBuffer:true});
  if (!gl) return;
  const program = gl.createProgram();
  function shader(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  shader(gl.VERTEX_SHADER, `
    attribute vec3 position;
    uniform float aspect, angle;
    varying lowp float light;
    void main() {
      vec3 p = position / 16384.;
      float c = cos(angle), s = sin(angle);
      p.xz = mat2(c,-s,s,c) * p.xz;
      float depth = max(3.6 / aspect, 2.2) + .65 - p.z;
      gl_Position = vec4(2.605 * p.xy / vec2(aspect,1.), 0., depth);
      light = clamp(.65 + .45 * p.z, .3, 1.);
    }`);
  shader(gl.FRAGMENT_SHADER, `
    varying lowp float light;
    void main() { gl_FragColor = vec4(.19, .84, .96, light); }`);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program,'position');
  gl.vertexAttribPointer(position,3,gl.SHORT,false,0,0);
  gl.enableVertexAttribArray(position);
  gl.enable(gl.BLEND);
  gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  const aspect = gl.getUniformLocation(program,'aspect');
  const angle = gl.getUniformLocation(program,'angle');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  await poster.decode().catch(() => {});
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  scene.prepend(canvas);
  const toolbar = document.createElement('div');
  toolbar.className = 'home-view-controls';
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toolbar.append(toggle);
  scene.append(toolbar);
  let frame, previous = performance.now(), rotation = 0;
  function paint(now) {
    if (!canvas.isConnected) return;
    if (canvas.playing) rotation += Math.min(now-previous,100)*Math.PI/40000;
    previous = now;
    canvas.rotation = rotation;
    gl.uniform1f(angle, rotation);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.LINES,0,points.length/3);
    if (canvas.playing) frame = requestAnimationFrame(paint);
  }
  function resize() {
    canvas.width = scene.clientWidth;
    canvas.height = scene.clientHeight;
    gl.viewport(0,0,canvas.width,canvas.height);
    gl.uniform1f(aspect,canvas.width/canvas.height);
    if (!canvas.playing) paint(performance.now());
  }
  function play(enabled) {
    cancelAnimationFrame(frame);
    canvas.playing = enabled;
    toggle.textContent = enabled ? 'Pause rotation' : 'Play rotation';
    previous = performance.now();
    paint(previous);
  }
  function preference() { play(!motion.matches); }
  toggle.onclick = () => play(!canvas.playing);
  const observer = new ResizeObserver(resize);
  observer.observe(scene);
  canvas.stopPreview = () => {
    observer.disconnect();
    cancelAnimationFrame(frame);
    motion.removeEventListener('change', preference);
    toolbar.remove();
    canvas.remove();
  };
  motion.addEventListener('change', preference);
  resize();
  preference();
  scene.dataset.firstFrame = 'true';
  setTimeout(() => scene.querySelector('.viewer-placeholder')?.remove(),500);
}

preview().catch(console.warn).finally(() => import('./pages.mjs'));
