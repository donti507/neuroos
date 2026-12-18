// Home framing is calibrated against the lateral and lower soma clusters in
// the 16:9 Blender poster. Both renderers use the same vertical field of view.
export const colors = {
  EPG:'#4dc9f0', PEN_a:'#9e80fa', PEN_b:'#cc8cf2',
  PEG:'#faa640', Delta7:'#59d98c', ER:'#f26b80',
};
export const distance = 4.77;
export const pitch = -4*Math.PI/180;
export const focal = aspect => 5.26*Math.max(1,aspect/(16/9));
export const speed = 0.75;
export const fadeMs = 800;

export function ramp(now, resumeAt) {
  const x = Math.max(0,Math.min(1,(now-resumeAt)/1000));
  return x*x*(3-2*x);
}

// Retain the same user preference, contacts and idle deadline across the
// preview-to-Three handoff. OrbitControls can end a gesture more than once.
const rotations = new WeakMap();
export function homeRotation(scene) {
  if (rotations.has(scene)) return rotations.get(scene);
  const preference = matchMedia('(prefers-reduced-motion: reduce)');
  const pointers = new Set();
  let enabled = !preference.matches, manualPause = false;
  let resumeAt = -Infinity, timer;
  const state = {
    get enabled() { return enabled; },
    get touching() { return pointers.size>0; },
    get active() { return enabled && !document.hidden && !pointers.size && performance.now()>=resumeAt; },
    factor: now => ramp(now,resumeAt),
    change() {},
    bind(button, render) {
      state.change = () => {
        button.textContent = enabled ? 'Pause rotation' : 'Play rotation';
        render();
      };
      button.onclick = () => {
        enabled = !enabled;
        manualPause = !enabled;
        state.change();
      };
      state.change();
    },
  };
  function idle() {
    clearTimeout(timer);
    resumeAt = performance.now()+2000;
    state.change();
    timer = setTimeout(() => { if (!pointers.size) state.change(); },2001);
  }
  scene.addEventListener('pointerdown', event => {
    if (event.target.tagName !== 'CANVAS') return;
    pointers.add(event.pointerId);
    clearTimeout(timer);
    state.change();
  },true);
  function release(event) {
    if (pointers.delete(event.pointerId) && !pointers.size) idle();
  }
  for (const type of ['pointerup','pointercancel','lostpointercapture']) {
    window.addEventListener(type, release, true);
  }
  scene.addEventListener('touchend', event => {
    if (event.target.tagName==='CANVAS' && !event.touches.length) {
      pointers.clear();
      idle();
    }
  },{passive:true});
  scene.addEventListener('wheel',idle,{passive:true,capture:true});
  window.addEventListener('blur', () => {
    if (pointers.size) { pointers.clear(); idle(); }
  });
  document.addEventListener('visibilitychange',()=>state.change());
  preference.addEventListener('change', () => {
    enabled = !manualPause && !preference.matches;
    state.change();
  });
  rotations.set(scene,state);
  return state;
}
