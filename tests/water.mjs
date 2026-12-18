// Gebruik de meegeleverde Three.js zonder browser, npm-installatie of videokaart.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import * as T from '../web3d/vendor/r187/build/three.core.js';

async function localModule(name) {
  const core = new URL('../web3d/vendor/r187/build/three.core.js', import.meta.url);
  const src = await readFile(new URL('../web3d/' + name + '.js', import.meta.url), 'utf8');
  return import('data:text/javascript;base64,' + Buffer.from(src.replace("'three'", JSON.stringify(core.href))).toString('base64'));
}

const { ripplePixels, ripples } = await localModule('ripples');
const r = await localModule('reflection');
const pixels = ripplePixels();
assert.deepEqual(pixels, ripplePixels());
assert.equal(pixels.length, 256 * 256 * 4);
assert.equal(ripples(), ripples());
assert.equal(ripples().generateMipmaps, true);
assert.equal(ripples().minFilter, T.LinearMipmapLinearFilter);
for (let channel = 0; channel < 3; channel++) {
  const s = pixels.filter((_, i) => i % 4 === channel);
  const mean = s.reduce((a, b) => a + b, 0) / s.length;
  const sigma = Math.sqrt(s.reduce((a, b) => a + (b - mean) ** 2, 0) / s.length);
  assert.ok(Math.abs(mean - 128) < 6 && sigma > 25 && sigma < 65);
}

for (const system of [T.WebGPUCoordinateSystem, T.WebGLCoordinateSystem]) {
  const camera = new T.PerspectiveCamera(60, 16 / 9, 0.3, 30000);
  camera.coordinateSystem = system;
  camera.updateProjectionMatrix();
  const scene = new T.Scene(), group = new T.Group();
  scene.add(group);
  const lake = new T.Mesh(new T.PlaneGeometry(2000, 2000).rotateX(-Math.PI / 2));
  group.add(lake);
  r.lakeTexture();
  r.attachLake(lake);
  let target = null, captures = 0;
  const renderer = {
    coordinateSystem: system,
    getRenderTarget: () => target,
    setRenderTarget: t => { target = t; },
    shadowMap: { autoUpdate: true },
    render(scene, view) {
      assert.equal(lake.visible, false);
      assert.ok(view.projectionMatrix.elements.every(Number.isFinite));
      captures++;
    },
  };
  function sample(height, time, away = false, software = false) {
    camera.position.set(0, height, 1200);
    camera.lookAt(0, 0, away ? 2500 : 0);
    r.reflectLake(renderer, scene, camera, { software }, time);
    assert.ok(lake.visible && !target && renderer.shadowMap.autoUpdate);
    return r.weight.value;
  }
  assert.ok(sample(3, 10) > 0.7);
  const high = sample(340, 300);
  assert.ok(high > 0.35 && high < 0.55);
  assert.equal(sample(340, 390), high);
  assert.equal(captures, 2);
  assert.equal(sample(340, 550, true), 0);
  assert.equal(sample(340, 600), high);
  assert.equal(sample(875, 900), 0);
  assert.equal(sample(3, 1200, false, true), 0);
  assert.equal(captures, 3);
}
console.log('Water en reflectie OK');
