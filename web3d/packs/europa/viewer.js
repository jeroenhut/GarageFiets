// Losse viewer (index.html in deze map) om de modellen en materialen van dit pakket te bekijken. Hoort niet bij de
// app zelf.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const $ = id => document.getElementById(id);
const data = async url => (await fetch(url)).json();
const [catalog, materials, houses] = await Promise.all([
  data('models/index.json'),
  data('textures/assets.json'),
  data('huizen/index.json'),
]);
const groups = {},
  surf = { Materialen: {} };
const names = {
  dorp: 'Dorpshuis',
  smal: 'Smal stadshuis',
  herenhuis: 'Herenhuis',
  cottage: 'Landhuis',
  tweeonderkap: 'Dubbel woonhuis',
  villa: 'Villa',
  rijhuis: 'Rijwoning',
  hof: 'Hoeve',
  winkel: 'Winkel met bovenwoning',
  blok: 'Appartementen',
  schuur: 'Schuur',
  loods: 'Loods',
};
for (const house of houses) {
  catalog[house.name] = house;
  (groups[house.region] ||= {})[house.name] =
    names[house.type] + (house.variant === 'basis' ? '' : ' · ' + house.variant);
}
groups['Gewassen en veldranden'] = {
  wheat: 'Tarwe',
  barley: 'Gerst',
  maize: 'Maïs',
  corn: 'Maïsplanten',
  rape: 'Koolzaad',
  sunflower: 'Zonnebloemveld',
  helianthus: 'Zonnebloemen',
  roots: 'Bladgewassen',
  flowers: 'Bloemenberm',
  meadow: 'Weidegras',
  vine: 'Wijnstokken',
  trellis: 'Draad en palen',
  reeds: 'Riet',
  fern: 'Varens',
  heather: 'Heide',
};
groups['Bomen en erf'] = {
  apple: 'Appelboom',
  olive: 'Olijfboom',
  oak: 'Eik',
  beech: 'Beuk',
  birch: 'Berk',
  poplar: 'Populier',
  bale: 'Strobaal',
  silage: 'Kuilvoerbaal',
  woodpile: 'Houtstapel',
  hayrack: 'Hooiruif',
};
groups['Tuinen en straatmeubilair'] = Object.fromEntries(
  Object.entries(catalog)
    .filter(([id, o]) => o.label)
    .map(([id, o]) => [id, o.label])
);
for (const name of Object.keys(groups)) $('filter').append(new Option(name, name));
$('filter').onchange = () => {
  $('query').value = '';
  list();
  const id = $('choices').querySelector('button')?.dataset.name;
  if (id) choose(id);
};
for (const k of Object.keys(materials)) surf.Materialen[k] = k[3].toUpperCase() + k.slice(4);
const file = id => (catalog[id]?.zone ? 'huizen/' : 'models/') + id + '.glb';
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
  if (catalog[current]?.zone) dist = 0.87;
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
  if (obj)
    obj.traverse(m => {
      if (m.isMesh) m.material.wireframe = wire;
    });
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
  if (!materials[id]) return (await loader.loadAsync(file(id))).scene;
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
  $('title').textContent = label[id] + (catalog[id]?.region ? ' · ' + catalog[id].region : '');
  $('links').replaceChildren();
  $('status').textContent = 'Laden…';
  $('stamp').textContent = texMode ? 'PBR   /   768 PX' : '3D   /   glTF 2.0';
  if (!texMode) {
    const item = catalog[id];
    $('meta').textContent =
      item.m.map(v => v.toLocaleString('nl-NL', { maximumFractionDigits: 2 })).join(' × ') +
      ' m   ·   ' +
      item.triangles.toLocaleString('nl-NL') +
      ' driehoeken';
    $('file').textContent = id + '.glb';
    link('Download GLB ↓', file(id));
  } else {
    const item = materials[id];
    $('meta').textContent =
      '768 × 768 px   ·   ' + String(item.scale).replace('.', ',') + ' m per herhaling   ·   Europa';
    $('file').textContent = id;
    for (const [k, text] of [
      ['color', 'Kleur ↓'],
      ['normal', 'Normal ↓'],
      ['rough', 'Ruwheid ↓'],
    ])
      link(text, 'textures/' + item.files[k]);
  }
  try {
    if (!cache.has(id)) cache.set(id, load(id));
    if (cache.size > 7) {
      const first = cache.keys().next().value;
      if (first !== id) {
        const old = cache.get(first);
        cache.delete(first);
        old
          .then(g =>
            g.traverse(m => {
              if (m.isMesh) {
                m.geometry.dispose();
                for (const t of ['map', 'normalMap', 'roughnessMap']) m.material[t]?.dispose();
                m.material.dispose();
              }
            })
          )
          .catch(() => {});
      }
    }
    const next = await cache.get(id);
    if (seq !== token) return;
    if (obj) scene.remove(obj);
    obj = next;
    obj.position.setScalar(0);
    obj.scale.setScalar(1);
    obj.traverse(m => {
      if (m.isMesh) {
        m.material.side = T.DoubleSide;
        m.material.wireframe = wire;
        m.castShadow = m.receiveShadow = true;
      }
    });
    const box = new T.Box3().setFromObject(obj),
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
      if (!texMode && $('filter').value && $('filter').value !== cat) continue;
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
  $('filter').hidden = on;
  $('filter').value = '';
  texMode = on;
  $('mod').setAttribute('aria-pressed', !on);
  $('mat').setAttribute('aria-pressed', on);
  $('query').value = '';
  $('query').placeholder = on ? 'Zoek een materiaal…' : 'Zoek een model…';
  list();
  choose(id);
}
$('mod').onclick = () => tab(false, 'laagland_dorp');
$('mat').onclick = () => tab(true, 'eu_klinker');
$('query').oninput = list;
const id = location.hash.slice(1);
tab(Object.hasOwn(materials, id), Object.hasOwn(label, id) ? id : 'laagland_dorp');
