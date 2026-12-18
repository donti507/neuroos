import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { gunzipSync } from 'node:zlib';
import { colors, ramp, homeRotation } from '../js/home-view.mjs';
import { familyOf } from '../js/anatomy.mjs';

test('rotation eases from rest to full speed in one second', () => {
  assert.deepEqual([-1,0,250,500,750,1000,1500].map(t=>ramp(2000+t,2000)),
    [0,0,.15625,.5,.84375,1,1]);
});

test('both renderers share contact, wheel cooldown and manual pause', t => {
  const scene = new EventTarget();
  const preference = new EventTarget();
  const canvas = new EventTarget();
  canvas.tagName = 'CANVAS';
  const button = {};
  let now = 0;
  t.mock.method(performance,'now',()=>now);
  globalThis.window = new EventTarget();
  globalThis.document = new EventTarget();
  globalThis.matchMedia = () => preference;
  t.after(() => {
    delete globalThis.window;
    delete globalThis.document;
    delete globalThis.matchMedia;
  });
  const control = homeRotation(scene);
  control.bind(button,()=>{});
  function pointer(target,type,id) {
    const event = new Event(type);
    Object.defineProperty(event,'target',{value:canvas});
    event.pointerId = id;
    target.dispatchEvent(event);
  }
  assert.ok(control.active);
  pointer(scene,'pointerdown',1);
  pointer(scene,'pointerdown',2);
  pointer(window,'pointerup',1);
  now = 5000;
  assert.ok(!control.active);
  pointer(window,'pointercancel',2);
  now = 6500;
  scene.dispatchEvent(new Event('wheel'));
  now = 8499;
  assert.ok(!control.active);
  now++;
  assert.ok(control.active);
  button.onclick();
  pointer(scene,'pointerdown',3);
  pointer(window,'pointerup',3);
  now += 4000;
  const full = homeRotation(scene);
  full.bind(button,()=>{});
  assert.ok(!full.active);
  button.onclick();
  assert.ok(full.active);
});

test('preview has branches and the source soma count for every Blender family',async () => {
  const read = name => readFile(new URL('../data/anatomy/mcns/'+name,import.meta.url));
  const neurons = JSON.parse(await read('neurons.json'));
  const packed = gunzipSync(await read('preview.bin.gz'));
  let offset = 0;
  for (const family of Object.keys(colors)) {
    const vertices = packed.readInt16LE(offset);
    const somata = packed.readInt16LE(offset+2);
    assert.ok(vertices>0 && vertices%2===0);
    assert.equal(somata,neurons.filter(n=>familyOf(n)===family).length);
    offset += 4 + vertices*6 + somata*8;
  }
  assert.equal(offset,packed.length);
});
