// Losse viewer (atelier.html) voor de CUBE Attain met renner: houdingen bekijken en als GLB exporteren.
import { exportRide } from './riderExport.js';
import * as T from 'three';
import { buildRider, updateLegs, removeRider } from './rider.js';
const $ = q => document.querySelector(q),
  canvas = $('canvas'),
  renderer = new T.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(1.75, devicePixelRatio));
renderer.outputColorSpace = T.SRGBColorSpace;
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.04;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;
const scene = new T.Scene(),
  camera = new T.PerspectiveCamera(26, 1, 0.04, 48);
scene.background = new T.Color('#dbe3e5');
scene.fog = new T.Fog('#dbe3e5', 4.1, 10);
scene.add(new T.HemisphereLight(0xfffcfa, 0xb7d2ef, 1.52));
/** Eén studiolamp, met of zonder schaduw. */
function light(x, y, z, c, p, shadow) {
  const o = new T.DirectionalLight(c, p);
  o.position.set(x, y, z);
  if (shadow) {
    o.castShadow = true;
    o.shadow.mapSize.set(2048, 2048);
    Object.assign(o.shadow.camera, { left: -1.6, right: 1.6, bottom: -1.6, top: 1.6, near: 0.1, far: 16 });
    o.shadow.bias = -0.00015;
    o.shadow.normalBias = 0.001;
  }
  scene.add(o);
}
light(3, 5, -2, 0xfff4e3, 2.4, true);
light(-4, 3, 2, 0xe2f8ff, 2.1);
light(1, 2, 4, 0xffffff, 0.71);
const floor = new T.Mesh(new T.PlaneGeometry(90, 90), new T.MeshStandardMaterial({ color: '#adb6b8', roughness: 1 }));
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.002;
floor.receiveShadow = true;
scene.add(floor);
let portrait = false;
let rider,
  angle = -0.55,
  tilt = 0.075,
  zoom = 1,
  crank = 1.28,
  on = true,
  bike = false,
  prev = 0;
/** Tekent de renner in de gekozen stand van de trapas. */
function draw() {
  if (!rider) return;
  const phase = Math.floor(((crank * 180) / Math.PI) % 360);
  $('#phase').value = phase;
  $('#deg').textContent = phase + '°';
  const d =
    (Math.max(1.94 / camera.aspect, bike ? 1.61 : innerWidth < 950 ? 2.54 : 2.25) * zoom) /
    (2 * Math.tan((13 * Math.PI) / 180));
  const y = portrait ? (rider.userData.kind === 'vrouw' ? 1.485 : 1.524) : bike ? 0.53 : 0.835;
  const z = portrait ? -0.78 : -0.5;
  camera.position.set(
    d * Math.cos(angle) * Math.cos(tilt),
    y + d * Math.sin(tilt),
    z + d * Math.sin(angle) * Math.cos(tilt)
  );
  camera.lookAt(0, y, z);
  updateLegs(rider, crank, crank * 3.48);
  renderer.render(scene, camera);
}
function size() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  draw();
}
window.onresize = size;
size();
const gear = () => ({ shell: $('#shell').value, lens: $('#lens').value, seizoen: $('#kleding').value });
const params = new URLSearchParams(location.search);
if (params.get('shell') === 'aero') $('#shell').value = 'aero';
if (params.get('lens') === 'split') $('#lens').value = 'split';
if (params.get('kleding')) $('#kleding').value = params.get('kleding');
$('#shell').onchange = $('#lens').onchange = $('#kleding').onchange = () => choose(rider?.userData.kind || 'man');
function focusHead(enabled) {
  portrait = enabled;
  zoom = enabled ? 0.206 : 1;
  angle = enabled ? -0.68 : -0.55;
  tilt = 0.085;
  $('#detail').textContent = enabled ? 'Hele fiets' : 'Hoofd bekijken';
  draw();
}
$('#detail').onclick = () => focusHead(!portrait);
let requestId = 0;
/** Wisselt van renner. Kies je snel achter elkaar, dan telt alleen de laatste. */
async function choose(kind) {
  const id = ++requestId;
  const r = buildRider({ rider: kind, ...gear() });
  await r.userData.ready;
  if (id !== requestId) {
    removeRider(r);
    return;
  }
  removeRider(rider);
  rider = r;
  scene.add(r);
  bike = kind === 'fiets';
  r.userData.model.root.visible = !bike;
  for (const b of document.querySelectorAll('[data-r]')) b.setAttribute('aria-pressed', b.dataset.r === kind);
  $('#gear').hidden = bike;
  if (bike && portrait) focusHead(false);
  $('#error').hidden = true;
  $('#saveGlb').hidden = bike;
  draw();
}
function pause() {
  on = !on;
  $('#pause').textContent = on ? 'Pauze' : 'Afspelen';
}
$('#pause').onclick = pause;
$('#phase').oninput = e => {
  if (on) pause();
  crank = ((+e.target.value + 0.00001) * Math.PI) / 180;
  draw();
};
$('#saveGlb').onclick = async () => {
  const b = $('#saveGlb'),
    kind = rider.userData.kind;
  b.disabled = true;
  b.textContent = 'Model maken…';
  try {
    const blob = await exportRide(kind, gear()),
      a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'Attain-' + kind + '.glb';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  } catch (e) {
    console.error(e);
    $('#error').textContent = 'Export mislukt';
    $('#error').hidden = false;
  } finally {
    b.disabled = false;
    b.textContent = 'Exporteer 3D-model · GLB ↓';
  }
};
$('#side').onclick = () => {
  angle = tilt = 0;
  zoom = portrait ? 0.21 : 1;
  draw();
};
$('#back').onclick = () => {
  angle = Math.PI / 2;
  tilt = 0.12;
  zoom = portrait ? 0.21 : 1;
  draw();
};
for (const b of document.querySelectorAll('[data-r]')) b.onclick = () => choose(b.dataset.r);
canvas.onpointerdown = e => canvas.setPointerCapture(e.pointerId);
canvas.onpointermove = e => {
  if (canvas.hasPointerCapture(e.pointerId)) {
    angle += 0.008 * e.movementX;
    tilt = T.MathUtils.clamp(tilt + 0.005 * e.movementY, -0.12, 1.25);
    draw();
  }
};
canvas.onwheel = e => {
  e.preventDefault();
  zoom = T.MathUtils.clamp(zoom * Math.exp(e.deltaY * 0.001), portrait ? 0.15 : 0.35, portrait ? 0.42 : 1.6);
  draw();
};
function loop(t) {
  if (on && rider) {
    crank += Math.min(0.08, (t - prev) * 0.001) * Math.PI * 2 * 1.25;
    draw();
  }
  prev = t;
  requestAnimationFrame(loop);
}
try {
  await choose(location.hash.slice(1) || 'man');
  requestAnimationFrame(loop);
  window.atelier = {
    get rider() {
      return rider;
    },
    choose,
    pose: (a, b, c, z = 1) => {
      portrait = z < 0.3;
      if (on) pause();
      angle = a;
      tilt = b;
      crank = c;
      zoom = z;
      draw();
    },
  };
} catch (e) {
  $('#error').textContent = 'Model laden mislukt';
  throw e;
}
