// Losse viewer (index.html in deze map) om de modellen van Domaso te bekijken. Hoort niet bij de app zelf.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const $ = id => document.getElementById(id);
const groups = {
  Bebouwing: {
    CasaOcra: 'Okerkleurig huis',
    CasaRosa: 'Roze huis',
    Campanile: 'Klokkentoren',
    Portale: 'Stenen portaal',
    Balcone: 'Balkon met geraniums',
    Davanzale: 'Bloembak voor het raam',
    Glicine: 'Blauweregen',
    TendaRossa: 'Rood zonnescherm',
    TendaVerde: 'Groen zonnescherm',
  },
  'Aan het water': {
    Barca: 'Roeiboot',
    VelaBlu: 'Zeilboot · blauw',
    VelaRossa: 'Zeilboot · rood',
    Battello: 'Veerboot',
    Ringhiera: 'Kadehek',
  },
  'Bomen en planten': {
    Platano: 'Plataan',
    CipressoLario: 'Cipres met bladtextuur',
    Cipresso: 'Cipres · eenvoudig',
    Oleandro: 'Oleander',
    Vigna: 'Wijnstokken',
    Gerani: 'Pot met geraniums',
    Fioriera: 'Bloembak',
  },
  'Straat en terras': {
    Lanterna: 'Lantaarn',
    Panchina: 'Bank',
    Pergola: 'Pergola',
    Terrazza: 'Terras met parasol',
    Barriera: 'Vangrail',
    Segnalimite: 'Bermpaal',
  },
};
const surf = {
  Oppervlakken: {
    asphalt: 'Asfalt',
    plaster: 'Stucwerk',
    grass: 'Gras',
    roof_tile: 'Dakpannen',
    wood: 'Eiken planken',
    concrete: 'Beton',
    brick: 'Baksteen',
    bark: 'Boomschors',
  },
};
const data = async url => (await fetch(url)).json();
const [catalog, materials] = await Promise.all([data('models/catalog.json'), data('textures/assets.json')]);
const label = Object.assign({}, ...Object.values(groups), ...Object.values(surf));
const cv = $('object'),
  gl = new T.WebGLRenderer({ canvas: cv, alpha: true, antialias: true });
gl.shadowMap.enabled = true;
gl.shadowMap.type = T.PCFSoftShadowMap;
gl.toneMapping = T.ACESFilmicToneMapping;
gl.toneMappingExposure = 0.97;
gl.setPixelRatio(Math.min(1.75, devicePixelRatio));
const scene = new T.Scene(),
  camera = new T.PerspectiveCamera(32, 1, 0.005, 80);
const key = new T.DirectionalLight(0xffebcc, 3.54);
key.position.set(3.2, 5.1, 3.4);
key.castShadow = true;
Object.assign(key.shadow.camera, { left: -1.6, right: 1.6, top: 1.6, bottom: -1.6, near: 0.1, far: 16 });
key.shadow.camera.updateProjectionMatrix();
key.shadow.mapSize.set(1536, 1536);
key.shadow.normalBias = 0.0017;
key.shadow.bias = -0.00015;
const fill = new T.DirectionalLight(0xb9cdec, 1.8);
fill.position.set(-4, 3, -4);
scene.add(key, fill, new T.HemisphereLight(0xf6fbff, 0xd7cbb5, 1.86));
const ground = new T.Mesh(
  new T.PlaneGeometry(30, 30),
  new T.ShadowMaterial({ opacity: 0.21, color: 0x203735, depthWrite: false })
);
ground.rotation.x = -Math.PI * 0.5;
ground.receiveShadow = true;
scene.add(ground);
const loader = new GLTFLoader(),
  tl = new T.TextureLoader();
let texMode = false,
  current = '',
  obj,
  token = 0,
  yaw = 0.44,
  pitch = 0.29,
  dist = 1,
  wire = false;
const cache = new Map();
function frame() {
  const w = cv.clientWidth,
    h = cv.clientHeight;
  if (!w || !h) return;
  gl.setSize(w, h, false);
  camera.aspect = w / h;
  const radius = 1.065 / Math.sin(Math.atan(Math.tan(T.MathUtils.degToRad(camera.fov * 0.5)) * Math.min(1, w / h)));
  camera.position.setFromSphericalCoords(radius * dist, Math.PI * 0.5 - pitch, yaw);
  camera.lookAt(0, 0, 0);
  camera.updateProjectionMatrix();
  gl.render(scene, camera);
}
new ResizeObserver(frame).observe($('stage'));
function reset() {
  yaw = 0.48;
  pitch = 0.246;
  dist = 1;
  if (texMode) {
    yaw = 0.3;
    pitch = 0.21;
  }
  if (
    ['Davanzale', 'Balcone', 'Glicine', 'Barriera', 'Ringhiera', 'TendaRossa', 'TendaVerde', 'Panchina'].includes(
      current
    )
  )
    dist = 0.81;
  if (['Portale', 'CasaOcra', 'CasaRosa', 'Terrazza'].includes(current)) dist = 0.91;
  frame();
}
$('front').onclick = () => {
  yaw = pitch = 0;
  frame();
};
$('reset').onclick = reset;
$('wire').onclick = () => {
  wire = !wire;
  $('wire').setAttribute('aria-pressed', wire);
  if (obj) obj.material.wireframe = wire;
  frame();
};
let drag;
cv.onpointerdown = e => {
  drag = [e.clientX, e.clientY];
  cv.setPointerCapture(e.pointerId);
};
cv.onlostpointercapture = () => (drag = null);
cv.onpointermove = e => {
  if (!drag) return;
  yaw -= (e.clientX - drag[0]) * 0.009;
  pitch = T.MathUtils.clamp(pitch + (e.clientY - drag[1]) * 0.009, -1.47, 1.47);
  drag = [e.clientX, e.clientY];
  frame();
};
cv.onwheel = e => {
  e.preventDefault();
  dist = T.MathUtils.clamp(dist * Math.exp(e.deltaY * 0.0011), 0.37, 2.1);
  frame();
};
cv.onkeydown = e => {
  if (!['ArrowLeft', 'ArrowRight', 'ArrowDown', 'ArrowUp', 'Home'].includes(e.key)) return;
  e.preventDefault();
  if (e.key === 'Home') reset();
  if (e.key === 'ArrowLeft') yaw -= 0.14;
  if (e.key === 'ArrowRight') yaw += 0.14;
  if (e.key === 'ArrowUp') pitch += 0.1;
  if (e.key === 'ArrowDown') pitch -= 0.1;
  pitch = T.MathUtils.clamp(pitch, -1.48, 1.48);
  frame();
};
function link(text, path) {
  const a = document.createElement('a');
  a.textContent = text;
  a.download = path.split('/').pop();
  a.href = path;
  $('links').append(a);
}
async function load(id) {
  if (!materials[id]) return (await loader.loadAsync('models/' + id + '.glb')).scene.children[0];
  const files = materials[id].files;
  const [map, normalMap, roughnessMap] = await Promise.all(
    [files.color, files.normal, files.rough].map(f => tl.loadAsync('textures/' + f))
  );
  map.colorSpace = T.SRGBColorSpace;
  for (const tex of [map, normalMap, roughnessMap]) tex.anisotropy = 6;
  return new T.Mesh(new T.BoxGeometry(1.5, 1.5, 0.135), new T.MeshStandardMaterial({ map, normalMap, roughnessMap }));
}
async function choose(id) {
  const seq = ++token;
  current = id;
  for (const b of $('choices').querySelectorAll('button')) b.setAttribute('aria-current', b.dataset.name === id);
  $('title').textContent = label[id];
  $('links').replaceChildren();
  $('status').textContent = 'Laden…';
  $('stamp').textContent = texMode ? 'PBR   /   1K' : '3D   /   glTF 2.0';
  if (!texMode) {
    const item = catalog[id];
    $('meta').textContent =
      item.m.map(v => v.toLocaleString('nl-NL', { maximumFractionDigits: 2 })).join(' × ') +
      ' m   ·   ' +
      item.triangles.toLocaleString('nl-NL') +
      ' driehoeken';
    $('file').textContent = id + '.glb';
    link('Download GLB ↓', 'models/' + id + '.glb');
  } else {
    const item = materials[id];
    $('meta').textContent =
      '1.024 × 1.024 px   ·   ' + String(item.scale).replace('.', ',') + ' m per herhaling   ·   Poly Haven, CC0';
    $('file').textContent = item.id;
    for (const [k, text] of [
      ['color', 'Kleur ↓'],
      ['normal', 'Normal ↓'],
      ['rough', 'Ruwheid ↓'],
    ])
      link(text, 'textures/' + item.files[k]);
  }
  try {
    if (!cache.has(id)) cache.set(id, load(id));
    const next = await cache.get(id);
    if (seq !== token) return;
    if (obj) scene.remove(obj);
    obj = next;
    obj.material.side = T.DoubleSide;
    obj.material.wireframe = wire;
    obj.castShadow = obj.receiveShadow = true;
    const box = new T.Box3().setFromBufferAttribute(obj.geometry.attributes.position),
      center = box.getCenter(new T.Vector3());
    const scale = 2 / box.getSize(new T.Vector3()).length();
    obj.scale.setScalar(scale);
    obj.position.copy(center).multiplyScalar(-scale);
    ground.position.y = (box.min.y - center.y) * scale - 0.006;
    scene.add(obj);
    $('status').textContent = '';
    reset();
    history.replaceState(null, '', '#' + id);
    cv.dataset.model = id;
  } catch (e) {
    cache.delete(id);
    $('status').textContent = 'Voorbeeld niet beschikbaar. De downloadlink staat hieronder.';
    console.error(e);
  }
}
function list() {
  const q = $('query').value.toLowerCase();
  $('choices').replaceChildren();
  let n = 0;
  for (const [cat, entries] of Object.entries(texMode ? surf : groups)) {
    let head = false;
    for (const [id, title] of Object.entries(entries)) {
      ++n;
      if (!(id + ' ' + title + ' ' + cat).toLowerCase().includes(q)) continue;
      if (!head) {
        const h = document.createElement('h3');
        h.textContent = cat;
        $('choices').append(h);
        head = true;
      }
      const b = document.createElement('button');
      b.dataset.name = id;
      b.setAttribute('aria-current', id === current);
      const ico = document.createElement(texMode ? 'img' : 'b');
      if (texMode) {
        ico.src = 'textures/' + materials[id].files.color;
        ico.alt = '';
      } else ico.textContent = String(n).padStart(2, '0');
      b.append(ico, title);
      b.onclick = () => choose(id);
      $('choices').append(b);
    }
  }
  if (!$('choices').children.length) $('choices').textContent = 'Geen resultaten';
}
function tab(on, id) {
  texMode = on;
  $('mod').setAttribute('aria-pressed', !on);
  $('mat').setAttribute('aria-pressed', on);
  $('query').value = '';
  $('query').placeholder = on ? 'Zoek een materiaal…' : 'Zoek een model…';
  list();
  choose(id);
}
$('mod').onclick = () => tab(false, 'CasaOcra');
$('mat').onclick = () => tab(true, 'asphalt');
$('query').oninput = list;
const id = location.hash.slice(1);
tab(Object.hasOwn(materials, id), Object.hasOwn(label, id) ? id : 'CasaOcra');
