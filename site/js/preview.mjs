import './menu.mjs';
import { colors, distance, pitch, focal, homeRotation, speed, fadeMs } from './home-view.mjs';
import { inflate } from './gzip.mjs';

// A small line pass can run before Three.js and the full-resolution bundle arrive.
async function preview() {
  const scene = document.querySelector('.hero .scene');
  const poster = scene.querySelector('.viewer-placeholder img');
  const points = new Int16Array(await inflate(await fetch('data/anatomy/mcns/preview.bin.gz')));
  let cursor = 0;
  const batches = Object.values(colors).map(hex => {
    const count = points[cursor++], somata = points[cursor++];
    const start = cursor;
    cursor += count*3 + somata*4;
    if (count<=0 || count%2 || somata<0 || cursor>points.length) throw Error('Invalid preview');
    return {start,count,somata,rgb:hex.slice(1).match(/../g).map(c=>parseInt(c,16)/255)};
  });
  const canvas = document.createElement('canvas');
  canvas.className = 'anatomy-preview';
  canvas.style.touchAction = 'none';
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
    attribute vec4 position;
    uniform float aspect, angle, elevation, focal, distance, height;
    varying lowp float light;
    void main() {
      vec3 p = position.xyz / 16384.;
      float c = cos(angle), s = sin(angle);
      p.xz = -mat2(c,-s,s,c) * p.xz;
      c = cos(elevation); s = sin(elevation);
      p.yz = mat2(c,s,-s,c) * p.yz;
      float depth = distance - p.z;
      gl_Position = vec4(focal * p.xy / vec2(aspect,1.), -p.z, depth);
      gl_PointSize = max(2.,height*focal*position.w/16384./depth);
      light = clamp(.82 + .25 * p.z, .5, 1.);
    }`);
  shader(gl.FRAGMENT_SHADER, `
    precision mediump float;
    uniform vec3 tint;
    uniform bool soma;
    varying lowp float light;
    void main() {
      float shade = 1.;
      if (soma) {
        vec2 uv = gl_PointCoord*2.-1.;
        if (dot(uv,uv)>1.) discard;
        shade = .8 - .22*uv.y - .15*uv.x;
      }
      gl_FragColor = vec4(tint*shade, light);
    }`);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program,'position');
  gl.enable(gl.DEPTH_TEST);
  gl.enableVertexAttribArray(position);
  gl.enable(gl.BLEND);
  gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  const aspect = gl.getUniformLocation(program,'aspect');
  const angle = gl.getUniformLocation(program,'angle');
  const elevation = gl.getUniformLocation(program,'elevation');
  const tint = gl.getUniformLocation(program,'tint');
  const soma = gl.getUniformLocation(program,'soma');
  const motion = homeRotation(scene);
  gl.uniform1f(gl.getUniformLocation(program,'distance'),distance);
  await poster.decode().catch(() => {});
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  scene.prepend(canvas);
  const toolbar = document.createElement('div');
  toolbar.className = 'home-view-controls';
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toolbar.append(toggle);
  scene.append(toolbar);
  const start = performance.now();
  let frame, previous = start, drag;
  canvas.somata = [];
  for (const {start,count,somata,rgb} of batches) {
    for (let i=0; i<somata; i++) {
      const offset = start+3*count+4*i;
      canvas.somata.push({xyzr:Array.from(points.subarray(offset,offset+4),x=>x/16384),rgb});
    }
  }
  canvas.rotation = 0;
  canvas.elevation = pitch;
  function paint(now) {
    if (!canvas.isConnected) return;
    if (motion.active && now-start>=fadeMs) {
      canvas.rotation += Math.max(0,Math.min(now-previous,100))*speed*Math.PI/30000*motion.factor(now);
    }
    previous = now;
    gl.uniform1f(angle,canvas.rotation);
    gl.uniform1f(elevation,canvas.elevation);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    for (const {start,count,somata,rgb} of batches) {
      gl.uniform3fv(tint,rgb);
      gl.uniform1i(soma,0);
      gl.vertexAttribPointer(position,3,gl.SHORT,false,0,2*start);
      gl.drawArrays(gl.LINES,0,count);
      gl.uniform1i(soma,1);
      gl.vertexAttribPointer(position,4,gl.SHORT,false,0,2*(start+count*3));
      gl.drawArrays(gl.POINTS,0,somata);
    }
    if (motion.active) frame = requestAnimationFrame(paint);
  }
  function refresh() {
    cancelAnimationFrame(frame);
    previous = performance.now();
    paint(previous);
  }
  function resize() {
    canvas.width = scene.clientWidth;
    canvas.height = scene.clientHeight;
    gl.viewport(0,0,canvas.width,canvas.height);
    gl.uniform1f(aspect,canvas.width/canvas.height);
    gl.uniform1f(gl.getUniformLocation(program,'focal'),focal(canvas.width/canvas.height));
    gl.uniform1f(gl.getUniformLocation(program,'height'),canvas.height);
    refresh();
  }
  canvas.onpointerdown = event => {
    canvas.setPointerCapture(event.pointerId);
    drag = event;
  };
  canvas.onpointermove = event => {
    if (drag?.pointerId!==event.pointerId) return;
    const k = 2*Math.PI/canvas.clientHeight;
    canvas.rotation += (event.clientX-drag.clientX)*k;
    canvas.elevation = Math.max(-1.5,Math.min(1.5,canvas.elevation+(event.clientY-drag.clientY)*k));
    drag = event;
    refresh();
  };
  canvas.onlostpointercapture = () => { drag = null; };
  const observer = new ResizeObserver(resize);
  observer.observe(scene);
  canvas.whenReleased = async () => {
    while (motion.touching) await new Promise(resolve=>requestAnimationFrame(resolve));
  };
  canvas.stopPreview = () => {
    observer.disconnect();
    cancelAnimationFrame(frame);
    toolbar.remove();
    canvas.remove();
  };
  resize();
  motion.bind(toggle,refresh);
  scene.dataset.firstFrame = 'true';
  setTimeout(() => scene.querySelector('.viewer-placeholder')?.remove(),fadeMs+100);
}

preview().catch(console.warn).finally(() => import('./pages.mjs'));
