// Garagefiets 3D · de scène (three.js r187, WebGPU of WebGL 2): wereld en tegels laden, terrein en weg,
// bomen, gras en objecten als instances, fietser en camera, licht en weer, automatische kwaliteit.
// Hoogte op het terrein: heightAt (zelfde driehoeken als h_at in app3d/world.py). Minimap: minimap.js.
import { roadside } from './undergrowth.js';
import { meadow } from './gras.js';
import { wildeBerm } from './berm.js';
import { bosrand } from './verte.js';
import { baan, DUUR } from './vlucht.js';
import { zetPoorten } from './poorten.js';
import { puien } from './puien.js';
import { zetLeven, beweegLeven, ruimLeven, levenStats, levenOpnieuw, levenBotsingen } from './leven.js';
import { armenOpRit } from './verkeer.js';
import { zetSfeer, beweegSfeer, bijPubliek, rookBij, sfeerStand, sfeerOpnieuw } from './sfeer.js';
import { plaats as zetBouwdoos } from './bouwdoos/plaatsen.js';
import { addRoadMesh, clearMask, isRoadMesh, onSideRoad } from './wegmasker.js';
let verge;
import { deelTexturen } from './delen.js';
import { Hoogteraster } from './raster.js';
import { NabijeBomen, zetZon } from './nabijebomen.js';
import { MIDDEN, NABIJ, kijker, opLaag } from './lagen.js';
import { reflectLake, zoekWater, captures } from './reflection.js';
import { fx, toon, zonrand } from './effecten.js';
import { maakVerteland } from './verteland.js';
import { afwerking } from './afwerking.js';
import { ambientPass } from './ambient.js';
import { prepareWoodland, grow, verreBoom } from './woodland.js';
import { grasTint, streekOp } from './biome.js';
import { groeikracht, karakterVan, laadKarakter, sneeuwgrens } from './karakter.js';
import { solar, seasonSetting } from './daylight.js';
let season = 'zomer',
  minute = -1,
  skyProbe;
import { registerDetails, updateDetails } from './lod.js';
import * as gpu3 from './gpu.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { setupEurope, modelgrens, scatter, europeRange, fields } from './europa.js';
import { finish, distant, lightField, dusk } from './luci.js';
import { loadLario, placeLario, animateLario, detailRange, retaining } from './lario.js';
// Garagefiets 3D – de wereld tekenen (three.js), tegels streamen, fietser en camera.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { Regelaar } from './regelaar.js';
import { meetKosten } from './kosten.js';
import {
  SCHADUW,
  Tempo,
  computer,
  deelVoor,
  grasDeel,
  herken,
  kiesProfiel,
  korteNaam,
  metNieuwBeeld,
  pixelGrens,
  profielVoor,
} from './profiel.js';
import { maakWegindex } from './wegindex.js';
import { tegelplan, voortgang, wachttijd } from './tegelplan.js';
import { buildRider, updateLegs, removeRider } from './rider.js';
import { maakRijlijn, maakAfstand, veer } from './rijlijn.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { cycleMap, drawMinimap, indexMap } from './minimap.js';

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let renderer,
  scene,
  camera,
  sky,
  sun,
  hemi,
  W = null,
  slug = null;
// zijwegen (app3d/zijwegen.py): eigen mesh per oppervlak, naast 'roads' (asfalt)
const SIDE = ['tracks', 'setts', 'pavement', 'shoulders', 'marks'];
let roadGroup = null,
  rider = null,
  riderShadow = null,
  startLine = null,
  finishLine = null;
const tiles = new Map(); // id -> {group, state}
const Q = {
  pixelRatio: 1,
  drawDist: 900,
  density: 1,
  grass: 1,
  shadows: 2048,
  photoGround: false,
  fpsHist: [],
  last: performance.now(),
  showFps: false,
  auto: true,
  cam: 7,
};
let larioSky = null,
  euLight = null;
let rand = null; // verre bosrand (verte.js)
let highClouds = null,
  clouds = null,
  far = null,
  grass = null,
  grassAt = -1e9;
const HG = new Hoogteraster(); // hoogte en grondkleur van de geladen terreintegels
let crank = 0,
  wheelRot = 0,
  camPos = null,
  camLook = null;
let profiel = profielVoor('desktop'); // wat het beeld op deze computer mag kosten (profiel.js)
export const state = { d: 0, v: 0, cadence: 0, power: 0, running: false, colors: null };

// ------------------------------------------------------------------ textures (procedureel, geen bestanden nodig)
function canvasTex(w, h, draw, repeat = true) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 4;
  return t;
}
// doorzichtige pixels krijgen de kleur van de plant zelf: anders kleuren de randen (en verderop alles) zwart
function bleedAlpha(t, rgb) {
  const c = t.image,
    d = c.getContext('2d').getImageData(0, 0, c.width, c.height),
    px = d.data;
  for (let i = 0; i < px.length; i += 4)
    if (px[i + 3] < 250) {
      const a = px[i + 3] / 255;
      px[i] = px[i] * a + rgb[0] * (1 - a);
      px[i + 1] = px[i + 1] * a + rgb[1] * (1 - a);
      px[i + 2] = px[i + 2] * a + rgb[2] * (1 - a);
    }
  const dt = new THREE.DataTexture(px, c.width, c.height);
  dt.flipY = true;
  dt.colorSpace = t.colorSpace;
  dt.wrapS = t.wrapS;
  dt.wrapT = t.wrapT;
  dt.generateMipmaps = true;
  dt.minFilter = THREE.LinearMipmapLinearFilter;
  dt.magFilter = THREE.LinearFilter;
  dt.anisotropy = t.anisotropy;
  dt.needsUpdate = true;
  return dt;
}
const TEX = {};
// ------------------------------------------------------------------ echte materialen (CC0-bibliotheek op de NAS)
const A = {}; // categorie -> { map, normalMap, roughnessMap, alphaMap, scale }
let assetsLoaded = false,
  windU = { value: 0 };
/** Laadt de materialen, één keer. Wat ontbreekt, wordt een eenvoudige getekende textuur. */
async function loadAssets() {
  if (assetsLoaded) return;
  assetsLoaded = true;
  let man = {};
  try {
    man = await (await fetch('/assets/_/assets.json')).json();
  } catch {}
  const local = '/static3d/packs/lario/textures/';
  const extra = await (await fetch(local + 'assets.json')).json();
  man = { ...extra, ...man };
  const tl = new THREE.TextureLoader();
  const load = (f, srgb) =>
    new Promise(res =>
      tl.load(
        (extra[f.split('/')[0]] === man[f.split('/')[0]] ? local : '/assets/') + f,
        t => {
          t.wrapS = t.wrapT = THREE.RepeatWrapping;
          t.anisotropy = 8;
          if (srgb) t.colorSpace = THREE.SRGBColorSpace;
          res(t);
        },
        undefined,
        () => res(null)
      )
    );
  await Promise.all(
    Object.entries(man)
      .filter(([k]) => k !== 'hdri')
      .map(async ([cat, m]) => {
        const f = m.files || {};
        const [map, normalMap, roughnessMap, alphaMap] = await Promise.all([
          f.color && load(f.color, true),
          f.normal && load(f.normal),
          f.rough && load(f.rough),
          f.opacity && load(f.opacity),
        ]);
        if (map) A[cat] = { map, normalMap, roughnessMap, alphaMap, scale: m.scale || 2 };
      })
  );
  // eigen wegdek (tools/asfalt.py) in plaats van het asfalt uit een bibliotheek
  const weg = await Promise.all(
    [
      ['asfalt', true],
      ['asfalt-relief', false],
      ['asfalt-ruw', false],
      ['wegleven', false],
    ].map(([n, srgb]) =>
      tl.loadAsync(new URL(`./packs/weg/${n}.jpg`, import.meta.url).href).then(t => {
        t.wrapS = t.wrapT = THREE.RepeatWrapping;
        t.anisotropy = 16;
        if (srgb) t.colorSpace = THREE.SRGBColorSpace;
        return t;
      })
    )
  ).catch(() => null);
  if (weg)
    A.asphalt = { map: weg[0], normalMap: weg[1], roughnessMap: weg[2], leven: weg[3], alphaMap: null, scale: 2 };
  // Streets GL-texturen (MIT, meegeleverd): stenen keermuren altijd (lijken op de echte Italiaanse muren), de rest als aanvulling
  const SG = new URL('./packs/streetsgl/', import.meta.url).href;
  const sgl = (f, srgb) =>
    new Promise(res =>
      tl.load(
        SG + f,
        t => {
          t.wrapS = t.wrapT = THREE.RepeatWrapping;
          t.anisotropy = 8;
          if (srgb) t.colorSpace = THREE.SRGBColorSpace;
          res(t);
        },
        undefined,
        () => res(null)
      )
    );
  await Promise.all(
    [
      ['stone', 'stone_wall', 3.2, true],
      ['gravel', 'gravel', 2.5, false],
      ['paving', 'pavement', 3, false],
      ['cobble', 'cobblestone', 2.2, false],
      ['rock', 'rock', 4, false],
      ['forest_floor', 'forest_floor', 3, false],
    ].map(async ([cat, f, sc, force]) => {
      if (A[cat] && !force) return;
      const [map, normalMap] = await Promise.all([sgl(f + '_diffuse.jpg', true), sgl(f + '_normal.jpg', false)]);
      if (map) A[cat] = { map, normalMap, roughnessMap: null, alphaMap: null, scale: sc, sgl: true };
    })
  );
  // A roughness or height image is linear data. Never pass it through sRGB.
  const detail = async name => {
    const t = await tl.loadAsync(new URL('./packs/woodland/' + name + '.png', import.meta.url));
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 4;
    return t;
  };
  await Promise.all([
    loadModels(),
    loadCover(),
    loadGrass3D(),
    (async () => {
      const [stone, relief, soil, stoneNormal, soilNormal, soilRough] = await Promise.all(
        ['rock-rough', 'rock-height', 'soil-height', 'rock-normal', 'soil-normal', 'soil-rough'].map(detail)
      );
      if (A.rock?.sgl) {
        A.rock.normalMap = stoneNormal;
        A.rock.roughnessMap = stone;
        A.rock.relief = relief;
      }
      A.forestfloor ||= A.forest_floor;
      A.soilDetail = soil;
      A.soilNormal = soilNormal;
      A.soilRough = soilRough;
      for (const t of [soilNormal, soilRough]) t.repeat.set(0.53, 0.53);
    })(),
  ]);
  COVER.sort((a, b) => a.name.localeCompare(b.name));
  const fern = COVER.find(c => c.name === 'Fern_1'); // varens in het bos: het meegeleverde model als er geen ander is
  if (fern && !EXT.fern?.length) EXT.fern = [{ shadow: false, parts: fern.parts }];
  if (man.hdri)
    new HDRLoader().load('/assets/_/sky.hdr', hdr => {
      hdr.mapping = THREE.EquirectangularReflectionMapping;
      scene.environment = hdr;
      scene.environmentIntensity = 0.55;
    });
}
// echte 3D-modellen (Poly Haven, CC0): per soort een paar varianten, geschaald naar een vaste hoogte
const EXT = {};
/** Laadt de gedownloade 3D-modellen. Zonder die modellen gebruiken we de eigen eenvoudige vormen. */
async function loadModels() {
  let man = {};
  try {
    man = await (await fetch('/assets/models/models.json')).json();
  } catch {
    return;
  }
  const gl = new GLTFLoader();
  // bomen en struiken komen van de boomgenerator (dichtbij) en de lichte kaartjesbomen (verder weg): gescande
  // boommodellen zijn honderdduizenden driehoeken en maken het beeld onbruikbaar traag
  await Promise.all(
    Object.entries(man)
      .filter(([k, v]) => Array.isArray(v) && !['tree', 'conifer', 'bush'].includes(k))
      .map(async ([kind, list]) => {
        for (const m of list) {
          if (/tire|tyre|wheel/i.test(m.id)) continue;
          try {
            const g = await gl.loadAsync('/assets/models/' + m.gltf);
            g.scene.updateMatrixWorld(true);
            const box = new THREE.Box3().setFromObject(g.scene),
              size = box.getSize(new THREE.Vector3());
            if (size.y < 1e-3) continue;
            const s = (m.height || 1) / size.y,
              c = box.getCenter(new THREE.Vector3());
            const norm = new THREE.Matrix4()
              .makeScale(s, s, s)
              .multiply(new THREE.Matrix4().makeTranslation(-c.x, -box.min.y, -c.z));
            const parts = [];
            g.scene.traverse(o => {
              if (!o.isMesh) return;
              const geo = o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(norm, o.matrixWorld));
              const mat = o.material.clone();
              if (mat.map && (mat.transparent || mat.alphaMap || /leaf|leaves|foliage|twig/i.test(mat.name + o.name))) {
                mat.alphaTest = 0.45;
                mat.transparent = false;
                mat.side = THREE.DoubleSide;
              }
              parts.push({ geo, mat, tint: false });
            });
            const tris = parts.reduce(
              (a, p) => a + (p.geo.index ? p.geo.index.count : p.geo.attributes.position.count) / 3,
              0
            );
            if (tris > 6000) {
              console.info('3D-model te zwaar, overgeslagen:', m.id, Math.round(tris));
              continue;
            }
            if (parts.length) (EXT[kind] ||= []).push({ shadow: true, parts, ext: true });
          } catch (e) {
            console.warn('3D-model', m.id, e);
          }
        }
      })
  );
}
/** Laat een materiaal meebewegen met de wind. */
function windify(m, amount = 0.03) {
  if (gpu3.active) return gpu3.wind(m, amount);
  m.onBeforeCompile = sh => {
    sh.uniforms.uTime = windU;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uTime;').replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
        #ifdef USE_INSTANCING
          float ph = instanceMatrix[3].x * 0.31 + instanceMatrix[3].z * 0.17;
        #else
          float ph = 0.0;
        #endif
        float sway = max(0.0, position.y - ${amount === 0.047 ? '0.02' : '2.0'});
        transformed.x += sin(uTime * 1.6 + ph + position.y * 0.3 + position.z*.74 + position.x*.59) * ${amount.toFixed(4)} * sway;
        transformed.z += cos(uTime * 1.2 + ph * 1.3) * ${(amount * 0.8).toFixed(4)} * sway;`
    );
  };
  m.customProgramCacheKey = () => 'ezwind' + amount;
  return m;
}
// planten: achterkant van een blaadje net zo belichten als de voorkant (anders zwarte plukken in het gras)
function plantLit(m) {
  if (gpu3.active) {
    if (!m.normalNode) gpu3.foliage(m);
    return m;
  }
  const prev = m.onBeforeCompile,
    prevKey = m.customProgramCacheKey?.bind(m);
  m.onBeforeCompile = (sh, r) => {
    if (prev) prev.call(m, sh, r);
    sh.fragmentShader = sh.fragmentShader.replace(
      '#include <normal_fragment_begin>',
      THREE.ShaderChunk.normal_fragment_begin.replace(
        'float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;',
        'float faceDirection = 1.0;'
      )
    );
  };
  m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + '|plant';
  return m;
}
// ------------------------------------------------------------------ bodembedekking dichtbij: bloemen, sprieten, varens,
// paddenstoelen, kiezels (Quaternius Stylized Nature MegaKit, CC0; meegeleverd in packs/megakit)
const COVER = []; // {parts, w (kans), green (alleen op gras), h}
async function loadCover() {
  const gl = new GLTFLoader(),
    base = new URL('./packs/megakit/', import.meta.url).href;
  const spec = [
    ['Grass_Wispy_Tall', 0.55, 30, true],
    ['Grass_Wispy_Short', 0.4, 30, true],
    ['Flower_3_Group', 0.45, 7, true],
    ['Flower_4_Group', 0.5, 6, true],
    ['Clover_1', 0.25, 10, true],
    ['Fern_1', 0.7, 6, true],
    ['Bush_Common_Flowers', 0.9, 3, true],
    ['Mushroom_Common', 0.12, 2, true],
    ['Plant_7_Big', 0.12, 6, true],
    ['Pebble_Round_1', 0.06, 8, false],
    ['Pebble_Round_2', 0.06, 8, false],
    ['Pebble_Round_3', 0.06, 8, false],
  ];
  await Promise.all(
    spec.map(async ([name, H, w, green]) => {
      try {
        const g = await gl.loadAsync(base + name + '.gltf');
        g.scene.updateMatrixWorld(true);
        const box = new THREE.Box3().setFromObject(g.scene),
          size = box.getSize(new THREE.Vector3()),
          c = box.getCenter(new THREE.Vector3());
        const sc = H / Math.max(size.y, 1e-3);
        const norm = new THREE.Matrix4()
          .makeScale(sc, sc, sc)
          .multiply(new THREE.Matrix4().makeTranslation(-c.x, -box.min.y, -c.z));
        const parts = [];
        g.scene.traverse(o => {
          if (!o.isMesh) return;
          const m = deelTexturen('megakit', o.material.clone());
          m.vertexColors = false;
          // De pollen en varens zijn van zichzelf felgeel-groen: in de schaduw van een bos leken ze licht te geven (15.10.1).
          if (/^Grass_Wispy/.test(name)) m.color.setRGB(0.3, 0.4, 0.42);
          if (/^Fern/.test(name)) m.color.setRGB(0.36, 0.48, 0.45);
          if (m.alphaTest || m.transparent) {
            m.alphaTest = Math.max(m.alphaTest, 0.35);
            m.transparent = false;
            m.side = THREE.DoubleSide;
          }
          parts.push({
            geo: o.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(norm, o.matrixWorld)),
            mat: green ? plantLit(windify(m, 0.08)) : windify(m, 0),
          });
        });
        if (parts.length) COVER.push({ name, parts, w, green, ims: null });
      } catch (e) {
        console.warn('bodembedekking', name, e);
      }
    })
  );
}
let coverAt = -1e9;
/** Strooit bodembedekking rond de fietser in het klassieke beeld, elke 12 meter opnieuw. */
function updateCover(d) {
  if (!COVER.length || Math.floor(d / 12) === Math.floor(coverAt / 12)) return;
  coverAt = d;
  const N = Math.round(500 * Q.grass),
    tot = COVER.reduce((a, c) => a + c.w, 0),
    dummy = new THREE.Object3D();
  const lists = COVER.map(() => []);
  for (let tries = 0, n = 0; n < N && tries < N * 3; tries++) {
    const strip = Math.floor(d / 12) - 1 + (tries % 7),
      rnd = stripRandom(strip, Math.floor(tries / 7), 29375);
    const dd = strip * 12 + rnd() * 12;
    if (dd < 0 || dd > W.length) continue;
    const p = posAt(dd),
      w = widthAt(W, dd) / 2;
    const side = rnd() < 0.5 ? -1 : 1,
      lat = side * (w + 0.6 + Math.pow(rnd(), 1.6) * 14);
    const x = p.x + Math.cos(p.h) * lat + (rnd() - 0.5) * 2,
      z = p.z + Math.sin(p.h) * lat + (rnd() - 0.5) * 2;
    const h = heightAt(x, z);
    if (!h || onRoad(x, z, W.lario || W.europa ? 2.2 : 0.4) || onSideRoad(x, z, 0.8)) continue;
    let r = rnd() * tot,
      k = 0;
    while (r > COVER[k].w && k < COVER.length - 1) {
      r -= COVER[k].w;
      k++;
    }
    if (season === 'winter' && /Flower|Clover|Fern/.test(COVER[k].name)) continue;
    if (/Flower|Clover/.test(COVER[k].name) && streekOp(W)) continue; // bloemen komen dan uit de streek (berm.js)
    if (COVER[k].green !== !!h.green) continue;
    dummy.position.set(x, h.y - 0.02, z);
    dummy.rotation.set(0, rnd() * 6.28, 0);
    dummy.scale.setScalar(0.7 + rnd() * 0.6);
    dummy.updateMatrix();
    lists[k].push(dummy.matrix.clone());
    n++;
  }
  COVER.forEach((c, k) => {
    const ms = lists[k];
    if (!c.ims || c.ims[0].instanceMatrix.count < ms.length) {
      c.ims?.forEach(im => {
        scene.remove(im);
        im.dispose();
      });
      c.ims = c.parts.map(p => {
        const im = new THREE.InstancedMesh(p.geo, p.mat, Math.max(ms.length, 64));
        im.frustumCulled = false;
        im.receiveShadow = true;
        scene.add(im);
        return im;
      });
    }
    c.ims.forEach(im => {
      ms.forEach((m, i) => im.setMatrixAt(i, m));
      im.count = ms.length;
      im.instanceMatrix.needsUpdate = true;
    });
  });
}
const HI_TREES = 60;
let vakken4 = null; // de schaduwvakken van het nieuwe beeld (beeld.js): vier op de desktop, twee op een laptop
let bomen = null; // nabijebomen.js: kiest per beeld en per schaduwvak welke bomen getekend worden
const BOOMSTRAAL = 210; // m; verder weg staat er nooit een volledige boom
let nearAt = { x: 1e9, z: 1e9 }; // waar de bomen voor het laatst gekozen zijn
const ZERO = new THREE.Matrix4().makeScale(0, 0, 0);
/** Kiest welke bomen dichtbij genoeg zijn voor het volledige model; de rest blijft een foto. */
function updateNearTrees(x, z) {
  if (Math.hypot(x - nearAt.x, z - nearAt.z) < 8) return;
  nearAt = { x, z };
  const R = Q.modern ? BOOMSTRAAL * Math.min(1, 0.4 + 0.6 * Q.density) : 90 + 70 * Math.min(1.7, Q.density),
    cap = Q.software
      ? 38
      : Q.integrated
        ? 90
        : Q.modern
          ? Math.round(560 * Math.min(1, Q.density))
          : Math.round(70 + 90 * Math.min(1, Q.density));
  const cand = [];
  const ver = R + W.tile * 0.75;
  for (const rec of tiles.values())
    for (const e of rec.group?.userData.veg || []) {
      if ((rec.x - x) ** 2 + (rec.z - z) ** 2 > ver * ver) break;
      e.arr.forEach((p, i) => {
        // struiken en heggen tellen minder zwaar mee dan bomen: daar volstaat op 70 m de verre versie
        const d2 = ((p[0] - x) ** 2 + (p[2] - z) ** 2) * (e.small ? 9 : 1);
        if (d2 < R * R) cand.push([d2, e, i]);
      });
    }
  cand.sort((a, b) => a[0] - b[0]);
  cand.length = Math.min(cand.length, cap);
  const want = new Map();
  cand.forEach(([, e, i]) => (want.get(e) || want.set(e, new Set()).get(e)).add(i));
  // eenvoudige bomen terugzetten of verbergen
  for (const rec of tiles.values())
    for (const e of rec.group?.userData.veg || []) {
      const w = want.get(e) || new Set();
      let ch = false;
      for (const i of e.hidden)
        if (!w.has(i)) {
          e.ims.forEach(im => im.setMatrixAt(i, e.mats[i]));
          ch = true;
        }
      for (const i of w)
        if (!e.hidden.has(i)) {
          e.ims.forEach(im => im.setMatrixAt(i, ZERO));
          ch = true;
        }
      e.hidden = w;
      if (ch)
        e.ims.forEach(im => {
          im.instanceMatrix.needsUpdate = true;
        });
    }
  // echte bomen: welke variant in beeld, welke in de schaduw
  const kies = (vs, p) => vs[((Math.round(p[0] * 7 + p[2] * 13) % vs.length) + vs.length) % vs.length];
  bomen ||= new NabijeBomen(scene, vakken4?.begin);
  bomen.zet(
    cand.map(([d2, e, i], nr) => {
      // nieuw beeld: de dichtstbijzijnde bomen in volle uitvoering, daarachter dezelfde bomen lichter
      const p = e.arr[i],
        licht = kies(e.mids || e.variants, p),
        schaduw = e.laag ? kies(e.laag, p) : licht,
        ver = nr >= HI_TREES * Q.density || d2 > 72 * 72;
      e.ver ||= { parts: [{ geo: e.ims[0].geometry, mat: e.ims[0].material }] };
      return {
        v: e.mids && ver ? licht : kies(e.variants, p),
        l: licht,
        s: schaduw,
        ver: e.ver,
        m: e.mats[i],
        schaal: p[3],
      };
    })
  );
}
// PBR-materiaal uit de bibliotheek; uv in meters -> herhaling volgens de tegelgrootte van het materiaal
function pbr(cat, opts = {}, fallback = null) {
  const a = A[cat];
  const p = { vertexColors: true, side: THREE.DoubleSide, roughness: 0.85, metalness: 0, ...opts };
  if (a) {
    const rep = t => {
      if (!t) return t;
      const c = t.clone();
      c.repeat.set(1 / a.scale, 1 / a.scale);
      c.needsUpdate = true;
      return c;
    };
    Object.assign(p, { map: rep(a.map), normalMap: rep(a.normalMap), roughnessMap: rep(a.roughnessMap) });
    if (a.roughnessMap) p.roughness = 1;
  } else if (fallback) {
    const c = fallback.clone();
    c.repeat.set(1 / 3, 1 / 3);
    c.needsUpdate = true;
    p.map = c;
  }
  if (a?.relief && cat === 'rock') {
    p.displacementMap = a.relief;
    p.displacementScale = 0.039;
    p.displacementBias = -0.0195;
    // Keep rock faces together by displacing along shared radial normals.
  }
  const m = new THREE.MeshStandardMaterial(p);
  return a && TILED.includes(cat) ? antiTile(m) : m;
}
// verwering op pleisterwerk: optrekkend vocht onderaan, regenstrepen van boven, vlekken (zoals in de Italiaanse dorpjes)
function weather(m) {
  if (gpu3.active) {
    return m;
  }
  const prev = m.onBeforeCompile,
    prevKey = m.customProgramCacheKey?.bind(m);
  m.onBeforeCompile = (sh, r) => {
    if (prev) prev.call(m, sh, r);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWpW;')
      .replace(
        '#include <worldpos_vertex>',
        '#include <worldpos_vertex>\nvWpW = (modelMatrix * vec4(transformed, 1.0)).xyz;'
      );
    sh.fragmentShader = sh.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vWpW;
float wh(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float wn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(wh(i), wh(i + vec2(1, 0)), f.x), mix(wh(i + vec2(0, 1)), wh(i + vec2(1, 1)), f.x), f.y); }`
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
{ float u = vWpW.x * 0.7 + vWpW.z * 0.7;
  float streak = smoothstep(0.55, 0.9, wn(vec2(u * 2.3, vWpW.y * 0.08))) * smoothstep(0.3, 0.8, wn(vec2(u * 0.4, 7.0)));
  float blot = smoothstep(0.5, 0.85, wn(vec2(u * 0.35, vWpW.y * 0.35)) * wn(vec2(u * 1.1 + 3.0, vWpW.y * 0.9)) * 1.6);
  float g = clamp(streak * 0.22 + blot * 0.16, 0.0, 0.42);
  diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(0.62, 0.6, 0.55), g);
  diffuseColor.rgb *= 0.93 + 0.14 * wn(vec2(u * 0.15, vWpW.y * 0.15)); }`
      );
  };
  m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + '|weather';
  return m;
}
// asfalt dat geleefd heeft: reparatievlakken, lichtere rijsporen, donkere randen en fijne scheuren (uv = meters dwars, meters langs)
function roadWear(m) {
  if (gpu3.active) {
    return m;
  }
  const prev = m.onBeforeCompile,
    prevKey = m.customProgramCacheKey?.bind(m);
  m.onBeforeCompile = (sh, r) => {
    if (prev) prev.call(m, sh, r);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vRw;')
      .replace('#include <uv_vertex>', '#include <uv_vertex>\nvRw = uv;');
    sh.fragmentShader = sh.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec2 vRw;
float rh(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
float rn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(rh(i), rh(i + vec2(1, 0)), f.x), mix(rh(i + vec2(0, 1)), rh(i + vec2(1, 1)), f.x), f.y); }`
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
{ float lat = vRw.x, d = vRw.y;
  // reparatievlakken: rechthoeken van 2-9 m, net iets donkerder of lichter
  float cell = floor(d / 11.0); float hsh = rh(vec2(cell, 3.7));
  float p0 = 11.0 * cell + hsh * 4.0, p1 = p0 + 2.0 + rh(vec2(cell, 9.1)) * 7.0;
  float side = rh(vec2(cell, 1.3)) < 0.5 ? -1.0 : 1.0; float lw = 0.8 + rh(vec2(cell, 5.5)) * 1.6;
  float inP = step(0.62, hsh) * step(p0, d) * step(d, p1) * step(0.2, lat * side) * step(lat * side, 0.2 + lw);
  diffuseColor.rgb *= mix(1.0, rh(vec2(cell, 7.7)) < 0.6 ? 0.78 : 1.12, inP);
  // rijsporen iets lichter (gepolijst), randen donkerder en vlekkerig
  float track = exp(-pow((abs(lat) - 1.1) / 0.45, 2.0));
  diffuseColor.rgb *= 1.0 + 0.06 * track;
  diffuseColor.rgb *= 0.92 + 0.08 * rn(vec2(lat * 1.3, d * 0.25));
  // scheuren: dunne slingerende lijntjes, alleen hier en daar
  float cz = rn(vec2(lat * 0.9 + 17.0, d * 0.11));
  float crack = smoothstep(0.012, 0.0, abs(rn(vec2(lat * 2.2, d * 0.7)) - 0.5)) * step(0.76, cz);
  diffuseColor.rgb *= 1.0 - 0.35 * crack;
}`
      );
  };
  m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + '|wear';
  return m;
}
// texturen in wereldmeters (muren die per stuk worden uitgerekt): stenen blijven even groot
function worldUV(m, scale) {
  if (gpu3.active) {
    return m;
  }
  const prev = m.onBeforeCompile,
    prevKey = m.customProgramCacheKey?.bind(m);
  m.onBeforeCompile = (sh, r) => {
    if (prev) prev.call(m, sh, r);
    sh.vertexShader = sh.vertexShader.replace(
      '#include <uv_vertex>',
      `#include <uv_vertex>
      {
        #ifdef USE_INSTANCING
          mat4 wm = modelMatrix * instanceMatrix;
        #else
          mat4 wm = modelMatrix;
        #endif
        vec3 wp = (wm * vec4(position, 1.0)).xyz; vec3 wn = normalize(mat3(wm) * normal);
        vec2 wuv = (abs(wn.y) > 0.7 ? wp.xz : vec2(abs(wn.x) > abs(wn.z) ? wp.z : wp.x, wp.y)) / ${scale.toFixed(3)};
        #ifdef USE_MAP
          vMapUv = wuv;
        #endif
        #ifdef USE_NORMALMAP
          vNormalMapUv = wuv;
        #endif
        #ifdef USE_ROUGHNESSMAP
          vRoughnessMapUv = wuv;
        #endif
      }`
    );
  };
  m.customProgramCacheKey = () => (prevKey ? prevKey() : '') + '|wuv' + scale;
  return m;
}
// tegelpatroon breken: de textuur nog eens groot en gedraaid bemonsteren en daarmee de helderheid en kleur laten golven
function antiTile(m) {
  if (gpu3.active) {
    return m;
  }
  const prev = m.onBeforeCompile,
    prevKey = m.customProgramCacheKey?.bind(m);
  m.onBeforeCompile = (sh, r) => {
    if (prev) prev.call(m, sh, r);
    sh.fragmentShader = sh.fragmentShader.replace(
      '#include <map_fragment>',
      `#ifdef USE_MAP
      vec4 sampledDiffuseColor = texture2D(map, vMapUv);
      vec2 aUv = mat2(0.8, -0.6, 0.6, 0.8) * vMapUv * 0.37 + vec2(0.31, 0.71);
      vec3 rot = texture2D(map, aUv).rgb;
      vec3 avg = textureLod(map, vec2(0.5), 12.0).rgb;
      float big = dot(texture2D(map, vMapUv * 0.061 + vec2(0.13, 0.57)).rgb, vec3(0.333)) / max(0.04, dot(avg, vec3(0.333)));
      sampledDiffuseColor.rgb = mix(sampledDiffuseColor.rgb, rot, 0.35) * clamp(0.55 + 0.45 * big, 0.78, 1.2);
      diffuseColor *= sampledDiffuseColor;
    #endif`
    );
  };
  m.customProgramCacheKey = () => 'at-' + (prevKey ? prevKey() : '');
  m.needsUpdate = true;
  return m;
}
const TILED = ['asphalt', 'grass', 'paving', 'gravel', 'rock', 'cobble', 'ground', 'forestfloor'];
const rnd = (a, b) => a + Math.random() * (b - a);
/** Getekende texturen voor als er geen foto's zijn: gevel, dak, weg en strepen. */
function textures() {
  // gevel (zonder foto): muur met voegen, ramen met kozijn en vensterbank; vermenigvuldigd met de gevelkleur
  TEX.facade = canvasTex(256, 256, (x, w, h) => {
    x.fillStyle = '#f2f2f2';
    x.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 8) {
      x.fillStyle = 'rgba(0,0,0,.07)';
      x.fillRect(0, y, w, 1);
      for (let k = ((y / 8) % 2) * 12; k < w; k += 24) x.fillRect(k, y, 1, 8);
    }
    x.fillStyle = '#2e343b';
    x.fillRect(70, 62, 116, 120);
    const sky = x.createLinearGradient(0, 66, 0, 178);
    sky.addColorStop(0, '#a9bfd3');
    sky.addColorStop(1, '#4e6274');
    x.fillStyle = sky;
    x.fillRect(78, 70, 100, 104);
    x.fillStyle = 'rgba(255,255,255,.18)';
    x.beginPath();
    x.moveTo(78, 70);
    x.lineTo(130, 70);
    x.lineTo(78, 140);
    x.fill();
    x.fillStyle = '#fafafa';
    x.fillRect(124, 70, 8, 104);
    x.fillRect(78, 116, 100, 6);
    x.fillRect(64, 54, 128, 10);
    x.fillRect(64, 182, 128, 8);
  });
  TEX.asphalt = canvasTex(256, 256, (x, w, h) => {
    const img = x.createImageData(w, h);
    for (let i = 0; i < w * h; i++) {
      const v = 185 + Math.random() * 70 - (Math.random() < 0.03 ? 60 : 0);
      img.data.set([v, v, v * 1.01, 255], i * 4);
    }
    x.putImageData(img, 0, 0);
    x.strokeStyle = 'rgba(40,40,40,.25)';
    for (let k = 0; k < 6; k++) {
      x.beginPath();
      x.moveTo(rnd(0, w), rnd(0, h));
      for (let j = 0; j < 4; j++) x.lineTo(rnd(0, w), rnd(0, h));
      x.stroke();
    }
  });
  TEX.grass = canvasTex(256, 256, (x, w, h) => {
    x.fillStyle = '#d8d8d8';
    x.fillRect(0, 0, w, h);
    for (let i = 0; i < 5000; i++) {
      const v = rnd(150, 255);
      x.fillStyle = `rgb(${v * 0.95},${v},${v * 0.85})`;
      x.fillRect(rnd(0, w), rnd(0, h), 1, rnd(2, 5));
    }
  });
  // bladeren: losse blaadjes op transparante achtergrond (voor kroonkaarten); linksboven een dicht vlak (stam/kern)
  TEX.leaves = canvasTex(
    256,
    256,
    (x, w, h) => {
      x.clearRect(0, 0, w, h);
      const crown = x.createRadialGradient(128, 128, 26, 128, 128, 108);
      crown.addColorStop(0, 'rgba(124,158,105,.99)');
      crown.addColorStop(0.67, 'rgba(150,185,120,.87)');
      crown.addColorStop(1, 'rgba(120,160,103,0)');
      x.fillStyle = crown;
      x.fillRect(0, 0, w, h);
      for (let i = 0; i < 1400; i++) {
        const a = Math.random() * Math.PI * 2,
          r = Math.sqrt(Math.random()) * 118,
          cx = 128 + Math.cos(a) * r,
          cy = 128 + Math.sin(a) * r;
        const v = rnd(140, 255);
        x.fillStyle = `rgb(${v * 0.92},${v},${v * 0.8})`;
        x.save();
        x.translate(cx, cy);
        x.rotate(rnd(0, 7));
        x.beginPath();
        x.ellipse(0, 0, rnd(4, 7), rnd(2, 3.5), 0, 0, 7);
        x.fill();
        x.restore();
      }
      x.fillStyle = '#e6e6e6';
      x.fillRect(0, 0, 12, 12);
    },
    false
  );
  TEX.leaves.wrapS = TEX.leaves.wrapT = THREE.ClampToEdgeWrapping;
  TEX.needles = canvasTex(128, 128, (x, w, h) => {
    x.fillStyle = '#bdbdbd';
    x.fillRect(0, 0, w, h);
    for (let i = 0; i < 1600; i++) {
      const v = rnd(120, 255);
      x.strokeStyle = `rgb(${v * 0.9},${v},${v * 0.85})`;
      const px = rnd(0, w),
        py = rnd(0, h);
      x.beginPath();
      x.moveTo(px, py);
      x.lineTo(px + rnd(-3, 3), py + rnd(3, 8));
      x.stroke();
    }
  });
  TEX.foliage = canvasTex(128, 128, (x, w, h) => {
    x.fillStyle = '#7d8c74';
    x.fillRect(0, 0, w, h);
    for (let i = 0; i < 700; i++) {
      const v = rnd(150, 255);
      x.fillStyle = `rgb(${v * 0.9},${v},${v * 0.8})`;
      x.beginPath();
      x.ellipse(rnd(0, w), rnd(0, h), rnd(2, 4), rnd(1.5, 2.5), rnd(0, 3), 0, 7);
      x.fill();
    }
  });
  TEX.blades = canvasTex(
    128,
    128,
    (x, w, h) => {
      x.clearRect(0, 0, w, h);
      for (let i = 0; i < 60; i++) {
        const bx = rnd(6, w - 6),
          top = rnd(10, 60),
          v = rnd(160, 255);
        x.strokeStyle = `rgb(${v * 0.85},${v},${v * 0.6})`;
        x.lineWidth = rnd(1.5, 3);
        x.beginPath();
        x.moveTo(bx, h);
        x.quadraticCurveTo(bx + rnd(-6, 6), (h + top) / 2, bx + rnd(-14, 14), top);
        x.stroke();
      }
    },
    false
  );
  TEX.blades = bleedAlpha(TEX.blades, [180, 205, 120]);
  TEX.clouds = new THREE.TextureLoader().load(new URL('./packs/woodland/clouds.png', import.meta.url).href);
  TEX.clouds.colorSpace = THREE.SRGBColorSpace;
  TEX.clouds.wrapS = TEX.clouds.wrapT = THREE.RepeatWrapping;
  TEX.leaves = bleedAlpha(TEX.leaves, [70, 105, 48]);
  TEX.leaves.anisotropy = TEX.blades.anisotropy = 2;
}
function photoTex(url, repeat = true) {
  const t = new THREE.TextureLoader().load(url);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  else t.flipY = false;
  return t;
}

// ------------------------------------------------------------------ modellen voor instances
function merge(parts) {
  // parts: [geometry, color]  ->  één geometrie met vertexkleuren
  // part[2] = 'solid': uv naar het dichte vlakje linksboven in de textuur (voor stam/kern)
  const geos = parts.map(([g, c, uvMode]) => {
    const n = g.index ? g.toNonIndexed() : g;
    const col = new THREE.Color(c);
    const cnt = n.attributes.position.count,
      arr = new Float32Array(cnt * 3);
    for (let i = 0; i < arr.length; i += 3) {
      arr[i] = col.r;
      arr[i + 1] = col.g;
      arr[i + 2] = col.b;
    }
    n.setAttribute('color', new THREE.BufferAttribute(arr, 3));
    if (uvMode === 'solid' || !n.attributes.uv) {
      const uv = new Float32Array(cnt * 2);
      for (let i = 0; i < cnt; i++) {
        uv[i * 2] = 0.02;
        uv[i * 2 + 1] = 0.98;
      }
      n.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    }
    return n;
  });
  let total = geos.reduce((a, g) => a + g.attributes.position.count, 0);
  const pos = new Float32Array(total * 3),
    nrm = new Float32Array(total * 3),
    col = new Float32Array(total * 3),
    uvs = new Float32Array(total * 2);
  let o = 0;
  geos.forEach(g => {
    pos.set(g.attributes.position.array, o * 3);
    nrm.set(g.attributes.normal.array, o * 3);
    col.set(g.attributes.color.array, o * 3);
    uvs.set(g.attributes.uv.array, o * 2);
    o += g.attributes.position.count;
  });
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  out.setAttribute('color', new THREE.BufferAttribute(col, 3));
  out.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  return out;
}
const at = (g, x, y, z) => g.translate(x, y, z);
let MODELS = null;
/** Tekent een verkeersbord. */
function signTex(kind, num) {
  return canvasTex(
    128,
    128,
    x => {
      if (kind === 'sign_warn') {
        x.fillStyle = '#d0191b';
        x.beginPath();
        x.moveTo(64, 6);
        x.lineTo(124, 118);
        x.lineTo(4, 118);
        x.fill();
        x.fillStyle = '#fff';
        x.beginPath();
        x.moveTo(64, 30);
        x.lineTo(104, 106);
        x.lineTo(24, 106);
        x.fill();
        x.fillStyle = '#111';
        x.font = 'bold 44px sans-serif';
        x.textAlign = 'center';
        x.fillText('!', 64, 98);
      } else if (kind === 'sign_info') {
        x.fillStyle = '#1d5fb5';
        x.fillRect(8, 8, 112, 112);
        x.fillStyle = '#fff';
        x.fillRect(16, 16, 96, 96);
        x.fillStyle = '#1d5fb5';
        x.fillRect(22, 22, 84, 84);
      } else {
        x.fillStyle = '#d0191b';
        x.beginPath();
        x.arc(64, 64, 60, 0, 7);
        x.fill();
        x.fillStyle = '#fff';
        x.beginPath();
        x.arc(64, 64, 44, 0, 7);
        x.fill();
        if (num) {
          x.fillStyle = '#111';
          x.font = 'bold 54px sans-serif';
          x.textAlign = 'center';
          x.textBaseline = 'middle';
          x.fillText(num, 64, 68);
        }
      }
    },
    false
  );
}
// boom: stam + takken (schors) en een kroon van bladkaarten; wiegt licht in de wind
function leafMaterial(tint = 0xffffff) {
  const useA = A.leaves && A.leaves.alphaMap;
  const m = new THREE.MeshLambertMaterial({
    vertexColors: true,
    color: tint,
    side: THREE.DoubleSide,
    alphaTest: 0.34,
    map: useA ? A.leaves.map : TEX.leaves,
    alphaMap: useA ? A.leaves.alphaMap : null,
  });
  m.onBeforeCompile = sh => {
    sh.uniforms.uTime = windU;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uTime;').replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
        #ifdef USE_INSTANCING
          float ph = instanceMatrix[3].x * 0.31 + instanceMatrix[3].z * 0.17;
        #else
          float ph = 0.0;
        #endif
        float sway = max(0.0, position.y - 1.5);
        transformed.x += sin(uTime * 1.7 + ph) * 0.035 * sway;
        transformed.z += cos(uTime * 1.3 + ph * 1.3) * 0.03 * sway;`
    );
  };
  m.customProgramCacheKey = () => 'leaf' + (useA ? 'A' : 'C');
  return m;
}
function barkMaterial() {
  return A.bark ? pbr('bark', { side: THREE.FrontSide }) : new THREE.MeshLambertMaterial({ vertexColors: true });
}
/** Boomkroon van losse kaartjes blad in een ellips. */
function crownCards(n, cx, cy, cz, rx, ry, rz, size, seed, full) {
  const geos = [];
  let a = seed;
  const R = () => (a = (a * 9301 + 49297) % 233280) / 233280;
  for (let i = 0; i < n; i++) {
    // punt op/in een ellipsoïde, kaart naar buiten gericht met wat willekeur
    const th = R() * Math.PI * 2,
      ph = Math.acos(2 * R() - 1),
      rr = 0.55 + 0.45 * Math.cbrt(R());
    const x = Math.sin(ph) * Math.cos(th) * rx * rr,
      y = Math.cos(ph) * ry * rr,
      z = Math.sin(ph) * Math.sin(th) * rz * rr;
    const p = new THREE.PlaneGeometry(size * (0.8 + R() * 0.5), size * (0.8 + R() * 0.5));
    if (!full) {
      const uv = p.attributes.uv;
      for (let k = 0; k < uv.count; k++) uv.setXY(k, 0.06 + uv.getX(k) * 0.94, uv.getY(k) * 0.94);
    }
    const o = new THREE.Object3D();
    o.position.set(cx + x, cy + y, cz + z);
    o.lookAt(cx + x * 2, cy + y * 2 + (R() - 0.5), cz + z * 2);
    o.rotateZ(R() * 6.28);
    o.updateMatrix();
    p.applyMatrix4(o.matrix);
    geos.push(p);
  }
  return geos;
}
/** Stam met een paar takken. */
function branchGeos(h, seed) {
  const out = [],
    col = '#6b5a48';
  let a = seed;
  const R = () => (a = (a * 9301 + 49297) % 233280) / 233280;
  out.push([new THREE.CylinderGeometry(0.11, 0.24, h, 8).translate(0, h / 2, 0), col]);
  for (let i = 0; i < 5; i++) {
    const y = h * (0.55 + R() * 0.35),
      len = 1.2 + R() * 1.4,
      ang = R() * Math.PI * 2,
      tilt = 0.6 + R() * 0.5;
    const g = new THREE.CylinderGeometry(0.03, 0.07, len, 5).translate(0, len / 2, 0);
    g.rotateZ(tilt);
    g.rotateY(ang);
    g.translate(0, y, 0);
    out.push([g, col]);
  }
  return out;
}
/** De eigen eenvoudige modellen (bomen, lantaarns, bankjes, ...) als er geen beter model geladen is. */
function models() {
  const L = (c, extra = {}) => new THREE.MeshLambertMaterial({ vertexColors: true, color: c || 0xffffff, ...extra });
  const full = !!(A.leaves && A.leaves.alphaMap);
  const crownCol = ['#5f8f3e', '#6c9a45', '#557f36'];
  const tree = (h, cx, cy, cz, rx, ry, rz, n, size, seed) => ({
    shadow: true,
    parts: [
      { geo: merge(branchGeos(h, seed)), mat: barkMaterial() },
      {
        geo: merge(crownCards(n, cx, cy, cz, rx, ry, rz, size, seed, full).map((g, i) => [g, crownCol[i % 3]])),
        mat: leafMaterial(),
        tint: true,
      },
    ],
  });
  // den: stam + lagen hangende takkaarten, smaller naar boven
  const conGeos = [];
  for (let t = 0; t < 9; t++) {
    const y = 2.2 + t * 0.95,
      r = 2.4 * (1 - t / 10) + 0.3;
    for (let k = 0; k < 7; k++) {
      const p = new THREE.PlaneGeometry(r * 1.15, 1.4);
      if (!full) {
        const uv = p.attributes.uv;
        for (let q = 0; q < uv.count; q++) uv.setXY(q, 0.06 + uv.getX(q) * 0.94, uv.getY(q) * 0.94);
      }
      p.translate(r * 0.55, 0, 0);
      p.rotateZ(-0.45);
      p.rotateY((k / 7) * Math.PI * 2 + t * 0.4);
      p.translate(0, y, 0);
      conGeos.push([p, t % 2 ? '#2f5a35' : '#356440']);
    }
  }
  MODELS = {
    tree: tree(4.6, 0, 6.0, 0, 2.4, 1.9, 2.4, 34, 1.9, 11),
    tree2: tree(5.5, 0, 7.4, 0, 1.4, 3.2, 1.4, 30, 1.6, 23),
    conifer: {
      shadow: true,
      parts: [
        {
          geo: merge([[new THREE.CylinderGeometry(0.1, 0.28, 10, 7).translate(0, 5, 0), '#4d3828']]),
          mat: barkMaterial(),
        },
        { geo: merge(conGeos), mat: leafMaterial(0x9fb59a), tint: true },
      ],
    },
    bush: {
      shadow: true,
      parts: [
        {
          geo: merge(crownCards(16, 0, 0.9, 0, 1.1, 0.75, 1.1, 1.2, 5, full).map(g => [g, '#5a8a3c'])),
          mat: leafMaterial(),
          tint: true,
        },
      ],
    },
    hedge: {
      geo: merge([[at(new THREE.BoxGeometry(1, 1.5, 0.9), 0, 0.75, 0), '#79a85a']]),
      mat: L(0xffffff, { map: TEX.foliage }),
      shadow: true,
    },
    fence: {
      shadow: true,
      parts: [
        {
          geo: merge([
            [at(new THREE.BoxGeometry(0.05, 1.15, 0.07), -0.47, 0.57, 0), '#8a7560'],
            [at(new THREE.BoxGeometry(0.05, 1.15, 0.07), 0.47, 0.57, 0), '#8a7560'],
            [at(new THREE.BoxGeometry(1, 0.09, 0.035), 0, 0.45, 0), '#9a8468'],
            [at(new THREE.BoxGeometry(1, 0.09, 0.035), 0, 0.92, 0), '#9a8468'],
          ]),
          mat: A.wood ? pbr('wood', { side: THREE.FrontSide }) : L(),
        },
      ],
    },
    lamp: {
      geo: merge([
        [at(new THREE.CylinderGeometry(0.07, 0.1, 6, 6), 0, 3, 0), '#5c6066'],
        [at(new THREE.BoxGeometry(1.1, 0.08, 0.08), 0.5, 5.95, 0), '#5c6066'],
        [at(new THREE.BoxGeometry(0.5, 0.14, 0.25), 1.0, 5.86, 0), '#d8d8d0'],
      ]),
      mat: L(),
      shadow: true,
    },
    pole: {
      geo: merge([
        [at(new THREE.CylinderGeometry(0.11, 0.14, 8, 6), 0, 4, 0), '#6b5642'],
        [at(new THREE.BoxGeometry(1.4, 0.08, 0.08), 0, 7.5, 0), '#6b5642'],
      ]),
      mat: L(),
      shadow: true,
    },
    bench: {
      geo: merge([
        [at(new THREE.BoxGeometry(1.8, 0.06, 0.45), 0, 0.45, 0), '#7a5634'],
        [at(new THREE.BoxGeometry(1.8, 0.4, 0.06), 0, 0.7, -0.2), '#7a5634'],
        [at(new THREE.BoxGeometry(0.06, 0.45, 0.4), -0.8, 0.22, 0), '#333'],
        [at(new THREE.BoxGeometry(0.06, 0.45, 0.4), 0.8, 0.22, 0), '#333'],
      ]),
      mat: L(),
    },
    bin: { geo: merge([[at(new THREE.CylinderGeometry(0.28, 0.25, 0.9, 8), 0, 0.45, 0), '#2f5c3b']]), mat: L() },
    hydrant: { geo: merge([[at(new THREE.CylinderGeometry(0.12, 0.14, 0.7, 8), 0, 0.35, 0), '#b3261e']]), mat: L() },
    rack: { geo: merge([[at(new THREE.TorusGeometry(0.4, 0.03, 4, 12, Math.PI), 0, 0.1, 0), '#888']]), mat: L() },
    mailbox: { geo: merge([[at(new THREE.BoxGeometry(0.5, 1.1, 0.4), 0, 0.55, 0), '#e27e1b']]), mat: L() },
    trafficlight: {
      geo: merge([
        [at(new THREE.CylinderGeometry(0.07, 0.07, 3.4, 6), 0, 1.7, 0), '#333'],
        [at(new THREE.BoxGeometry(0.32, 0.9, 0.28), 0, 3.6, 0.1), '#222'],
      ]),
      mat: L(),
      shadow: true,
    },
    signpole: { geo: merge([[at(new THREE.CylinderGeometry(0.04, 0.04, 2.6, 5), 0, 1.3, 0), '#9aa0a6']]), mat: L() },
  };
  // vangrail: stuk van 4 m (vangplank + paal), metaal uit de bibliotheek
  const metal = A.metal ? pbr('metal', { side: THREE.FrontSide, metalness: 0.3, roughness: 0.5 }) : L(0xffffff);
  const beam = new THREE.BoxGeometry(1, 0.32, 0.05);
  {
    const uv = beam.attributes.uv;
    for (let q = 0; q < uv.count; q++) uv.setXY(q, uv.getX(q) * 4, uv.getY(q) * 0.3);
  }
  MODELS.guardrail = {
    shadow: true,
    parts: [
      { geo: merge([[at(beam, 0, 0.6, 0), '#c9ccd0']]), mat: metal, scaleX: true },
      { geo: merge([[at(new THREE.BoxGeometry(0.1, 0.75, 0.1), 0, 0.37, 0.08), '#9da1a6']]), mat: metal, fixed: true },
    ],
  };
  // natuurstenen muurtje (2 m), uv in meters zodat de stenen niet uitrekken
  const wallG = new THREE.BoxGeometry(1, 1.1, 0.45).translate(0, 0.55, 0);
  {
    const uv = wallG.attributes.uv;
    for (let q = 0; q < uv.count; q++) uv.setXY(q, uv.getX(q) * 2, uv.getY(q) * 1.1);
  }
  MODELS.wall = {
    shadow: true,
    parts: [
      {
        geo: merge([[wallG, '#d8d2c8']]),
        mat: worldUV(
          A.stone ? pbr('stone', { side: THREE.FrontSide }) : L(0xffffff, { map: TEX.asphalt }),
          A.stone ? A.stone.scale : 3
        ),
        scaleX: true,
      },
    ],
  };
  // reflectorpaaltje: wit met zwarte band en reflector
  MODELS.delineator = {
    geo: merge([
      [at(new THREE.BoxGeometry(0.12, 1.0, 0.1), 0, 0.5, 0), '#f2f2f0'],
      [at(new THREE.BoxGeometry(0.125, 0.25, 0.105), 0, 0.85, 0), '#1b1b1b'],
      [at(new THREE.BoxGeometry(0.05, 0.12, 0.11), 0, 0.85, 0), '#ff9a1a'],
    ]),
    mat: L(0xffffff, { emissive: 0x111111 }),
    shadow: true,
  };
  // rotsblok: vervormde bol met rots-textuur
  const rockG = new THREE.IcosahedronGeometry(0.6, 2),
    rp = rockG.attributes.position,
    nz = (x, y, z) => Math.sin(x * 5.1 + y * 2.3) * Math.cos(z * 4.7 - x * 1.9) + 0.5 * Math.sin(y * 9 + z * 7);
  for (let q = 0; q < rp.count; q++) {
    const v = new THREE.Vector3().fromBufferAttribute(rp, q);
    v.multiplyScalar(1 + 0.18 * nz(v.x, v.y, v.z));
    v.y *= 0.62;
    if (v.y < -0.1) v.y = -0.1 - (v.y + 0.1) * 0.2;
    rp.setXYZ(q, v.x * 1.25, v.y + 0.2, v.z);
  }
  rockG.computeVertexNormals();
  for (let i = 0; i < rp.count; i++) {
    const normal = new THREE.Vector3(rp.getX(i), 2 * (rp.getY(i) - 0.2), rp.getZ(i)).normalize();
    rockG.attributes.normal.setXYZ(i, normal.x, normal.y, normal.z);
  }
  {
    const uv = rockG.attributes.uv;
    for (let q = 0; q < uv.count; q++) uv.setXY(q, rp.getX(q) + rp.getZ(q) * 0.7, rp.getY(q) * 1.3);
  }
  MODELS.rock = {
    shadow: true,
    parts: [
      {
        geo: merge([[rockG, '#b4aea4']]),
        mat: A.rock ? pbr('rock', { side: THREE.FrontSide }) : L(0xffffff, { map: TEX.asphalt }),
        tint: false,
      },
    ],
  };
  // bosbodem (als er geen echte modellen zijn): boomstronk, omgevallen stam, varen
  const bark = barkMaterial();
  MODELS.stump = {
    shadow: true,
    parts: [
      { geo: merge([[new THREE.CylinderGeometry(0.28, 0.36, 0.5, 9).translate(0, 0.25, 0), '#8a7560']]), mat: bark },
    ],
  };
  MODELS.log = {
    shadow: true,
    parts: [
      {
        geo: merge([
          [new THREE.CylinderGeometry(0.22, 0.26, 4, 9).rotateZ(Math.PI / 2).translate(0, 0.2, 0), '#7d6a56'],
        ]),
        mat: bark,
      },
    ],
  };
  // gras-plukjes en bloemen: twee gekruiste kaartjes
  const tuft = new THREE.PlaneGeometry(0.7, 0.45).translate(0, 0.22, 0),
    t2 = tuft.clone().rotateY(Math.PI / 2);
  const gGeo = merge([
    [tuft, '#ffffff'],
    [t2, '#f2f6ea'],
  ]); // kleur komt per plukje (instantie), niet dubbel tinten
  {
    const nr = gGeo.attributes.normal;
    for (let i = 0; i < nr.count; i++) nr.setXYZ(i, 0, 1, 0);
  } // belicht als de grond, geen donkere plukken
  MODELS.grass = {
    geo: gGeo,
    mat: plantLit(L(0xffffff, { map: TEX.blades, alphaTest: 0.45, side: THREE.DoubleSide })),
  };
}
const signMats = new Map();
/** Materiaal van een verkeersbord, één per soort en getal. */
function signMat(kind, num) {
  const k = kind + '|' + (num || '');
  if (!signMats.has(k))
    signMats.set(
      k,
      new THREE.MeshLambertMaterial({
        map: signTex(kind, num ? String(num) : ''),
        transparent: true,
        alphaTest: 0.4,
        side: THREE.DoubleSide,
      })
    );
  return signMats.get(k);
}

// ------------------------------------------------------------------ karakter van het gebied (karakter.js)
async function zetKarakter(w) {
  w.karakter = null;
  if (w.lario)
    return gpu3.active && gpu3.setKarakter({ rots: 'C9BFB1', aarde: '8A7355', weg: { tint: 'FFFFFF', oud: 0.4 } });
  try {
    const data = await laadKarakter(),
      K = (w.karakter = karakterVan(data, w)),
      zee = w.origin?.ele ?? 0;
    K.sneeuwY = sneeuwgrens(K, season) - zee;
    K.kaalY = K.kaal - zee;
    K.winter = season === 'winter';
    const bouw = data.gebieden.find(g => g.id === K.id)?.bouw;
    K.muur = bouw?.muur
      .slice(0, 3)
      .map(m =>
        new THREE.Color('#' + m[1])
          .toArray()
          .map(v => v * (['kalkwit', 'pleister', 'crepi', 'kalk'].includes(m[0]) ? 0.86 : 0.7))
      );
    if (gpu3.active) gpu3.setKarakter(K);
  } catch (e) {
    console.warn('Gebiedskenmerken', e); // zonder kan ook: dan de gewone streek
  }
}
/** Groeit hier gras? Niet onder de sneeuw en niet in het puin boven de boomgrens. */
function begroeid(gi, gj, y) {
  const K = W.karakter;
  if (!K) return true;
  const n = Math.sin(gi * 12.9898 + gj * 78.233) * 43758.5453,
    wissel = (n - Math.floor(n) - 0.5) * 120;
  return y + wissel < Math.min(K.sneeuwY - 25, K.kaalY + 90);
}
// ------------------------------------------------------------------ wereld laden
/** Wereld laden. stap(tekst, deel) komt bij elk onderdeel langs; deel loopt van 0 tot 1. */
export async function loadWorld(s, canvas, stap = () => {}) {
  stap('Kaart van de wereld', 0.02);
  if (Q.photoState) setPhotoQuality(false);
  slug = s;
  season = seasonSetting();
  const antwoord = await fetch(`/worlds/${slug}/world.json`);
  if (!antwoord.ok) throw new Error((await antwoord.json().catch(() => ({}))).detail || 'Deze wereld is er niet');
  const w = await antwoord.json();
  w.map2d = null; // kaartlaag voor de minimap komt los binnen (mag ontbreken)
  // kasseien, beton en grind (wegdek.py). Zonder antwoord blijft het asfalt; op een trage schijf wachten we er niet op
  const dek = fetch(`/worlds/${slug}/dek.json`)
    .then(r => (r.ok ? r.json() : null))
    .then(j => j?.stukken || [])
    .catch(() => []);
  fetch(`/worlds/${slug}/map2d.json`)
    .then(r => (r.ok ? r.json() : null))
    .then(m => {
      if (m) w.map2d = indexMap(m);
    })
    .catch(() => {});
  if (!renderer) {
    stap('Videokaart starten', 0.08);
    await init(canvas);
  }
  state.d = 0;
  Q.suspended = false;
  W = null; // geen tegels laden voordat textures en materialen klaar zijn
  stap('Wegdek, muren en modellen', 0.2);
  await loadAssets();
  A.groundTint = new THREE.Color().fromArray(
    {
      lente: [0.97, 1.1, 0.9],
      zomer: [1, 1, 1],
      herfst: [1.37, 0.87, 0.7],
      winter: [1.21, 0.85, 0.98],
    }[streekOp(w) ? 'zomer' : season] // met streekgegevens kleurt heightGrid het gras zelf
  );
  stap('Bomen en struiken', 0.5);
  await zetKarakter(w);
  await prepareWoodland(w, season, plantLit, windify, renderer);
  if (euLight) {
    euLight.texture.dispose();
    euLight = null;
  }
  if (w.europa) {
    stap('Planten en huizen van deze streek', 0.7);
    const [_, tex] = await Promise.all([
      setupEurope(w, A, plantLit, windify),
      w.europa.ao && new THREE.TextureLoader().loadAsync('/worlds/' + slug + '/contact.png?v=' + w.europa.revision),
    ]);
    if (tex) {
      tex.flipY = false;
      tex.colorSpace = THREE.NoColorSpace;
      euLight = { texture: tex, box: new THREE.Vector4(...w.europa.ao) };
    }
  }
  stap('Lucht en licht', 0.88);
  if (w.lario || w.europa) {
    if (!larioSky) {
      const map = await new HDRLoader().loadAsync(new URL('./packs/lario/Cielo.hdr', import.meta.url).href);
      // Keep the full panorama for the sky, but prefilter a smaller HDR probe for PBR.
      const { data, width, height } = map.image,
        n = 256,
        dst = new Uint16Array(n * n * 2);
      for (let y = 0; y < n / 2; y++)
        for (let x = 0; x < n; x++) {
          const i = 4 * (Math.floor(((y + 0.5) * height * 2) / n) * width + Math.floor(((x + 0.5) * width) / n));
          dst.set(data.subarray(i, i + 4), 4 * (y * n + x));
        }
      skyProbe = new THREE.DataTexture(dst, n, n / 2, THREE.RGBAFormat, map.type);
      skyProbe.mapping = THREE.EquirectangularReflectionMapping;
      skyProbe.flipY = map.flipY;
      skyProbe.magFilter = skyProbe.minFilter = THREE.LinearFilter;
      skyProbe.needsUpdate = true;
      larioSky = new THREE.Mesh(
        new THREE.SphereGeometry(22400, 64, 32),
        new THREE.MeshBasicMaterial({
          side: THREE.BackSide,
          map,
          fog: false,
          depthWrite: false,
          color: 0xb8dcff,
        })
      );
      larioSky.geometry.scale(-1, 1, 1); // inward winding
      larioSky.material.side = THREE.FrontSide;
      larioSky.renderOrder = -2;
      scene.add(larioSky);
    }
    scene.environment ??= skyProbe;
    if (w.lario) await Promise.all([loadLario(A.bark?.map || A.wood.map, larioSky.material.map), lightField(slug)]);
  } else if (scene.environment === skyProbe) scene.environment = null;
  w.road.dek = await Promise.race([dek, new Promise(klaar => setTimeout(klaar, 6000, []))]);
  W = w;
  W.net = { route: W.route, road: W.road, length: W.length };
  camPos = null;
  camLook = null;
  lastDistance = null;
  const half = w.lario || w.europa ? 34 : 45;
  Object.assign(sun.shadow.camera, { left: -half, right: half, bottom: -half, top: half });
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.bias = w.lario || w.europa ? -0.00012 : -0.0004;
  sun.shadow.normalBias = w.lario || w.europa ? 0.022 : 0.04;
  if (Q.software && Q.auto && Q.shadows) setShadow(0);
  bomen?.ruim();
  bomen = null;
  nearAt.x = 1e9;
  scene.fog = W.lario
    ? new THREE.FogExp2(0xa8c6df, 0.000115)
    : new THREE.Fog(
        0xc4d4e4,
        w.europa ? 420 : 400,
        w.europa ? 16000 : 26000 // zie setSun
      );
  setSun();
  if (!MODELS || MODELS._assets !== Object.keys(A).length) {
    models();
    MODELS._assets = Object.keys(A).length;
  }
  for (const t of tiles.values()) disposeTile(t);
  tiles.clear();
  HG.clear();
  clearMask();
  HSFIX = null;
  grassAt = -1e9;
  coverAt = -1e9;
  TEX.road = TEX.asphalt;
  TEX.ground = TEX.grass;
  for (const k in MATS) delete MATS[k];
  if (far) {
    scene.remove(far);
    far = null;
  }
  const requested = W;
  if (W.far)
    loader
      .loadAsync(`/worlds/${slug}/far.glb`)
      .then(g => {
        if (requested !== W) return;
        far = g.scene;
        far.name = 'verre-bergen';
        const plain = new THREE.MeshLambertMaterial({ vertexColors: true, color: W.lario ? 0x8a9ba8 : 0xffffff });
        const kleurig = W.lario || (W.europa && W.europa.styles.includes('Alpen en hoogland'));
        if (kleurig) (gpu3.active ? gpu3.mountains : distant)(plain, A.rock.map, A.grass.map);
        const fo = Array.isArray(W.far_ortho) ? W.far_ortho : W.far_ortho ? ['far_ortho'] : [];
        const mats = {};
        far.traverse(o => {
          if (!o.isMesh) return;
          // naam van het deel (far_0_1) staat op de mesh of op zijn ouder
          const key =
            fo[0] === 'far_ortho'
              ? 'far_ortho'
              : fo.find(f => (o.name || '').startsWith(f) || (o.parent?.name || '').startsWith(f));
          if (key) {
            if (!mats[key]) {
              const t = photoTex(`/worlds/${slug}/${key}.jpg?v=${W.version}.${W.far_tone || 0}`, false);
              t.anisotropy = 8;
              // het luchtbeeld heeft zijn schaduw al: een deel zelf laten oplichten, anders wordt de schaduwkant zwart
              mats[key] = new THREE.MeshLambertMaterial({
                map: t,
                emissive: 0xffffff,
                emissiveMap: t,
                emissiveIntensity: W.far_tone ? 0.12 : 0.22,
              });
            }
            o.material = mats[key];
          } else o.material = plain;
          if (o.material !== plain || !kleurig) o.material = afwerking.land(o.material);
          o.matrixAutoUpdate = false;
          o.updateMatrix();
        });
        scene.add(far);
        vast(far);
      })
      .catch(() => {});
  verteland?.weg();
  verteland = null;
  if (W.verte)
    maakVerteland({
      url: `/worlds/${slug}/verte.pts?v=${encodeURIComponent(W.europa?.revision || '')}`,
      boom: (naald, x, z, y) =>
        groeikracht(w.karakter, (w.origin?.ele ?? 0) + y, (Math.abs(x * 7 + z * 13) % 17) / 17) > 0.25
          ? verreBoom(w, naald, x, z, 0, y)
          : null,
      muur: w.karakter?.muur,
      tegel: W.tile,
      baksteen: ['nl', 'uk', 'gb'].includes(W.land) || /Britse|Lage Landen|Noordzee/.test(W.europa?.styles?.[0] || ''),
      ver: Q.ver ?? profiel.ver ?? (Q.modern ? 1e9 : Q.software ? 1800 : 3000),
      dicht: profiel.verDicht ?? (Q.modern ? 1 : 0.5),
    })
      .then(v => {
        if (!v) return;
        if (requested !== W) return v.weg();
        verteland = v;
        verteAt = -1e9;
        scene.add(v.groep);
      })
      .catch(err => console.warn('Verre aankleding niet beschikbaar', err));
  if (roadGroup) {
    scene.remove(roadGroup);
    roadGroup.userData.dead = true;
    roadGroup.traverse(o => {
      if (o.isInstancedMesh) o.dispose();
      else if (o.isMesh && o.parent === roadGroup && !o.userData.shared) o.geometry.dispose();
      afmelden(o);
    });
  }
  roadGroup = buildRoad(W);
  scene.add(roadGroup);
  volgRit(W);
  if (W.lario) {
    placeLario(roadGroup, W.lario.global);
    const p = posAt(0);
    const near = W.tiles.filter(t => tileDist(t, p.x, p.z) < 70);
    await Promise.all(near.filter(t => !tiles.has(t.id)).map(loadTile));
  }
  roadGroup.children.forEach(vast);
  // mensen, fietsers en verkeer (leven.js); mislukt dat, dan gewoon een lege weg
  zetLeven(scene, W, levenEnv).catch(err => console.warn('Verkeer niet beschikbaar', err));
  zetSfeer(scene, W, levenEnv)
    .then(rookPlekken)
    .catch(err => console.warn('Sfeer langs de weg niet beschikbaar', err));
  for (const m of [startLine, finishLine, ...klimLijnen]) m && scene.remove(m);
  startLine = groundBanner('start', 12);
  finishLine = groundBanner('finish', W.length - 1);
  klimLijnen = zetKlimLijnen();
  zetTraining([]);
  vlucht?.klaar();
  vlucht = null;
  return W;
}

// ------------------------------------------------------------------ training in beeld en de openingsvlucht
let poorten = null,
  straks = null, // volgende blok van een training op tijd
  vlucht = null;
/** Blokken van de training op de weg zetten (poorten.js). */
export function zetTraining(blokken) {
  poorten?.weg();
  poorten = zetPoorten(scene, blokken, { posAt, breed: d => widthAt(W, d), lengte: W.length });
}
/** Training op tijd: wat komt er zo? { over (s), kop, regel, kleur } of null. */
export function zetStraks(q) {
  straks = q;
}
/** Camera van hoog boven de streek naar achter de fietser. Klaar als hij er is, of als je hem afbreekt. */
export function openingsvlucht() {
  if (Q.cam < 0.5) return Promise.resolve();
  const d = Math.max(0, state.d),
    ver = [140, 320, 520].map(m => posAt(Math.min(W.length - 1, d + m))),
    land = { x: 0, y: 0, z: 0 };
  for (const q of ver) {
    land.x += q.x / 3;
    land.y += q.y / 3 + 1.5;
    land.z += q.z / 3;
  }
  // draai om de kant heen waar het laagste land ligt: daar is het uitzicht
  const p = posAt(d),
    hoogte = k => heightAt(p.x + Math.cos(p.h) * k * 160, p.z + Math.sin(p.h) * k * 160)?.y ?? p.y;
  return new Promise(klaar => {
    vlucht = { t: 0, land, kant: hoogte(1) < hoogte(-1) ? 1 : -1, klaar };
  });
}
export function stopVlucht() {
  if (vlucht && vlucht.t < DUUR - 1.2) vlucht.haast = true;
}

export function suspend() {
  Q.suspended = true;
}
function inform(label) {
  window.dispatchEvent(new CustomEvent('gf-renderer', { detail: label }));
}
/** Zet de scène op: WebGPU als het kan, anders WebGL 2. Kiest ook wat deze computer aankan. */
async function init(canvas) {
  const wantsGPU = localStorage.getItem('gf3d.renderer') !== 'gl';
  let soort = 'onbekend';
  if (wantsGPU && navigator.gpu) {
    try {
      renderer = await gpu3.create(canvas);
      const dev = renderer.backend.device;
      const info = dev.adapterInfo || {};
      Q.gpu = info.description || info.architecture || info.vendor || 'WebGPU';
      Q.software = /swiftshader|llvmpipe|software/i.test(Q.gpu) || info.isFallbackAdapter === true;
      const hw = await computer(info);
      soort = Q.software ? 'software' : hw.soort;
      if (hw.naam) Q.gpu = hw.naam;
      dev.addEventListener('uncapturederror', e => console.error('WebGPU', e.error.message));
      renderer.onDeviceLost = () => {
        inform('GPU-verbinding verloren. Herstart in WebGL 2.');
        document.getElementById('fps').textContent = 'GPU-verbinding verloren · kies WebGL 2 na herladen';
      };
    } catch (error) {
      console.warn('WebGPU niet gestart', error.message);
      const replacement = canvas.cloneNode(false);
      canvas.replaceWith(replacement);
      canvas = replacement;
    }
  }
  if (!renderer)
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: false,
    });
  if (!gpu3.active)
    try {
      const gl = renderer.getContext(),
        ext = gl.getExtension('WEBGL_debug_renderer_info'),
        naam = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : '';
      Q.gpu = korteNaam(naam);
      soort = herken({ naam });
      Q.software = soort === 'software';
    } catch {}
  const look = localStorage.getItem('gf3d.look');
  // Het profiel (profiel.js) bepaalt wat het beeld mag kosten, het beeld zelf ('nieuw' of 'klassiek') is een aparte keuze.
  // Q.integrated betekent sinds 15.10: het lichte profiel is actief. 'test' dwingt het volle nieuwe beeld af.
  let naam = kiesProfiel(localStorage.getItem('gf3d.profiel'), soort);
  if (look === 'test') ((naam = 'desktop'), (Q.software = false));
  profiel = profielVoor(naam);
  Q.integrated = Q.software || profiel.licht;
  Q.hardware = soort;
  Q.modern = gpu3.active && look !== 'klassiek' && (!Q.integrated || (look === 'nieuw' && !Q.software));
  if (Q.modern) profiel = metNieuwBeeld(profiel);
  gpu3.setModern(Q.modern);
  if (Q.modern) Object.assign(afwerking, { lak: gpu3.lak, lamp: gpu3.lamp, land: gpu3.verLand });
  Q.backend = gpu3.active ? 'WebGPU' : 'WebGL 2';
  inform(
    'Three.js r' + THREE.REVISION + ' · ' + Q.backend + (!gpu3.active && wantsGPU ? ' · WebGPU niet beschikbaar' : '')
  );
  if (Q.software) {
    Q.drawDist = 330;
    Q.shadows = 0;
    Q.grass = 0.12;
    Q.density = 0.27;
  } else if (profiel.licht) {
    // WebGL vraagt meer van de processor: daar nog iets minder gras en bomen, zoals altijd al
    const f = gpu3.active ? 1 : 0.7;
    Object.assign(profiel, { grass: profiel.grass * f, density: profiel.density * f });
    for (const k of ['drawDist', 'grass', 'density', 'shadows']) Q[k] = profiel[k];
  }
  Q.tempo = kiesTempo();
  Q.basis = Q.grens = Q.pixelRatio;
  renderer.setPixelRatio(Q.pixelRatio);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.62;
  renderer.shadowMap.enabled = !!Q.shadows;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(62, 16 / 9, 0.3, 30000);
  kijker(camera);
  // heldere hemel zoals in Zwift: diepblauw boven, licht aan de horizon, gloed rond de zon
  sky = new THREE.Mesh(
    new THREE.SphereGeometry(25000, 32, 16),
    gpu3.active
      ? gpu3.sky()
      : new THREE.ShaderMaterial({
          side: THREE.BackSide,
          depthWrite: false,
          fog: false,
          uniforms: {
            top: { value: new THREE.Color('#2f6fc9') },
            mid: { value: new THREE.Color('#7fb2e6') },
            hor: { value: new THREE.Color('#dcebf7') },
            sunPosition: { value: new THREE.Vector3(0, 1, 0) },
            sunCol: { value: new THREE.Color('#fff3d6') },
          },
          vertexShader:
            'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
          fragmentShader: `uniform vec3 top, mid, hor, sunPosition, sunCol; varying vec3 vDir;
      void main(){ float h = max(vDir.y, 0.0);
        vec3 c = mix(hor, mid, smoothstep(0.0, 0.12, h)); c = mix(c, top, smoothstep(0.12, 0.6, h));
        float s = max(dot(vDir, normalize(sunPosition)), 0.0);
        c += sunCol * (pow(s, 600.0) * 2.0 + pow(s, 12.0) * 0.25);
        if (vDir.y < 0.0) c = hor * 0.95;
        gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
      }`,
        })
  );
  sky.renderOrder = -2;
  scene.add(sky);
  hemi = new THREE.HemisphereLight(0xd6e6ff, 0x6f7f55, 1.5);
  scene.add(hemi);
  sun = new THREE.DirectionalLight(0xfff4e0, 3.2);
  scene.add(sun);
  scene.add(sun.target);
  sun.castShadow = !!Q.shadows;
  sun.shadow.mapSize.set(Q.shadows || 1024, Q.shadows || 1024);
  const sc = sun.shadow.camera;
  sc.left = sc.bottom = -45;
  sc.right = sc.top = 45;
  sc.near = 10;
  sc.far = 400;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.04;
  scene.fog = new THREE.Fog(0xc4d4e4, 400, 26000); // luchtperspectief: bergen in de verte worden blauwig
  setSun();
  textures();
  models();
  clouds = new THREE.Mesh(
    new THREE.PlaneGeometry(40000, 40000).rotateX(Math.PI / 2),
    new THREE.MeshBasicMaterial({
      map: TEX.clouds,
      transparent: true,
      depthWrite: false,
      fog: false,
      side: THREE.DoubleSide,
      opacity: 0.85,
    })
  );
  TEX.clouds.repeat.set(3.2, 3.2);
  clouds.renderOrder = -2;
  scene.add(clouds);
  highClouds = clouds.clone();
  highClouds.material = clouds.material.clone();
  highClouds.material.map = TEX.clouds.clone();
  highClouds.material.map.repeat.set(5, 5);
  highClouds.material.map.needsUpdate = true;
  highClouds.renderOrder = -3;
  scene.add(highClouds);
  rand = bosrand(scene);
  window.addEventListener('resize', resize);
  resize();
  if (gpu3.active) {
    if (Q.modern)
      try {
        const { longShadows, modernPass } = await import('./beeld.js');
        vakken4 = longShadows(sun, camera, renderer, SCHADUW[profiel.licht ? 'licht' : 'vol']);
        // spiegelend water en lichtbundels: op de laptopstand alleen als je er zelf om vraagt. De andere effecten kosten bijna
        // niets en horen bij de sfeer.
        const keuze = localStorage.getItem('gf3d.effecten') || (profiel.licht ? 'licht' : 'aan'),
          duur = ['spiegel', 'bundels'];
        for (const k in fx) fx[k].value = keuze === 'aan' || (keuze === 'licht' && !duur.includes(k)) ? 1 : 0;
        composer = modernPass(renderer, scene, camera, vakken4, {
          randen: localStorage.getItem('gf3d.randen') || 'vloeiend',
          extra: keuze === 'aan',
          licht: profiel.licht,
        });
        Q.basis = Math.min(1.5, devicePixelRatio);
        Q.pixelRatio = Q.grens = beeldGrens();
        if (!profiel.licht) Q.drawDist = 1200;
        renderer.setPixelRatio(Q.pixelRatio);
        setSun();
      } catch (err) {
        console.warn('Nieuw beeld niet beschikbaar', err);
        composer = null;
      }
    composer ||= ambientPass(renderer, scene, camera);
    Q.ao = !Q.integrated || Q.modern;
  } else if (!Q.software) initAO();
  requestAnimationFrame(loop);
}

// licht: standaard een zonnige middag (zoals in Zwift); 'echt' = de tijd van nu, 'avond' = laag, warm licht
const LIGHT = { middag: 13.5, laat: 17, ochtend: 9.5, avond: 19.0 };
let lucht = { nacht: 0, grijs: 0, goud: 0 }; // voor sfeer.js
let lightMode = 'middag',
  skyMode = 'fair';
const skies = {
  fair: { sun: 1, haze: 1, cloud: 0.23, high: 0.105, grey: 0 },
  clear: { sun: 1.04, haze: 0.77, cloud: 0.055, high: 0.062, grey: 0 },
  overcast: { sun: 0.33, haze: 1.49, cloud: 0.96, high: 0.93, grey: 0.84 },
  mist: { sun: 0.57, haze: 3.26, cloud: 0.56, high: 0.51, grey: 0.66 },
};
export function setWeather(value) {
  skyMode = Object.hasOwn(skies, value) ? value : 'fair';
  if (sun) setSun();
  return skyMode;
}
export function setLight(mode) {
  lightMode = mode in LIGHT || mode === 'echt' ? mode : 'middag';
  if (sun) setSun();
  return lightMode;
}
// de foto-hemel past alleen bij gewoon daglicht; late middag heeft een rustig verloop met een paar dunne wolken
const fotoHemel = () =>
  skyMode === 'fair' && !!(W?.lario || W?.europa) && !['avond', 'echt', 'laat'].includes(lightMode);
/** Zet zon, hemel en nevel op het gekozen moment van de dag en jaargetijde. */
function setSun() {
  minute = Math.floor(Date.now() / 60000);
  const { dir, elevation, low, night } = solar(W?.origin, lightMode, season);
  const v = new THREE.Vector3(...dir);
  const u = sky.material.uniforms;
  sun.userData.dir = v;
  zetZon(v);
  sun.userData.elevation = elevation;
  u.sunPosition.value.copy(v);
  const mix = (a, b, f) => new THREE.Color(a).lerp(new THREE.Color(b), f);
  u.top.value.copy(mix(0x2466b5, 0x514f89, low)).lerp(new THREE.Color(0x182439), night);
  u.mid.value.copy(mix(0x85b8ed, 0xe89a78, low)).lerp(new THREE.Color(0x465982), night);
  u.hor.value.copy(mix(0xe4eff7, 0xffbb78, low)).lerp(new THREE.Color(0x9caeca), night);
  sun.color.copy(mix(0xfff0de, 0xffa05a, low)).lerp(new THREE.Color(0xb9cdea), night);
  sun.intensity = (4.14 - 0.78 * low) * (1 - 0.88 * night);
  sun.shadow.radius = 1.65 + low;
  hemi.color.copy(mix(0xd2e5ff, 0xa6bde2, low));
  hemi.groundColor.copy(mix(0xe3c7a6, 0xd58462, low)).lerp(new THREE.Color(0x66728c), night);
  hemi.intensity = (1.61 - 0.19 * low) * (1 - night * 0.44);
  renderer.toneMappingExposure = 0.88 + 0.063 * low;
  dusk.value = low * (1 - night);
  gpu3.setDonker(Math.max(night, Math.min(1, Math.max(0, (low - 0.72) / 0.2))));
  if (Q.modern) {
    // laag licht warm en sterk, de schaduw juist koel en niet te donker: dat geeft het zomerse contrast
    const gold = Math.min(1, low * 1.6) * (1 - night);
    sun.color
      .copy(mix(0xfff1da, 0xffd49a, gold))
      .lerp(new THREE.Color(0xffa05a), Math.max(0, low - 0.55) * 1.8 * (1 - night));
    sun.intensity = (4.5 + 0.6 * gold) * (1 - 0.88 * night);
    hemi.color.set(0xe6e8ea);
    hemi.groundColor.set(0xb8b08a);
    hemi.intensity = (2.05 - 0.15 * gold) * (1 - night * 0.5);
    renderer.toneMappingExposure = 1.0;
  }
  // 'Late middag' (docs/STIJL.md): goudgeel licht van opzij, blauwpaarse schaduw en een rustige lucht. Alleen bij dit
  // licht; ochtend, middag en avond houden hun eigen kleuren. In mist of onder een dik wolkendek blijft er minder van over.
  const goud = lightMode === 'laat' ? (1 - night) * (1 - skies[skyMode].grey) : 0;
  sun.userData.goud = goud;
  lucht = { nacht: night, grijs: skies[skyMode].grey, goud };
  if (goud) {
    u.top.value.lerp(new THREE.Color(0x4f79c2), goud);
    u.mid.value.lerp(new THREE.Color(0x92add9), goud);
    u.hor.value.lerp(new THREE.Color(0xffe0ba), goud);
    sun.color.lerp(new THREE.Color(0xffc878), goud);
    hemi.color.lerp(new THREE.Color(0xb3accb), goud);
    hemi.groundColor.lerp(new THREE.Color(0x7a5a5c), goud);
    sun.intensity *= 1 + (Q.modern ? 0.12 : 0.05) * goud;
    hemi.intensity *= 1 - (Q.modern ? 0.02 : 0.12) * goud;
    renderer.toneMappingExposure *= 1 + 0.12 * goud;
  }
  scene.fog.color.copy(mix(0xabc8e2, 0xf2ba92, low)).lerp(new THREE.Color(0x8294b7), night);
  const air = skies[skyMode];
  const haze = air.haze * (1 + 0.38 * low + (lightMode === 'ochtend' ? 0.32 : 0) + (season === 'winter' ? 0.27 : 0));
  sun.intensity *= air.sun;
  hemi.intensity *= 1 + 0.34 * air.grey;
  sun.shadow.radius += air.grey * 1.6;
  for (const [key, c] of Object.entries({ top: 0x8996a9, mid: 0xacbbc7, hor: 0xd9e1e4 })) {
    u[key].value.lerp(new THREE.Color(c), air.grey * (1 - night));
  }
  scene.fog.color.lerp(new THREE.Color(0xc8d3d9), air.grey * (1 - night));
  if (Q.modern) {
    gpu3.setSunLight(sun.color, sun.intensity / 3.1);
    gpu3.setGoud(goud);
    if (composer?.modern) {
      const cu = composer.uniforms;
      cu.sunDir.value.copy(v);
      cu.glow.value.copy(sun.color).lerp(new THREE.Color(0xffe3cc), 0.7 * goud);
      cu.haze.value = 0.0006 * haze;
      cu.warm.value = 1 - air.grey;
      cu.goud.value = goud;
    }
  }
  if (clouds) {
    clouds.material.opacity = air.cloud + (lightMode === 'avond' ? 0.19 : 0) * (1 - air.cloud);
    highClouds.material.opacity = air.high;
    highClouds.material.color.copy(mix(0xf6faff, 0xe3b19c, low)).lerp(new THREE.Color(0x67738b), night);
  }
  if (W?.lario) scene.fog.density = 0.000099 * haze;
  else if (W?.europa)
    // heuvels en bergen op 5 tot 12 km blijven te zien, steeds blauwer (tot en met 15.0 was alles na 4,4 km weg)
    scene.fog.far =
      (W.europa.styles.includes('Alpen en hoogland') ? 40000 : 26000) /
      (0.35 + 0.65 * haze ** (skyMode === 'mist' ? 2.3 : 1.2));
  if (clouds) clouds.material.color.copy(mix(0xffffff, 0xefaf87, low)).lerp(new THREE.Color(0x72809b), night);
  if (larioSky) larioSky.material.color.copy(mix(0xc4e4ff, 0xffc897, low));
  if (goud) {
    scene.fog.color.lerp(new THREE.Color(0xe6c6a8), goud);
    clouds.material.opacity *= 1 - 0.55 * goud;
    highClouds.material.opacity *= 1 - 0.2 * goud;
    for (const w of [clouds, highClouds]) w.material.color.lerp(new THREE.Color(0xffe6cc), goud);
  }
  // De verre heuvels gaan over in de lucht erachter. Bij de foto-hemel is die lucht blauwer dan het geschilderde verloop:
  // zonder dit stond er een witte rafelrand op de horizon.
  const horizon = new THREE.Color().copy(u.hor.value);
  if (larioSky && fotoHemel() && !W.lario) {
    horizon.setRGB(0.42, 0.455, 0.55).multiply(larioSky.material.color); // gemeten in Cielo.hdr, 0 tot 4 graden hoog
    scene.fog.color.lerp(horizon, 0.45);
  }
  if (rand)
    rand.kleur(
      horizon.lerp(scene.fog.color, 0.45),
      mix(season === 'winter' ? 0x5c6258 : season === 'herfst' ? 0x7a5c34 : 0x42563a, 0x4d4a34, low).lerp(
        new THREE.Color(0x182439),
        night
      )
    );
  if (scene.environment === skyProbe) {
    scene.environmentIntensity = (0.29 - 0.13 * low) * (1 - 0.65 * night);
    scene.environmentRotation.y = Math.atan2(v.x, v.z) - 0.975;
  }
}

function resize() {
  const c = renderer.domElement,
    w = c.clientWidth,
    h = c.clientHeight;
  if (!w || !h) return;
  pasGrens();
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  if (composer) composer.setSize(w, h);
}
/** Hoogste beeldverhouding: op de laptopstand begrensd op een vast aantal beeldpunten, op de desktop zoals altijd. */
function beeldGrens() {
  const c = renderer.domElement;
  return pixelGrens(c.clientWidth, c.clientHeight, profiel.pixels, Q.basis);
}
/** Een ander venster (volledig scherm) heeft een andere grens. De regelaar houdt zijn stand, naar verhouding. */
function pasGrens() {
  if (!profiel.pixels || Q.photoState) return;
  const nu = beeldGrens(),
    f = nu / Q.grens;
  if (Math.abs(f - 1) < 0.01) return;
  Q.grens = nu;
  Q.pixelRatio *= f;
  if (regelaar && !binnenschaal()) {
    const s = regelaar.schaal;
    for (const k of ['min', 'max', 'nu']) s[k] *= f;
    regelaar.meting = regelaar.proef = null;
    Q.schaal = s.nu;
  }
  renderer.setPixelRatio(Q.pixelRatio);
  composer?.setPixelRatio(Q.pixelRatio);
}
// ambient occlusion (N8AO, MIT): donkere hoekjes onder daken, tussen gras en bomen. Valt als eerste weg als het
// beeld te traag wordt.
let composer = null;
/**
 * Zachte schaduw in hoeken (ambient occlusion) in het klassieke beeld. Lukt het laden niet, dan blijft het zonder.
 */
async function initAO() {
  try {
    const [{ N8AOPass }, { EffectComposer }, { OutputPass }] = await Promise.all([
      import('./vendor/N8AO.js'),
      import('three/addons/postprocessing/EffectComposer.js'),
      import('three/addons/postprocessing/OutputPass.js'),
    ]);
    const c = renderer.domElement,
      w = c.clientWidth || 1280,
      h = c.clientHeight || 720;
    const ao = new N8AOPass(scene, camera, w, h);
    Object.assign(ao.configuration, {
      aoRadius: 2.5,
      distanceFalloff: 1.2,
      intensity: 2.2,
      halfRes: true,
      gammaCorrection: false,
      transparencyAware: false,
    });
    ao.setQualityMode(Q.integrated ? 'Performance' : 'Low');
    const comp = new EffectComposer(renderer);
    comp.addPass(ao);
    comp.addPass(new OutputPass());
    comp.setPixelRatio(Q.pixelRatio);
    comp.setSize(w, h);
    composer = comp;
    Q.ao = !Q.integrated;
  } catch (e) {
    console.warn('ambient occlusion niet beschikbaar', e);
  }
}

// ------------------------------------------------------------------ trainingsrit door een gebied
// Een gebied is één wereld met veel wegen (app3d/gebied.py). Eerst wordt het hele wegennet getekend, langs de bouwroute;
// daarna neemt de rit het over: W.route, W.length en W.road horen dan bij de rit, zodat al het andere (camera, gras,
// verkeer, minimap) gewoon op afstand kan blijven rekenen. W.net houdt het hele wegennet vast.
const overslaan = (W, i) => (W.lario ? W.lario.omit[i] : W.omit?.[i]); // stuk weg dat al eens getekend is
function volgRit(W) {
  const r = W.rit;
  if (!r) return;
  const oud = W.net.road,
    n = Math.ceil(r.x.length / 10),
    plek = Array.from({ length: n }, (_, s) => Math.floor(r.b[Math.min(r.b.length - 1, s * 10 + 5)] / 20)),
    langs = a => (a?.length ? plek.map(k => a[Math.min(a.length - 1, k)]) : a);
  W.route = { step: r.step, x: r.x, y: r.y, z: r.z };
  W.length = r.length;
  W.road = { ...oud, crossings: [], bumps: [], junctions: [], places: [] };
  for (const k of ['width', 'color', 'marking', 'urban', 'lane', 'soort', 'dicht']) W.road[k] = langs(oud[k]);
  if (oud.w2) W.road.w2 = r.b.map(b => oud.w2[Math.min(oud.w2.length - 1, Math.round(b / 2))]);
  W.road.armen = armenOpRit(oud.armen, r);
}
/** Tijdens de rit een andere lijn door het gebied (app/bijsturen.py). Tot `vanaf` meter is hij gelijk aan de oude. */
export function anderePlannen(rit, vanaf) {
  if (!W?.rit) return;
  const oud = d => posAt(d),
    plek = new Map();
  sfeerOpnieuw(d => (plek.set(d, oud(d)), d));
  W.rit = rit;
  volgRit(W);
  // dezelfde plek op de nieuwe lijn, voor wat al in de wereld staat
  const waar = p => {
    let beste = 25 * 25,
      uit = null;
    for (let i = 0; i < rit.x.length; i += 2) {
      const q = (rit.x[i] - p.x) ** 2 + (rit.z[i] - p.z) ** 2;
      if (q < beste) [beste, uit] = [q, i * rit.step];
    }
    return uit;
  };
  sfeerOpnieuw(d => waar(plek.get(d)));
  if (lijnVan === W) lijn = maakRijlijn(W.route, W.length, d => widthAt(W, d));
  lawn?.vergeet(vanaf);
  berm?.vergeet(vanaf);
  grassAt = -1e9;
  levenOpnieuw(W, levenEnv, vanaf);
  for (const m of [finishLine, ...klimLijnen]) m && scene.remove(m);
  finishLine = groundBanner('finish', W.length - 1);
  klimLijnen = zetKlimLijnen();
}
/** Plek op het wegennet (m langs de bouwroute) die hoort bij een afstand in de rit. */
const netAfstand = d =>
  W.rit && W.route !== W.net.route ? W.rit.b[Math.max(0, Math.min(W.rit.b.length - 1, Math.round(d / W.rit.step)))] : d;

// ------------------------------------------------------------------ hoofdweg als lint met belijning
/** Zoekt het wegdek op een afstand langs de weg: 'beton', 'kassei', 'klinker', 'grind' of 'asfalt' (app3d/wegdek.py, W.road.dek). */
function wegdekLangs(W) {
  const stukken = W.road.dek || [];
  let laatste = 0; // de weg wordt van begin tot eind getekend: verder zoeken vanaf het vorige stuk
  return d => {
    if (laatste && stukken[laatste - 1][1] > d) laatste = 0;
    while (laatste < stukken.length && stukken[laatste][1] <= d) laatste++;
    const s = stukken[laatste];
    return s && d >= s[0] ? s[2] : 'asfalt';
  };
}
/** Zet per hoekpunt of het beton is (1) of niet (0), voor de betonplaten in gpu.js. De punten horen per `groep` bij elkaar. */
function betonKenmerk(geo, groep, dekOp) {
  const uv = geo.attributes.uv,
    waarde = new Float32Array(uv.count);
  for (let i = 0; i < uv.count; i += groep) if (dekOp(uv.getY(i)) === 'beton') waarde.fill(1, i, i + groep);
  return geo.setAttribute('beton', new THREE.BufferAttribute(waarde, 1));
}
function buildRoad(W) {
  const R = W.route,
    n = R.x.length,
    step = R.step,
    g = new THREE.Group();
  g.name = 'weg-route';
  // ribbon(off0, off1, y, kleur, every, dash, keep): lint langs de route tussen twee zijafstanden (meters vanaf het midden).
  // keep(d) bepaalt welke stukjes meedoen; dash = [lengte, elke n-de] voor onderbroken strepen; uv in meters.
  const ribbon = (off0, off1, y, colorFn, every = 1, dash = null, keep = null) => {
    const pos = [],
      col = [],
      uv = [];
    for (let i = 0; i < n - every; i += every) {
      const j = Math.min(n - 1, i + every);
      if (overslaan(W, i)) continue;
      if (dash && Math.floor((i * step) / dash[0]) % dash[1] !== 0) continue;
      if (keep && !keep(i * step + (step * every) / 2)) continue;
      const seg = k => {
        const k2 = Math.min(n - 1, k + 1),
          k1 = Math.max(0, k - 1);
        const dx = R.x[k2] - R.x[k1],
          dz = R.z[k2] - R.z[k1],
          L = Math.hypot(dx, dz) || 1;
        return [-dz / L, dx / L];
      };
      const [nx0, nz0] = seg(i),
        [nx1, nz1] = seg(j);
      const w0 = widthAt(W, i * step),
        w1 = widthAt(W, j * step);
      const a0 = off0(w0, i * step),
        a1 = off1(w0, i * step),
        b0 = off0(w1, j * step),
        b1 = off1(w1, j * step);
      const P = [
        [R.x[i] + nx0 * a0, R.y[i] + y, R.z[i] + nz0 * a0],
        [R.x[i] + nx0 * a1, R.y[i] + y, R.z[i] + nz0 * a1],
        [R.x[j] + nx1 * b0, R.y[j] + y, R.z[j] + nz1 * b0],
        [R.x[j] + nx1 * b1, R.y[j] + y, R.z[j] + nz1 * b1],
      ];
      // Lint naast de weg (berm, stoep, streep) in de binnenbocht van een scherpe hoek: de verschoven rand loopt dan
      // achteruit en het lint klapt dubbel, dwars over de weg (stoeprand over de kruising). Zo'n stukje overslaan.
      if (a0 * a1 > 0 || b0 * b1 > 0) {
        const tx = R.x[j] - R.x[i],
          tz = R.z[j] - R.z[i];
        if (
          (P[2][0] - P[0][0]) * tx + (P[2][2] - P[0][2]) * tz <= 0 ||
          (P[3][0] - P[1][0]) * tx + (P[3][2] - P[1][2]) * tz <= 0
        )
          continue;
      }
      const c0 = colorFn(i * step),
        c1 = colorFn(j * step);
      const di = i * step,
        dj = j * step;
      const UV = [
        [a0, di],
        [a1, di],
        [b0, dj],
        [b1, dj],
      ]; // meters
      [
        [0, c0],
        [1, c0],
        [2, c1],
        [2, c1],
        [1, c0],
        [3, c1],
      ].forEach(([k, c]) => {
        pos.push(...P[k]);
        col.push(...c);
        uv.push(...UV[k]);
      });
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.computeVertexNormals();
    return geo;
  };
  const roadCol = d => {
    // vloeiend van het ene stuk van 20 m naar het volgende, anders zie je de naden
    const c = W.road.color,
      f = Math.max(0, d / 20 - 0.5),
      i = Math.min(c.length - 1, Math.floor(f)),
      j = Math.min(c.length - 1, i + 1);
    return c[i].map((v, k) => v + (c[j][k] - v) * (f - Math.floor(f)));
  };
  // asfalt uit de bibliotheek (met reliëf en ruwheid); de kleur van het wegdek uit de foto's blijft als tint
  const roadTint = d => {
    const c = roadCol(d),
      m = Math.max(c[0], c[1], c[2], 0.05),
      // het klassieke beeld heeft geen betonplaten; daar is een betonweg alleen lichter van kleur
      licht = dekOp(d + step / 2) === 'beton' ? 1.7 : 1;
    return c.map(v => (0.5 + (0.5 * v) / m) * licht);
  };
  // Kasseien, klinkers en grind zijn een eigen lint met hetzelfde materiaal als zijwegen, met een rechte rand naar het asfalt.
  const dekOp = wegdekLangs(W),
    glad = d => ['asfalt', 'beton'].includes(dekOp(d)),
    steen = A.eu_kassei ? 'eu_kassei' : A.cobble ? 'cobble' : 'paving';
  let roadMat;
  if (A.asphalt) {
    roadMat = pbr('asphalt', {});
    roadMat.color.setScalar(1.25);
  } else {
    const rt = TEX.road.clone();
    rt.repeat.set(1 / 4, 1 / 4);
    rt.needsUpdate = true;
    roadMat = new THREE.MeshLambertMaterial({ vertexColors: true, map: rt });
    if (TEX.road !== TEX.asphalt) roadMat.color.setScalar(1.45);
  }
  if (W.lario || W.europa) {
    roadMat.normalScale?.set(0.6, 0.6);
  }
  roadWear(roadMat);
  if (W.lario || euLight) finish(roadMat, 'asfalto', euLight, A);
  const road = new THREE.Mesh(
    ribbon(
      w => -w / 2,
      w => w / 2,
      0.04,
      A.asphalt ? roadTint : roadCol,
      1,
      null,
      glad
    ),
    roadMat
  );
  betonKenmerk(road.geometry, 6, d => dekOp(d + step / 2));
  // De route wint van zijwegen die er schuin onder door lopen (die schoven er anders als donkere wig overheen)
  roadMat.polygonOffset = true;
  roadMat.polygonOffsetFactor = roadMat.polygonOffsetUnits = -2;
  road.receiveShadow = true;
  g.add(road);
  const caps = roadCaps(W, roadMat, A.asphalt ? roadTint : roadCol, glad);
  if (caps) g.add(betonKenmerk(caps.geometry, 3, dekOp) && caps);
  for (const [soort, cat, helder, tint] of [
    // de kleuren zijn die van osm3d.road_style, dus gelijk aan de zijwegen
    ['kassei', steen, 1.7, [0.4, 0.42, 0.44]],
    ['klinker', steen, 1.7, [0.5, 0.4, 0.36]],
    ['grind', 'gravel', 1.5, [0.62, 0.55, 0.42]],
  ]) {
    if (!(W.road.dek || []).some(s => s[2] === soort)) continue;
    const m = A[cat] ? pbr(cat, {}) : new THREE.MeshLambertMaterial({ vertexColors: true }),
      hier = d => dekOp(d) === soort,
      kleur = () => tint;
    if (A[cat]) m.color.setScalar(helder);
    if (W.lario || euLight) finish(m, 'pietra', euLight, A);
    m.polygonOffset = true;
    m.polygonOffsetFactor = m.polygonOffsetUnits = -2;
    const lint = new THREE.Mesh(
      ribbon(
        w => -w / 2,
        w => w / 2,
        0.04,
        kleur,
        1,
        null,
        hier
      ),
      m
    );
    lint.receiveShadow = true;
    g.add(lint);
    const hoeken = roadCaps(W, m, kleur, hier);
    if (hoeken) g.add(hoeken);
  }
  // bebouwde kom: stoep (tegels) met stoeprand aan beide kanten
  const urban = d => (W.road.urban || [])[Math.min((W.road.urban || [0]).length - 1, Math.floor(d / 20))] === 1;
  const JN = W.road.junctions || [];
  const atJunction = (side, d) => JN.some(j => j[1] === side && Math.abs(j[0] - d) < j[2] / 2 + 3.5); // kantstreep onderbreken bij een zijweg
  // op een kruispunt waar de route afslaat of een grotere weg oversteekt, liggen de strepen van die weg (zijwegen.py)
  const kruis = d => (W.road.kruis || []).some(k => d > k[0] && d < k[1]);
  // Ligt de stoep, berm of streep hier op een ander stuk van dezelfde route (rondje dat eindigt waar het begint, met een
  // andere wegbreedte)? Dan hoort hij er niet te liggen.
  const seen = new Map();
  const covered = (side, d, off = 0.7) => {
    const key = side * (Math.round(d) * 10 + Math.round(off * 5) + 5);
    if (!seen.has(key)) {
      const p = posAt(d),
        lat = side * (widthAt(W, d) / 2 + off);
      seen.set(key, onOtherPass(p.x + Math.cos(p.h) * lat, p.z + Math.sin(p.h) * lat, d, Math.min(-0.1, off - 0.4)));
    }
    return seen.get(key);
  };
  // vanaf 15.4 zitten stoep, stoeprand en berm in de tegels, als één geheel met de zijwegen (straatvlak.py)
  if (!W.road.vlak && (W.road.urban || []).some(u => u)) {
    const walkMat = A.paving ? pbr('paving', {}) : new THREE.MeshLambertMaterial({ vertexColors: true });
    if (A.paving) walkMat.color.setScalar(W.lario ? 1.66 : 0.8);
    if (W.europa && A.eu_kassei) {
      const m = pbr('eu_kassei');
      walkMat.map = m.map;
      walkMat.normalMap = m.normalMap;
      walkMat.color.setScalar(1.23);
    }
    if (W.lario && A.cobble) {
      walkMat.map = A.cobble.map.clone();
      walkMat.map.repeat.set(0.51, 0.51);
      walkMat.map.needsUpdate = true;
    }
    if (W.lario || euLight) finish(walkMat, 'pietra', euLight, A);
    const curbMat = A.concrete ? pbr('concrete', {}) : new THREE.MeshLambertMaterial({ vertexColors: true });
    const grey = () => [0.55, 0.54, 0.52];
    for (const side of [-1, 1]) {
      const sw = new THREE.Mesh(
        ribbon(
          w => side * (w / 2 + (side > 0 ? 0 : 1.8)),
          w => side * (w / 2 + (side > 0 ? 1.8 : 0)),
          0.16,
          grey,
          1,
          null,
          d => urban(d) && !atJunction(side, d) && !covered(side, d)
        ),
        walkMat
      );
      sw.receiveShadow = true;
      g.add(sw);
      // stoeprand: verticaal vlak van wegdek tot stoep
      const pos = [],
        col = [],
        uv = [];
      for (let i = 0; i < n - 1; i++) {
        if (overslaan(W, i)) continue;
        if (!urban(i * step + step / 2) || atJunction(side, i * step + step / 2) || covered(side, i * step + step / 2))
          continue;
        const pt = k => {
          const k2 = Math.min(n - 1, k + 1),
            k1 = Math.max(0, k - 1);
          const dx = R.x[k2] - R.x[k1],
            dz = R.z[k2] - R.z[k1],
            Ln = Math.hypot(dx, dz) || 1;
          const o = (side * widthAt(W, k * step)) / 2;
          return [R.x[k] - (dz / Ln) * o, R.y[k], R.z[k] + (dx / Ln) * o];
        };
        const a = pt(i),
          b = pt(i + 1);
        if ((b[0] - a[0]) * (R.x[i + 1] - R.x[i]) + (b[2] - a[2]) * (R.z[i + 1] - R.z[i]) <= 0) continue; // binnenbocht: niet dwars over de weg
        const q = [
          [a[0], a[1] + 0.03, a[2]],
          [b[0], b[1] + 0.03, b[2]],
          [b[0], b[1] + 0.16, b[2]],
          [a[0], a[1] + 0.16, a[2]],
        ];
        [0, 1, 2, 0, 2, 3].forEach(k => {
          pos.push(...q[k]);
          col.push(0.8, 0.8, 0.78);
          uv.push(k === 1 || k === 2 ? step : 0, k >= 2 ? 0.13 : 0);
        });
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
      geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
      geo.computeVertexNormals();
      g.add(new THREE.Mesh(geo, curbMat));
    }
  }
  // buiten de bebouwde kom: grindberm langs de bredere wegen
  const shoulder = d => !urban(d) && widthAt(W, d) >= 4;
  if (!W.road.vlak && W.road.width.some(w => w >= 4)) {
    const shMat = A.gravel ? pbr('gravel', {}) : new THREE.MeshLambertMaterial({ vertexColors: true });
    const sc = () => (A.gravel ? [0.9, 0.87, 0.8] : [0.42, 0.4, 0.36]);
    for (const side of [-1, 1]) {
      // nieuw beeld: een smalle, begroeide rand in plaats van een kale strook van 70 cm
      const outer = (w, d) =>
        w / 2 +
        (Q.modern ? 0.4 : 0.68) +
        0.13 * Math.sin(d * 0.91 + side) +
        0.18 * Math.sin(d * 0.33 + side) +
        0.055 * Math.cos(d * 1.46);
      const m = new THREE.Mesh(
        ribbon(
          (w, d) => (side > 0 ? w / 2 : -outer(w, d)),
          (w, d) => (side > 0 ? outer(w, d) : -w / 2),
          0.035,
          sc,
          1,
          null,
          d => shoulder(d) && !atJunction(side, d) && !covered(side, d, 0.3)
        ),
        shMat
      );
      const col = m.geometry.attributes.color,
        coords = m.geometry.attributes.uv;
      for (let i = 0; i < col.count; i++) {
        const d = coords.getY(i),
          edge = Math.abs(coords.getX(i)) - widthAt(W, d) * 0.5;
        if (edge > (Q.modern ? 0.05 : 0.23)) col.setXYZ(i, 0.61, 0.77, 0.39);
      }
      m.receiveShadow = true;
      g.add(m);
    }
  }
  const white = () => [0.92, 0.92, 0.9];
  const markAt = d => W.road.marking[Math.min(W.road.marking.length - 1, Math.floor(d / 20))];
  const lineMat = new THREE.MeshLambertMaterial({ vertexColors: true });
  lineMat.polygonOffset = true;
  lineMat.polygonOffsetFactor = lineMat.polygonOffsetUnits = -4;
  if (W.lario || euLight) finish(lineMat, 'strisce', euLight, A);
  // fietsstroken uit OSM (cycleway=lane): in Nederland rood, met een onderbroken streep aan de binnenkant
  const laneAt = (side, d) =>
    ((W.road.lane?.[Math.min(W.road.lane.length - 1, Math.floor(d / 20))] || 0) & (side > 0 ? 1 : 2)) > 0;
  const laneW = w => Math.min(1.7, w * 0.27);
  if (W.road.lane?.some(Boolean)) {
    const redMat = A.asphalt ? pbr('asphalt', {}) : new THREE.MeshLambertMaterial({ vertexColors: true });
    redMat.color.setScalar(A.asphalt ? 1.5 : 1);
    redMat.polygonOffset = true;
    redMat.polygonOffsetFactor = redMat.polygonOffsetUnits = -2;
    const lint = (side, a, b, y, k, dash) =>
      ribbon(
        w => (side > 0 ? a(w) : -b(w)),
        w => (side > 0 ? b(w) : -a(w)),
        y,
        k,
        1,
        dash,
        d => laneAt(side, d) && !kruis(d) && !(dash && atJunction(side, d))
      );
    for (const side of [1, -1]) {
      if (W.road.lane_red) {
        const m = new THREE.Mesh(
          lint(
            side,
            w => w / 2 - laneW(w),
            w => w / 2 - 0.02,
            0.048,
            () => [0.78, 0.27, 0.21]
          ),
          redMat
        );
        m.receiveShadow = true;
        g.add(m);
      }
      const m = new THREE.Mesh(
        lint(
          side,
          w => w / 2 - laneW(w) - 0.12,
          w => w / 2 - laneW(w),
          0.05,
          white,
          [2, 2]
        ),
        lineMat
      );
      m.receiveShadow = true;
      g.add(m);
    }
  }
  // kantstrepen en middenstreep alleen waar geen foto-wegdek ligt (daar staat de echte belijning al op)
  const edge = side =>
    ribbon(
      // van links naar rechts opgeven: andersom ligt het lint ondersteboven en zie je de linker streep niet
      w => (side > 0 ? w / 2 - 0.35 : -(w / 2 - 0.22)),
      w => (side > 0 ? w / 2 - 0.22 : -(w / 2 - 0.35)),
      0.05,
      d => (markAt(d) >= 1 ? white() : roadCol(d)),
      1,
      null,
      d =>
        (!(W.lario || W.europa) || markAt(d) >= 1) &&
        !atJunction(side, d) &&
        !kruis(d) &&
        !laneAt(side, d) &&
        !covered(side, d, -0.2)
    );
  [
    edge(1),
    edge(-1),
    ribbon(
      () => -0.06,
      () => 0.06,
      0.05,
      d => (markAt(d) >= 2 ? white() : roadCol(d)),
      1,
      [3, 3],
      d => (!(W.lario || W.europa) || markAt(d) >= 2) && !kruis(d) && !(laneAt(1, d) && laneAt(-1, d))
    ),
  ].forEach(geo => {
    const m = new THREE.Mesh(geo, lineMat);
    m.receiveShadow = true;
    g.add(m);
  });
  roadDetails(W, g, urban);
  return g;
}
// Ronde stukken asfalt waar het lint tekortschiet: op een keerpunt (heen en terug over dezelfde weg) valt de dwarsrichting
// weg en ontstaat er een gat; bij een scherpe knik blijft de buitenhoek open.
function roadCaps(W, mat, colorFn, keep = null) {
  const R = W.route,
    n = R.x.length,
    pos = [],
    col = [],
    uv = [];
  for (let i = 1; i < n - 1; i++) {
    if (overslaan(W, i)) continue;
    const ax = R.x[i] - R.x[i - 1],
      az = R.z[i] - R.z[i - 1],
      bx = R.x[i + 1] - R.x[i],
      bz = R.z[i + 1] - R.z[i];
    const cos = (ax * bx + az * bz) / (Math.hypot(ax, az) * Math.hypot(bx, bz) || 1);
    if (cos > 0.8) continue; // flauwer dan ± 37° per 2 m: het lint zelf is goed genoeg
    if (keep && !keep(i * R.step)) continue;
    const d = i * R.step,
      w = widthAt(W, d) / 2,
      c = colorFn(d);
    for (let k = 0; k < 20; k++)
      for (const a of [null, (k + 1) / 20, k / 20]) {
        const x = a === null ? 0 : Math.cos(a * 2 * Math.PI) * w,
          z = a === null ? 0 : Math.sin(a * 2 * Math.PI) * w;
        pos.push(R.x[i] + x, R.y[i] + 0.039, R.z[i] + z);
        col.push(...c);
        uv.push(x, d + z);
      }
  }
  if (!pos.length) return null;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, mat);
  m.receiveShadow = true;
  return m;
}
// ---- wegdetails (naar het voorbeeld van REZVIVO): putdeksels, zebrapaden, drempels, geparkeerde auto's
// Gietijzeren putdeksel met ruitpatroon, getekend: rond, dus zonder zichtbare tegel eromheen
function putdeksel() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const x = c.getContext('2d'),
    rond = (r, kleur) => {
      x.fillStyle = kleur;
      x.beginPath();
      x.arc(128, 128, r, 0, 7);
      x.fill();
    };
  rond(126, '#45433f');
  rond(114, '#2b2a28');
  rond(110, '#5d5a55');
  x.save();
  x.clip();
  x.translate(128, 128);
  x.rotate(Math.PI / 4);
  x.fillStyle = '#48453f';
  for (let u = -160; u < 160; u += 22)
    for (let v = -160; v < 160; v += 22) x.fillRect(u + ((v / 22) & 1 ? 0 : 11), v, 13, 8);
  x.restore();
  rond(9, '#33312e');
  return new THREE.CanvasTexture(c);
}
/** Putdeksels, zebrapaden en drempels op de route. */
function roadDetails(W, g, urban) {
  let seed = 1234567;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const L = W.length,
    groups = { mh: [], zebra: [], bump: [], bumpY: [] };
  const quad = (d, lat, w, l, y, uv) => {
    const p = posAt(d),
      q = new THREE.PlaneGeometry(w, l);
    q.rotateX(-Math.PI / 2);
    q.rotateY(-p.h);
    q.translate(p.x + Math.cos(p.h) * lat, p.y + y, p.z + Math.sin(p.h) * lat);
    if (uv) {
      const a = q.attributes.uv;
      for (let i = 0; i < a.count; i++) a.setXY(i, uv[0] + a.getX(i) * uv[2], uv[1] + a.getY(i) * uv[3]);
    }
    return q;
  };
  // putdeksels: in de bebouwde kom om de 20-45 m, af en toe buiten de kom
  for (let d = 15; d < L - 10; d += 20 + rnd() * 25) {
    if ((!urban(d) && rnd() > 0.12) || W.omit?.[Math.round(d / 2)]) continue;
    const w = widthAt(W, d),
      lat = (rnd() < 0.5 ? -1 : 1) * w * (0.12 + rnd() * 0.18);
    groups.mh.push(quad(d, lat, 0.7, 0.7, 0.052));
  }
  // zebrapaden op OSM-oversteekplaatsen
  for (const d of W.road.crossings || []) {
    if (d < 5 || d > L - 5) continue;
    const w = widthAt(W, d);
    for (let x = -w / 2 + 0.5; x < w / 2 - 0.3; x += 1.0) groups.zebra.push(quad(d, x + 0.25, 0.5, 3.0, 0.056));
  }
  // verkeersdrempels: zwart-geel gestreept, met een bolling
  for (const d of W.road.bumps || []) {
    if (d < 5 || d > L - 5) continue;
    const w = widthAt(W, d),
      p = posAt(d);
    const b = new THREE.CylinderGeometry(0.9, 0.9, w, 16, 1, false, -0.45, 0.9);
    b.rotateZ(Math.PI / 2);
    b.scale(1, 0.13, 1);
    b.rotateY(-p.h);
    b.translate(p.x, p.y - 0.79 * 0.13 + 0.05, p.z);
    groups.bump.push(b);
    for (let x = -w / 2 + 0.25; x < w / 2; x += 1.0) groups.bumpY.push(quad(d, x + 0.25, 0.5, 1.2, 0.17));
  }
  const add = (list, mat, y = 0) => {
    if (!list.length) return;
    const m = new THREE.Mesh(mergeGeometries(list), mat);
    m.receiveShadow = true;
    g.add(m);
  };
  const mhTex = putdeksel();
  mhTex.colorSpace = THREE.SRGBColorSpace;
  mhTex.anisotropy = 4;
  add(
    groups.mh,
    new THREE.MeshLambertMaterial({
      map: mhTex,
      transparent: true,
      alphaTest: 0.3,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -5,
      polygonOffsetUnits: -5,
    })
  );
  add(
    groups.zebra,
    new THREE.MeshLambertMaterial({
      color: 0xe8e8e4,
      polygonOffset: true,
      polygonOffsetFactor: -5,
      polygonOffsetUnits: -5,
    })
  );
  add(groups.bump, new THREE.MeshLambertMaterial({ color: 0x222222 }));
  add(groups.bumpY, new THREE.MeshLambertMaterial({ color: 0xd8b21a, polygonOffset: true, polygonOffsetFactor: -2 }));
  placeSigns(W, g);
  if (!W.lario) placeCars(W, g, urban, rnd);
}
// plaatsnaamborden: wit met zwarte rand (Italië/Frankrijk), geel in NL/BE/DE; bij het verlaten met rode streep
function placeSigns(W, g) {
  const list = W.road.places || [];
  if (!list.length) return;
  const north = W.region === 'north' || W.region === 'central';
  const poleMat = new THREE.MeshLambertMaterial({ color: 0x8a8d90 });
  for (const [d, name, kind] of list) {
    const c = document.createElement('canvas');
    c.width = 512;
    c.height = 256;
    const x = c.getContext('2d');
    x.fillStyle = north ? '#f5c400' : '#ffffff';
    x.fillRect(0, 0, 512, 256);
    x.strokeStyle = '#111';
    x.lineWidth = 14;
    x.strokeRect(14, 14, 484, 228);
    x.fillStyle = '#111';
    let fs = 110;
    x.font = `bold ${fs}px Arial, sans-serif`;
    const nm = String(name).toUpperCase();
    while (x.measureText(nm).width > 440 && fs > 30) {
      fs -= 6;
      x.font = `bold ${fs}px Arial, sans-serif`;
    }
    x.textAlign = 'center';
    x.textBaseline = 'middle';
    x.fillText(nm, 256, 132);
    if (kind === 1) {
      x.strokeStyle = '#d0021b';
      x.lineWidth = 22;
      x.beginPath();
      x.moveTo(40, 230);
      x.lineTo(472, 26);
      x.stroke();
    }
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    const p = posAt(d),
      w = widthAt(W, d),
      lat = w / 2 + 1.4;
    const grp = new THREE.Group();
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 0.8), new THREE.MeshLambertMaterial({ map: tex }));
    panel.position.y = 2.1;
    grp.add(panel);
    const back = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 0.8), poleMat);
    back.rotation.y = Math.PI;
    back.position.set(0, 2.1, -0.01);
    grp.add(back);
    for (const sx of [-0.55, 0.55]) {
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 2.5, 8), poleMat);
      pole.position.set(sx, 1.25, -0.03);
      grp.add(pole);
    }
    const hh = heightAt(p.x + Math.cos(p.h) * lat, p.z + Math.sin(p.h) * lat);
    grp.position.set(p.x + Math.cos(p.h) * lat, Math.max(p.y, hh ? hh.y : p.y) - 0.1, p.z + Math.sin(p.h) * lat);
    grp.rotation.y = -p.h; // bord kijkt naar de aankomende fietser (vlak-normaal +z -> tegen de rijrichting in)
    grp.traverse(o => {
      if (o.isMesh) o.castShadow = true;
    });
    g.add(grp);
  }
}
// geparkeerde auto's: in de kom op brede straten, aan de overkant
async function placeCars(W, g, urban, rnd) {
  const want = [],
    plekken = [];
  for (let d = 40; d < W.length - 30; d += 18 + rnd() * 40) {
    if (!urban(d) || widthAt(W, d) < 5.5 || W.omit?.[Math.round(d / 2)]) continue;
    if (rnd() < 0.35) continue;
    const n = 1 + Math.floor(rnd() * 3);
    for (let k = 0; k < n; k++) want.push(d + k * 5.4);
  }
  const armen = W.road.junctions || [];
  for (const d of want.slice(0, 160)) {
    if (armen.some(a => a[1] < 0 && Math.abs(a[0] - d) < a[2] / 2 + 7)) continue; // een inrit of zijstraat blijft vrij
    const p = posAt(d),
      lat = -(widthAt(W, d) / 2 + 0.55), // links, half op de stoep: dan kan het verkeer erlangs (leven.js)
      x = p.x + Math.cos(p.h) * lat,
      z = p.z + Math.sin(p.h) * lat;
    if (onOtherPass(x, z, d, 2.0)) continue;
    const hel = Math.atan2(posAt(d + 1.5).y - posAt(d - 1.5).y, 3);
    // tegen de rijrichting in: aan de linkerkant staat de neus naar je toe; half op de stoep, dus een tikje scheef
    plekken.push({ x, y: p.y + 0.1, z, h: -p.h + (rnd() - 0.5) * 0.04, hel, scheef: 0.03 });
  }
  if (!plekken.length) return;
  const { geparkeerd } = await import('./bundel.js');
  if (!g.parent && g.userData.dead) return;
  await geparkeerd(g, plekken, rnd);
}

function widthAt(W, d) {
  const w = W.road.w2;
  if (!w) return W.road.width[Math.min(W.road.width.length - 1, Math.floor(d / 20))];
  const f = Math.max(0, Math.min(w.length - 1, d / 2)), // per 2 m, met vloeiende overgangen (15.4)
    i = Math.floor(f);
  return w[i] + (w[Math.min(w.length - 1, i + 1)] - w[i]) * (f - i);
}

const isUrban = d => (W.road.urban || [])[Math.min((W.road.urban || [0]).length - 1, Math.floor(d / 20))] === 1;
const levenEnv = {
  posAt,
  heightAt,
  urban: isUrban,
  // wegsoort uit OpenStreetMap en hoe stads het hier is (0-1); werelden van voor 15.4 weten dat niet
  wegsoort: d => W.road.soort?.[Math.min(W.road.soort.length - 1, Math.max(0, Math.floor(d / 20)))] || null,
  stads: d => {
    const q = W.road.dicht;
    return q ? q[Math.min(q.length - 1, Math.max(0, Math.floor(d / 20)))] : isUrban(d) ? 0.45 : 0.05;
  },
  get seizoen() {
    return season;
  },
  get fietsland() {
    return W.land ? W.land === 'nl' : !!W.europa?.styles?.includes('Lage Landen');
  },
  get camera() {
    return camera;
  },
  widthAt: (w, d) => widthAt(w, Math.max(0, d)),
  opAnder: (x, z, d) => onOtherPass(x, z, d, 0.2),
  publiek: d => bijPubliek(d),
  opZij: (x, z) => onSideRoad(x, z, 0.3),
  akker: (x, z) => tiles.get(`${Math.floor(x / W.tile)}_${Math.floor(z / W.tile)}`)?.akker?.has(vakje(x, z)),
  opWeg: (x, z) => onRoad(x, z, 1.5) || onSideRoad(x, z, 1),
  wereld: () => W,
  get licht() {
    return Q.integrated;
  },
};
export function herzetLeven() {
  if (!W) return;
  ruimLeven(scene);
  return Promise.all([zetLeven(scene, W, levenEnv), zetSfeer(scene, W, levenEnv).then(rookPlekken)]);
}
// Rook: schoorstenen van alle geladen tegels, een op de drie brandt
function rookPlekken() {
  const lijst = [];
  for (const r of tiles.values())
    for (const q of r.rook || []) if (Math.abs(Math.round(q[0] * 7 + q[2] * 13)) % 3 === 0) lijst.push(q);
  rookBij(lijst);
}
// Trainingsrit: aan de voet van elke klim staat de naam op de weg, op de top een lijn. Kleuren als in de Klimkaart.
let klimLijnen = [];
const KRACHT = { maximaal: '#007965', omslag: '#355bbe', tempo: '#783e91' };
/** Lijn over de weg bij de voet en de top van elke klim. */
function zetKlimLijnen() {
  const gezet = [],
    uit = [];
  const zet = (soort, d, tekst, kleur) => {
    const p = posAt(d);
    if (gezet.some(q => Math.hypot(q.x - p.x, q.z - p.z) < 7)) return; // dezelfde klim, tweede keer
    gezet.push(p);
    uit.push(groundBanner(soort, d, tekst, kleur));
  };
  for (const b of W.rit?.blokken || []) {
    if (b.soort !== 'interval') continue;
    const m = Math.floor(b.duur / 60),
      s = String(Math.round(b.duur % 60)).padStart(2, '0');
    zet('voet', b.van + 3, `${b.naam}  ${m}:${s}`, KRACHT[b.kracht] || KRACHT.maximaal);
    zet('top', b.tot - 7, 'TOP', KRACHT[b.kracht] || KRACHT.maximaal);
  }
  return uit;
}
/** Een beschilderde strook op de weg, zoals START of de voet van een klim. */
function groundBanner(kind, d, tekst = 'START', kleur = '#58c322') {
  const t = canvasTex(
    512,
    96,
    (x, w, h) => {
      if (kind === 'voet' || kind === 'top') {
        x.fillStyle = kleur;
        x.fillRect(0, 0, w, h);
        x.fillStyle = '#fff';
        x.fillRect(0, 0, w, 7);
        x.fillRect(0, h - 7, w, 7);
        x.textAlign = 'center';
        x.textBaseline = 'middle';
        x.font = '800 52px Overpass, sans-serif';
        x.fillText(tekst, w / 2, h / 2 + 4, w - 40);
      } else if (kind === 'start') {
        x.fillStyle = '#58c322';
        x.fillRect(0, 0, w, h);
        x.fillStyle = '#fff';
        x.font = 'italic 900 64px sans-serif';
        x.textAlign = 'center';
        x.fillText('START', w / 2, 72);
      } else {
        for (let i = 0; i < 16; i++)
          for (let j = 0; j < 3; j++) {
            x.fillStyle = (i + j) % 2 ? '#111' : '#f5f5f5';
            x.fillRect(i * 32, j * 32, 32, 32);
          }
      }
    },
    false
  );
  const p = posAt(d),
    w = widthAt(W, d);
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w, kind === 'voet' || kind === 'top' ? 2.8 : 1.4), // letters uitgerekt, zoals op echt asfalt
    new THREE.MeshLambertMaterial({
      map: t,
      polygonOffset: true, // anders wint het asfalt (dat zelf al van zijwegen wint)
      polygonOffsetFactor: -8,
      polygonOffsetUnits: -8,
    })
  );
  m.receiveShadow = true;
  m.rotation.order = 'YXZ';
  m.rotation.y = -p.h;
  m.rotation.x = Math.atan2(posAt(d + 1).y - posAt(d - 1).y, 2) - Math.PI / 2; // mee met de helling
  m.position.set(p.x, p.y + 0.07, p.z);
  scene.add(m);
  return m;
}

// ------------------------------------------------------------------ positie op de route
export function posAt(d) {
  const R = W.route,
    i = Math.max(0, Math.min(R.x.length - 2, Math.floor(d / R.step))),
    j = i + 1;
  const t = Math.max(0, Math.min(1, (d - i * R.step) / Math.max(0.0001, Math.min(R.step, W.length - i * R.step))));
  // kompasrichting (rad), over ± 3 punten; tussen twee punten in loopt hij gelijkmatig door
  const k0 = Math.max(0, i - 3),
    k1 = Math.min(R.x.length - 1, i + 3),
    k2 = Math.max(0, i - 2),
    k3 = Math.min(R.x.length - 1, i + 4);
  const h = Math.atan2(
    (R.x[k1] - R.x[k0]) * (1 - t) + (R.x[k3] - R.x[k2]) * t,
    -((R.z[k1] - R.z[k0]) * (1 - t) + (R.z[k3] - R.z[k2]) * t)
  );
  return { x: R.x[i] + (R.x[j] - R.x[i]) * t, y: R.y[i] + (R.y[j] - R.y[i]) * t, z: R.z[i] + (R.z[j] - R.z[i]) * t, h };
}

// ------------------------------------------------------------------ tegels streamen
function tileDist(t, x, z) {
  const cx = t.x + W.tile / 2,
    cz = t.z + W.tile / 2;
  return Math.hypot(cx - x, cz - z) - W.tile * 0.7;
}
let loading = 0,
  tegelsKlaar = 0; // telt op bij elke tegel die klaar is met laden
// Lang rekenwerk in hapjes: tijdens het rijden na 5 ms even het beeld laten tekenen, zodat een nieuwe tegel geen hapering
// geeft. Bij het laden vooraf mag het in grotere stukken.
let hap = 0;
async function adem() {
  const max = state.running ? 5 : 60;
  if (performance.now() - hap < max) return;
  await new Promise(r => (document.hidden ? setTimeout(r) : requestAnimationFrame(r)));
  hap = performance.now();
}
let verteland = null, // bomen en dorpen tot 4 km (verteland.js)
  verteAt = 0,
  bosNu = 0;
/** Hoeveel stukken landschap in de buurt zijn al binnen? Voor de balk op het startscherm en het logboek. */
export function landschap() {
  if (!W || !tiles.size) return { klaar: 0, nodig: 1, mislukt: 0 };
  const p = posAt(state.d);
  return voortgang(planVoor(p.x, p.z), Q.drawDist, id => tiles.get(id)?.state);
}
const kijkt = new THREE.Vector3();
/** Vooruit langs de route kijken, ook om de bocht: wat er aankomt laadt eerst. Wat je achter je laat gaat eerder weg. */
function planVoor(x, z) {
  const d = lastDistance ?? state.d ?? 0,
    h = posAt(d).h;
  camera.getWorldDirection(kijkt);
  return tegelplan({
    tegels: W.tiles,
    maat: W.tile,
    hier: { x, z },
    rij: [Math.sin(h), -Math.cos(h)],
    kijk: [kijkt.x, kijkt.z],
    voor: [0.3, 0.55, 0.8].map(f => posAt(Math.min(W.length, d + f * Q.drawDist))),
  });
}
// Hooguit acht keer per seconde een nieuw plan, en meteen als er een laadplek vrijkomt of je ver bent gesprongen.
let vorigPlan = { W: null, nu: 0, x: 0, z: 0, bezig: 0 };
/** Laadt de tegels rond de fietser, hooguit drie tegelijk, en probeert een mislukte later opnieuw. */
function streamTiles(x, z) {
  const nu = performance.now(),
    v = vorigPlan;
  if (v.W === W && nu - v.nu < 125 && loading >= v.bezig && Math.hypot(x - v.x, z - v.z) < 8) return;
  for (const { t, d } of planVoor(x, z)) {
    const have = tiles.get(t.id);
    const opnieuw = have?.state === 'error' && nu >= have.weer;
    if (d < Q.drawDist && (!have || opnieuw) && loading < 3) {
      loadTile(t, have?.pogingen);
    } else if (have && d > Q.drawDist + (Q.integrated ? 110 : 250)) {
      disposeTile(have);
      tiles.delete(t.id);
    }
  }
  vorigPlan = { W, nu, x, z, bezig: loading };
}
const vakje = (x, z) => Math.floor(x / 5) + ',' + Math.floor(z / 5);
/**
 * Laadt één tegel en zet hem in de scène: terrein, weg, huizen en alle losse dingen. Mag elk moment afgebroken
 * worden als je van wereld wisselt.
 */
async function loadTile(t, pogingen = 0) {
  const rec = { group: new THREE.Group(), state: 'loading', pogingen };
  rec.group.name = 'tegel ' + t.id;
  tiles.set(t.id, rec);
  loading++;
  try {
    const base = `/worlds/${slug}/tiles/${t.id}`;
    const rev = W.europa ? '?v=' + encodeURIComponent(W.europa.revision || 'eu1') : W.lario ? '?v=3' : '';
    const geometry = () =>
      t.meshopt
        ? loader.loadAsync(base + '.meshopt.glb' + rev).catch(err => {
            console.warn('Gecomprimeerde tegel niet beschikbaar', err.message);
            return loader.loadAsync(base + '.glb' + rev);
          })
        : loader.loadAsync(base + '.glb' + rev);
    const [gltf, inst] = await Promise.all([
      t.glb ? geometry() : null,
      fetch(base + '.json' + rev).then(r => {
        if (!r.ok) throw new Error(`${t.id}.json: ${r.status}`); // een foutmelding is ook geldige JSON
        return r.json();
      }),
    ]);
    if (tiles.get(t.id) !== rec) return;
    rec.x = t.x + W.tile / 2;
    rec.z = t.z + W.tile / 2;
    rec.rook = inst.rook;
    delete inst.rook;
    if (gltf) {
      const delen = [];
      gltf.scene.traverse(o => o.isMesh && delen.push(o));
      for (const o of delen) {
        await adem();
        if (tiles.get(t.id) !== rec) return halfAf(rec, t);
        const name = o.name || o.parent?.name;
        if (name === 'roofs' && t.ortho_hr && Q.photoGround) {
          // daken: de echte luchtfoto er van bovenaf op
          rec.ortho ||= photoTex(`${base}_ortho.jpg?v=${W.version}`, false);
          o.material = new THREE.MeshLambertMaterial({ map: rec.ortho, side: THREE.DoubleSide, flatShading: true });
          rec.own = (rec.own || []).concat([o.material]);
          if (!rec.own.includes(rec.ortho)) rec.own.push(rec.ortho);
        } else if (Q.photoGround && ((name === 'terrain' && t.ortho) || (name === 'roads' && t.ortho_hr))) {
          // luchtfoto als ondergrond en (bij scherpe luchtfoto's) ook op de zijwegen: echte strepen en zebrapaden
          rec.ortho ||= photoTex(`${base}_ortho.jpg?v=${W.version}`, false);
          o.material = orthoMaterial(
            rec.ortho,
            name === 'roads' ? (A.asphalt ? A.asphalt.map : TEX.road) : groundDetail(),
            t.ortho_hr,
            name === 'roads'
          );
          if (name === 'roads') {
            o.material.polygonOffset = true;
            o.material.polygonOffsetFactor = -1;
          }
          rec.own = (rec.own || []).concat([o.material]);
          if (!rec.own.includes(rec.ortho)) rec.own.push(rec.ortho);
        } else {
          o.material = materialFor(name);
          if (o.material === MATS.water) (rec.water ||= []).push(o);
          // zijwegen en kruisingsvlakken net zo licht als de hoofdweg (die krijgt een genormaliseerde tint):
          // anders liggen er donkere vlekken en wiggen bij elke aansluiting
          if (
            name === 'roads' &&
            A.asphalt &&
            !W.lario &&
            o.geometry.attributes.color &&
            !o.geometry.userData.tintFixed
          ) {
            const c = o.geometry.attributes.color;
            for (let i = 0; i < c.count; i++) {
              const r = c.getX(i),
                g2 = c.getY(i),
                b = c.getZ(i),
                m = Math.max(r, g2, b, 0.05);
              const k = 0.78 / m;
              c.setXYZ(i, 0.39 + k * 0.5 * r, 0.39 + k * 0.5 * g2, 0.39 + k * 0.5 * b);
            } // ×1,6 in het materiaal = ×1,25 zoals de hoofdweg
            c.needsUpdate = true;
            o.geometry.userData.tintFixed = true;
          }
        }
        registerDetails(rec, name, o);
        if (name === 'terrain') {
          if (W.europa && o.geometry.attributes.uv) o.geometry.setAttribute('perceel', o.geometry.attributes.uv);
          terrainUV(o.geometry, t.ortho && Q.photoGround ? t : null);
          heightGrid(o.geometry, true);
        }
        if (name === 'gazon') {
          terrainUV(o.geometry, null);
          if (W.europa)
            o.geometry.setAttribute(
              'perceel',
              new THREE.BufferAttribute(new Float32Array(2 * o.geometry.attributes.position.count), 2)
            );
        }
        if (name === 'terrain' || name === 'shoulders' || name === 'gazon') kleurGras(o.geometry);
        if (name === 'roads')
          terrainUV(o.geometry, t.ortho_hr && Q.photoGround ? t : null); // meters of luchtfoto-tegel
        else if (SIDE.includes(name)) terrainUV(o.geometry, null);
        if (isRoadMesh(name)) addRoadMesh(o.geometry);
        o.receiveShadow = true;
        o.castShadow =
          ['walls', 'roofs'].includes(name) ||
          (W.europa && /^b_(eu_|brick|stone|concrete|plaster|wood)/.test(name)) ||
          (W.lario && /^b_(plaster|brick|concrete|stone|wood|roof_tile|roof_slate)$/.test(name));
        o.matrixAutoUpdate = false;
        o.updateMatrix();
        rec.group.add(o); // de tegel heeft geen tussenlagen nodig
      }
    }
    if (inst.lario) {
      retaining(rec.group, inst, MODELS.wall.parts[0].mat);
      inst.lario.Barriera = (inst.guardrail || []).map(([x, y, z, len, t, a]) => [x, y, z, t, len / 4.15, a]);
      inst.lario.Segnalimite = (inst.delineator || []).map(([x, y, z, t]) => [x, y, z, t, 1]);
      delete inst.guardrail;
      delete inst.delineator;
      if ((season === 'herfst' || season === 'winter') && inst.lario.Platano) {
        // Lario stores yaw before scale, unlike normal tile rows.
        inst.eu_plane = inst.lario.Platano.map(([x, y, z, a, s]) => [x, y, z, 0.87 * s, a]);
        delete inst.lario.Platano;
      }
      placeLario(rec.group, inst.lario);
      delete inst.lario;
    }
    rec.akker = new Set();
    for (const k of ['bd_voren', 'bd_aardappels']) for (const q of inst[k] || []) rec.akker.add(vakje(q[0], q[2]));
    for (const k of ['wheat', 'barley', 'maize', 'corn', 'rape', 'roots', 'sunflower'])
      for (const q of inst['eu_' + k] || []) rec.akker.add(vakje(q[0], q[2]));
    rec.group.userData.grains = [...(inst.eu_wheat || []), ...(inst.eu_barley || [])];
    // nieuw beeld: heggen krijgen dezelfde struiken als de rest (bomen.js) in plaats van donkere bollen
    const plants = Q.modern ? hedgesToBushes(inst) : inst;
    if (plants !== inst) ((inst.bush = plants.bush), delete inst.hedge);
    grow(rec.group, inst, W, Q.density, deelBij(t.x + W.tile / 2, t.z + W.tile / 2), season);
    if (inst.pui || inst.plaat || inst.knoop || inst.kabel) rec.own = (rec.own || []).concat(puien(rec.group, inst));
    await adem();
    // de grote bloemenkaarten zijn vervangen door berm.js; de kleine horen bij de voortuinen
    if (Q.modern && inst.eu_flowers) inst.eu_flowers = inst.eu_flowers.filter(q => q[3] < 0.62);
    zetBouwdoos(rec.group, inst, W, Q.integrated, season, modelgrens);
    if (W.europa) scatter(rec.group, inst, season, Q.modern);
    await adem();
    addInstances(rec.group, inst);
    if (tiles.get(t.id) !== rec) return halfAf(rec, t);
    vast(rec.group);
    scene.add(rec.group);
    tegelsKlaar++;
    rookPlekken();
    if (pogingen) console.info('tegel', t.id, 'alsnog geladen');
    rec.state = 'ready';
    // Gras, bloemen en ondergroei staan tot 72 m voor je en 40 m naast de weg. Een tegel verderop verandert daar niets aan;
    // tot 15.9 werd bij elke tegel alles opnieuw uitgerekend. Voor de bomen dichtbij geldt hetzelfde (15.18).
    const hier = posAt(lastDistance ?? state.d),
      ver = tileDist(t, hier.x, hier.z);
    if (ver < 140) grassAt = coverAt = -1e9;
    if (ver < BOOMSTRAAL + 20) nearAt.x = 1e9;
  } catch (e) {
    rec.pogingen++;
    if (rec.pogingen <= 3) console.error('tegel', t.id, `poging ${rec.pogingen}`, String(e && e.stack));
    // half geladen resten weg; na een tijdje probeert streamTiles het opnieuw
    if (tiles.get(t.id) !== rec) return halfAf(rec, t);
    disposeTile(rec);
    Object.assign(rec, { group: new THREE.Group(), own: null, water: null, ortho: null, rook: null });
    rec.weer = performance.now() + wachttijd(rec.pogingen);
    rec.state = 'error';
  } finally {
    loading--;
  }
}
// de tegel is tijdens het laden alweer uit beeld geraakt: weg met wat er al was
function halfAf(rec, t) {
  disposeTile(rec, tiles.has(t.id));
}
// Wat stilstaat hoeft niet elk beeld door de plaatsberekening van three.js (dat gebeurde per tekengang opnieuw, voor
// duizenden voorwerpen).
function vast(groep) {
  groep.updateMatrixWorld(true);
  groep.traverse(o => (o.matrixAutoUpdate = false));
  groep.updateMatrixWorld = () => {};
}
const MATS = {};
/** Het materiaal bij een naam uit de tegel, één keer gemaakt en daarna gedeeld. */
function materialFor(name) {
  if (!MATS.terrain) {
    const gd = groundDetail().clone();
    gd.repeat.set(1 / (A.grass?.scale || 2.5), 1 / (A.grass?.scale || 2.5));
    gd.needsUpdate = true;
    MATS.terrain = landMaterial();
    MATS.terrain.color.setScalar(W.lario ? 0.86 : W.europa ? 0.95 : 1.15);
    MATS.walls = weather(
      new THREE.MeshLambertMaterial({ vertexColors: true, map: TEX.facade, side: THREE.DoubleSide })
    );
    MATS.roofs = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, flatShading: true });
    MATS.water = gpu3.active
      ? gpu3.pond(new THREE.MeshBasicMaterial())
      : new THREE.MeshStandardMaterial({ color: 0x2c4d52, roughness: 0.16, metalness: 0.25 });
    MATS.roads = A.asphalt
      ? pbr('asphalt', { side: THREE.FrontSide, polygonOffset: true, polygonOffsetFactor: -1 })
      : new THREE.MeshLambertMaterial({
          vertexColors: true,
          map: TEX.road,
          polygonOffset: true,
          polygonOffsetFactor: -1,
        });
    if (A.asphalt) MATS.roads.normalScale?.set(0.6, 0.6);
    if (gpu3.active && A.asphalt?.leven && (W.lario || euLight)) finish(MATS.roads, 'zijweg', euLight, A);
    if (A.asphalt) MATS.roads.color.setScalar(W.europa ? 1.45 : 1.6);
    else if (TEX.road !== TEX.asphalt) MATS.roads.color.setScalar(1.45);
    else {
      const r = TEX.road.clone();
      r.repeat.set(0.25, 0.25);
      r.needsUpdate = true;
      MATS.roads.map = r;
    }
  }
  if (name === 'gazon' && !MATS.gazon) {
    // zelfde grond als het terrein eronder, een paar centimeter hoger
    const m = (MATS.gazon = landMaterial());
    m.color.copy(MATS.terrain.color);
    m.polygonOffset = true;
    m.polygonOffsetFactor = m.polygonOffsetUnits = -1;
    if (W.lario || euLight) finish(m, 'terrain', euLight, A);
  }
  if (SIDE.includes(name) && !MATS[name]) {
    const [cat, bright] = {
      tracks: ['gravel', 1.5],
      setts: [A.eu_kassei ? 'eu_kassei' : A.cobble ? 'cobble' : 'paving', 1.7],
      pavement: [A.eu_kassei ? 'eu_kassei' : 'paving', 1.23],
      shoulders: ['gravel', 1],
      marks: [null, 1],
    }[name];
    const m = A[cat] ? pbr(cat, {}) : new THREE.MeshLambertMaterial({ vertexColors: true });
    if (A[cat]) m.color.setScalar(bright);
    m.polygonOffset = true;
    m.polygonOffsetFactor = m.polygonOffsetUnits = { marks: -3, shoulders: 0 }[name] ?? -1;
    if (W.lario || euLight) finish(m, name === 'marks' ? 'strisce' : 'pietra', euLight, A);
    MATS[name] = m;
  }
  if (name && name.startsWith('b_') && !MATS[name]) {
    const m = name.slice(2);
    MATS[name] =
      m === 'glass'
        ? new THREE.MeshStandardMaterial({
            color: 0x1d2730,
            roughness: 0.04,
            metalness: 0.1,
            envMapIntensity: 2.2,
            side: THREE.DoubleSide,
          })
        : m === 'trim'
          ? new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, side: THREE.DoubleSide })
          : m === 'metal'
            ? new THREE.MeshStandardMaterial({
                vertexColors: true,
                roughness: 0.45,
                metalness: 0.7,
                side: THREE.DoubleSide,
              })
            : m === 'shutter' || m === 'door'
              ? pbr(A.planks ? 'planks' : 'wood', {})
              : m === 'roof_slate'
                ? pbr(A.roof_slate ? 'roof_slate' : 'roof_tile', {}, TEX.asphalt)
                : m === 'plaster' || m === 'concrete'
                  ? weather(pbr(m, {}, TEX.grass))
                  : pbr(m, {}, TEX.asphalt);
  }
  if (W.lario && MATS[name] && !MATS[name].userData.lario) {
    const m = MATS[name];
    m.userData.lario = true;
    if (name === 'b_plaster') m.color.setRGB(1.49, 1.26, 1.06);
    if (name === 'b_stone') m.color.setRGB(1.64, 1.58, 1.55);
    if (name === 'b_metal') {
      m.metalness = 0.16;
      m.roughness = 0.74;
      m.color.set(0xabb7ad);
    }
    if (name === 'b_trim') m.color.set(0xf0dfc0);
    if (name === 'b_door') m.color.setRGB(1.64, 1.18, 0.92);
    if (name === 'b_shutter') {
      m.map = null;
      m.normalMap = null;
      m.roughnessMap = null;
      m.color.setRGB(0.125, 0.417, 0.352);
    }
    if (name === 'b_glass') {
      m.color.set(0x375469);
      m.roughness = 0.29;
    }
    if (name === 'b_roof_tile') m.color.setRGB(1.93, 3.1, 4.7);
    if (['terrain', 'roads', 'b_shutter', 'b_plaster', 'b_stone', 'b_concrete', 'b_glass'].includes(name))
      finish(m, name, null, A);
  }
  if (euLight && MATS[name] && !MATS[name].userData.italia) {
    const m = MATS[name];
    if (name === 'b_glass') {
      m.color.set(0x375469);
      m.roughness = 0.24;
      m.metalness = 0.025;
    }
    if (name === 'b_door' || name === 'b_shutter') {
      m.map = null;
      m.normalMap = null;
      m.roughnessMap = null;
    }
    if (
      name.startsWith('b_eu_') ||
      ['terrain', 'roads', 'b_glass', 'b_shutter', 'b_concrete', 'b_stone'].includes(name)
    )
      finish(m, name, euLight, A);
  }
  return MATS[name] || MATS.terrain;
}
/** Legt de textuur op het terrein: de luchtfoto over de hele tegel, of een zich herhalend patroon. */
function terrainUV(geo, tile) {
  // met luchtfoto: uv over de hele tegel (noord = rij 0); anders herhalende detailtextuur
  const p = geo.attributes.position,
    uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    if (tile) {
      uv[i * 2] = (p.getX(i) - tile.x) / W.tile;
      uv[i * 2 + 1] = (p.getZ(i) - tile.z) / W.tile;
    } else {
      uv[i * 2] = p.getX(i);
      uv[i * 2 + 1] = p.getZ(i);
    } // meters
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
}
// ondergrond: dichtbij fijn detail (gras/asfalt uit de bibliotheek), steile hellingen rots, verder weg de luchtfoto
function groundShader(m, { ortho = false, nearMix = 0.8, detail, detScale = 2.5, rock = true }) {
  const rockTex = A.rock ? A.rock.map : TEX.asphalt,
    rockScale = A.rock ? A.rock.scale : 4;
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, {
      detailMap: { value: detail },
      rockMap: { value: rockTex },
      uNearMix: { value: nearMix },
      uDet: { value: detScale },
      uRock: { value: rockScale },
    });
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWp; varying vec3 vWn;')
      .replace(
        '#include <worldpos_vertex>',
        '#include <worldpos_vertex>\nvWp = (modelMatrix * vec4(transformed, 1.0)).xyz; vWn = normalize(mat3(modelMatrix) * objectNormal);'
      );
    sh.fragmentShader = sh.fragmentShader
      .replace(
        '#include <common>',
        '#include <common>\nuniform sampler2D detailMap, rockMap; uniform float uNearMix, uDet, uRock; varying vec3 vWp; varying vec3 vWn;'
      )
      .replace('#include <map_fragment>', '#include <map_fragment>\nvec3 gBase = diffuseColor.rgb;')
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        // detail genormaliseerd op zijn eigen gemiddelde: voegt structuur toe zonder de kleur te verbleken
        vec3 det = texture2D(detailMap, vWp.xz / uDet).rgb / max(vec3(0.05), textureLod(detailMap, vec2(0.5), 12.0).rgb);
        det = clamp(det, 0.35, 1.8);
        #ifdef GF_ORTHO
          float near = clamp(1.0 - length(vWp.xz - cameraPosition.xz) / 140.0, 0.0, 1.0);
          vec3 nearCol = gBase * det;
          vec3 col = mix(gBase, nearCol, near * uNearMix);
        #else
          vec3 col = diffuseColor.rgb;
        #endif
        #ifdef GF_ROCK
          float rk = smoothstep(0.84, 0.62, vWn.y);
          col = mix(col, texture2D(rockMap, vWp.xz / uRock).rgb * 0.85, rk * 0.9);
        #endif
        diffuseColor.rgb = col;`
      );
    if (ortho) sh.defines = { ...(sh.defines || {}), GF_ORTHO: '' };
    if (rock) sh.defines = { ...(sh.defines || {}), GF_ROCK: '' };
  };
  m.customProgramCacheKey = () => `ground-${ortho}-${rock}-${nearMix}-${detScale}`;
  return m;
}
function orthoMaterial(tex, detail, hr = false, isRoad = false) {
  const m = new THREE.MeshLambertMaterial({ map: tex, vertexColors: !isRoad });
  return groundShader(m, {
    ortho: true,
    nearMix: isRoad ? 0.25 : hr ? 0.45 : 0.85,
    detail: detail || groundDetail(),
    detScale: isRoad ? A.asphalt?.scale || 3 : A.grass?.scale || 2.5,
    rock: !isRoad,
  });
}
// ondergrond zoals Biketerra: getekende materialen per soort land (geen uitvergrote luchtfoto). De soort komt
// uit de kleur van het terrein (palet van OSM + WorldCover op de pc); overgangen mengen vanzelf zacht.
const LANDDBG = { value: 0 };
// gemiddelde kleur van een textuur (lineair), om alleen de structuur over te houden en de kleur van het land te laten
const AVG = {};
/** Gemiddelde kleur van een materiaal, om de tint van foto's op elkaar af te stemmen. */
function avgOf(k) {
  const tex = A[k] ? A[k].map : TEX.ground;
  if (AVG[k]) return AVG[k];
  const v = new THREE.Vector3(0.3, 0.3, 0.3);
  AVG[k] = v;
  const fill = () => {
    try {
      const img = tex.image;
      if (!img || !img.width) return false;
      const c = document.createElement('canvas');
      c.width = c.height = 16;
      const x = c.getContext('2d');
      x.drawImage(img, 0, 0, 16, 16);
      const d = x.getImageData(0, 0, 16, 16).data;
      let r = 0,
        g = 0,
        b = 0;
      for (let i = 0; i < d.length; i += 4) {
        r += (d[i] / 255) ** 2.2;
        g += (d[i + 1] / 255) ** 2.2;
        b += (d[i + 2] / 255) ** 2.2;
      }
      const n = d.length / 4;
      v.set(r / n, g / n, b / n);
      return true;
    } catch {
      return true;
    }
  };
  if (!fill()) {
    const t = setInterval(() => {
      if (fill()) clearInterval(t);
    }, 300);
  }
  return v;
}
export function debugLand(v) {
  LANDDBG.value = v;
}
/** Materiaal van de grond, met een mengsel van gras, akker, bos en rots per plek. */
function landMaterial() {
  const T = k => (A[k] ? A[k].map : TEX.ground);
  const m = new THREE.MeshStandardMaterial({
    vertexColors: true,
    metalness: 0,
    roughness: 1,
    normalMap: A.soilNormal,
    normalScale: new THREE.Vector2(0.45, 0.45),
    roughnessMap: A.soilRough,
  });
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, {
      tSoil: { value: A.soilDetail },
      landTint: { value: A.groundTint },
      tGrass: { value: T('grass') },
      tField: { value: T('ground') },
      tForest: { value: T('forestfloor') },
      tRock: { value: T('rock') },
      tSand: { value: T('gravel') },
      uDbg: LANDDBG,
      aGrass: { value: avgOf('grass') },
      aField: { value: avgOf('ground') },
      aForest: { value: avgOf('forestfloor') },
      aRock: { value: avgOf('rock') },
      aSand: { value: avgOf('gravel') },
    });
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWp; varying vec3 vWn;')
      .replace(
        '#include <worldpos_vertex>',
        '#include <worldpos_vertex>\nvWp = (modelMatrix * vec4(transformed, 1.0)).xyz; vWn = normalize(mat3(modelMatrix) * objectNormal);'
      );
    sh.fragmentShader = sh.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
      uniform vec3 landTint; uniform sampler2D tSoil, tGrass, tField, tForest, tRock, tSand; uniform float uDbg; varying vec3 vWp; varying vec3 vWn;
      uniform vec3 aGrass, aField, aForest, aRock, aSand;     // gemiddelde kleur per textuur (lineair)
      vec3 det(sampler2D t, vec3 avg, float sc) {
        // op steile taluds van opzij projecteren (anders rekt de textuur uit tot een egale vlek)
        vec3 an = abs(normalize(vWn)); vec2 pp = an.y > 0.7 ? vWp.xz : (an.x > an.z ? vWp.zy : vWp.xy);
        vec3 a = texture2D(t, pp / sc).rgb, b = texture2D(t, mat2(0.8, -0.6, 0.6, 0.8) * pp / (sc * 2.7) + 0.37).rgb;
        return clamp(mix(a, b, 0.4) / max(vec3(0.03), avg), 0.4, 1.7);
      }
      float wOf(vec3 c, vec3 a) { vec3 d = c - a; return exp(-dot(d, d) / 0.006); }`
      )
      .replace(
        '#include <color_fragment>',
        `
        vec3 srgb = vColor.rgb;                                  // terreinkleur staat als sRGB in het bestand
        vec3 base = pow(srgb, vec3(2.2));
        float wg = wOf(srgb, vec3(0.42, 0.62, 0.27)) + wOf(srgb, vec3(0.38, 0.64, 0.28)) + wOf(srgb, vec3(0.32, 0.58, 0.26)) + wOf(srgb, vec3(0.47, 0.55, 0.36)) * 0.7 + 0.02;
        float wf = wOf(srgb, vec3(0.62, 0.66, 0.33)) + wOf(srgb, vec3(0.50, 0.45, 0.32));
        float wt = wOf(srgb, vec3(0.22, 0.36, 0.16)) + wOf(srgb, vec3(0.38, 0.47, 0.24)) * 0.6;
        float wr = wOf(srgb, vec3(0.56, 0.54, 0.51)) + wOf(srgb, vec3(0.55, 0.55, 0.52));
        float ws = wOf(srgb, vec3(0.92, 0.93, 0.95));
        float wd = wOf(srgb, vec3(0.84, 0.78, 0.60));
        float ww = wOf(srgb, vec3(0.20, 0.38, 0.52)) * 1.5;      // water
        float rk = smoothstep(0.82, 0.6, vWn.y);                     // steile hellingen: rots
        wr += rk * 3.0; wg *= 1.0 - rk; wf *= 1.0 - rk; wt *= 1.0 - rk * 0.7;
        float sum = wg + wf + wt + wr + ws + wd;
        vec3 d = (wg * det(tGrass, aGrass, 2.5) + wf * det(tField, aField, 3.0) + wt * det(tForest, aForest, 3.0) + wr * det(tRock, aRock, 4.5)
                  + wd * det(tSand, aSand, 3.0) + ws * vec3(1.0)) / sum;
        // Water hoort vlak te liggen. 'Water' op een helling (WorldCover-vlek, smalle sloot op een talud) wordt gras,
        // anders schemert er blauwe ondergrond door de berm.
        float wwN = ww / (sum + ww), flatW = smoothstep(0.985, 0.996, vWn.y);
        base = mix(base, pow(vec3(0.42, 0.62, 0.27), vec3(2.2)), clamp(wwN * 1.6, 0.0, 1.0) * (1.0 - flatW));
        d = mix(d, det(tGrass, aGrass, 2.5), clamp(wwN * 1.6, 0.0, 1.0) * (1.0 - flatW));
        base = mix(base, vec3(0.25, 0.24, 0.22), clamp(rk, 0.0, 1.0) * 0.85);
        // grote vlekken: hier wat droger/geler, daar wat groener (zoals echte weides)
        float m = dot(texture2D(tGrass, vWp.xz / 157.0).rgb / max(vec3(0.03), aGrass), vec3(0.333));
        m = smoothstep(0.7, 1.3, m);
        base = mix(base, base * vec3(1.18, 1.04, 0.72), m * 0.45 * (wg + wf) / sum);
        float vegetation=clamp((wg+wt+wf)/sum,0.,1.);
        float relief=texture2D(tSoil,vWp.xz*.53).r-.5;
        base*=mix(vec3(1.),landTint,vegetation);
        base*=1.+relief*.54*(1.-smoothstep(8.,49.,distance(vWp,cameraPosition)));
        diffuseColor.rgb *= base * d;
        // water: egaal, donkerblauw-groen, zonder grastextuur
        // scherpe oever: geen blauwe waas over het gras eromheen
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.035, 0.085, 0.12) * (0.9 + 0.2 * m), smoothstep(0.5, 0.72, wwN) * flatW);
        if (uDbg > 0.5 && uDbg < 1.5) diffuseColor.rgb = vColor.rgb; else if (uDbg > 1.5 && uDbg < 2.5) diffuseColor.rgb = d * 0.5; else if (uDbg > 2.5) diffuseColor.rgb = vec3(wg, wr, ws) / sum;`
      );
  };
  if (W.europa) {
    const original = m.onBeforeCompile;
    m.onBeforeCompile = sh => {
      original(sh);
      fields(sh, A);
    };
    m.customProgramCacheKey = () => 'landEU1';
  } else m.customProgramCacheKey = () => 'land1';
  return m;
}
function groundDetail() {
  return A.grass ? A.grass.map : TEX.ground;
}
/** Waar langs de route (0 tot 1) ligt deze plek? Alleen nodig als de route door meer dan een streek gaat. */
function deelBij(x, z) {
  const R = W.route;
  if (!(W.europa?.traject?.length > 1) || !R?.x) return 0;
  let best = 0,
    d0 = Infinity;
  for (let i = 0; i < R.x.length; i += 25) {
    const d = (R.x[i] - x) ** 2 + (R.z[i] - z) ** 2;
    if (d < d0) ((d0 = d), (best = i));
  }
  return best / R.x.length;
}
const GEEN = [1, 1, 1];
/** Kleur van gras en grasland in deze streek en dit seizoen, voor een plek op de kaart. Een luchtfoto heeft zijn eigen kleur. */
function tintBij(geo) {
  if (W.stats?.ortho_tiles) return GEEN;
  const p = geo.attributes.position,
    m = p.count >> 1,
    s = streekOp(W, deelBij(p.getX(m), p.getZ(m)), p.getY(m));
  return s ? grasTint(s, season) : GEEN;
}
/** Het terrein zelf dezelfde tint geven als het gras dat erop staat. Sportvelden, akkers zonder groen en grind blijven gelijk. */
function kleurGras(geo) {
  const c = geo.attributes.color;
  if (!c || geo.userData.gras) return;
  geo.userData.gras = true;
  const tint = tintBij(geo);
  if (tint === GEEN) return;
  for (let i = 0; i < c.count; i++) {
    const r = c.getX(i),
      g = c.getY(i),
      b = c.getZ(i);
    if (g >= r && g > b * 1.1 && g - r < 0.235)
      c.setXYZ(i, Math.min(1, r * tint[0]), Math.min(1, g * tint[1]), Math.min(1, b * tint[2]));
  }
  c.needsUpdate = true;
}
let HSFIX = null;
/** Neemt de hoogtes van een tegel op in het raster, of haalt ze eruit. */
function heightGrid(geo, add) {
  const G = W.grid;
  if (!G) return;
  const tint = add ? tintBij(geo) : GEEN;
  const p = geo.attributes.position,
    c = geo.attributes.color;
  for (let i = 0; i < p.count; i++) {
    const fx = (p.getX(i) - G.x0) / G.cell,
      fz = (p.getZ(i) - G.z0) / G.cell;
    if (Math.abs(fx - Math.round(fx)) > 0.02 || Math.abs(fz - Math.round(fz)) > 0.02) continue; // bermpunten liggen niet op het raster
    const gi = Math.round(fx),
      gj = Math.round(fz);
    if (!add) {
      HG.weg(gi, gj);
      continue;
    }
    const r = c ? c.getX(i) : 0,
      g = c ? c.getY(i) : 1,
      b = c ? c.getZ(i) : 0;
    if (!HSFIX && W.hs) {
      HSFIX = new Map();
      W.hs.c.forEach((cc, n) => HSFIX.set(cc * 1e6 + W.hs.r[n], W.hs.h[n]));
    }
    const hf = HSFIX && HSFIX.get(gi * 1e6 + gj); // onder de berm: de hoogte van de berm, niet van het verlaagde raster
    const grond = hf ?? p.getY(i),
      green = g >= r && g > b * 1.1 && begroeid(gi, gj, grond);
    const [kr, kg, kb] = green && g - r < 0.235 ? tint : GEEN;
    HG.zet(gi, gj, grond, green, green && r < 0.325 && g < 0.49, r * kr, g * kg, b * kb);
  }
}
const hoek4 = [0, 0, 0, 0].map(() => new Float64Array(6));
/**
 * Hoogte van de grond, op de driehoek die je ook echt ziet. Moet gelijk blijven aan `h_at` in app3d/world.py, anders
 * zweeft het gras.
 */
export function heightAt(x, z) {
  const G = W.grid;
  if (!G) return null;
  const fx = (x - G.x0) / G.cell,
    fz = (z - G.z0) / G.cell,
    i = Math.floor(fx),
    j = Math.floor(fz),
    u = fx - i,
    v = fz - j;
  const [a, b, c, d] = hoek4;
  if (!HG.punt(i, j, a) || !HG.punt(i + 1, j, b) || !HG.punt(i, j + 1, c) || !HG.punt(i + 1, j + 1, d)) return null;
  // zelfde driehoeken als het terreinnet (diagonaal van (i+1,j) naar (i,j+1)); bilineair zweeft gras op hellingen
  const low = u + v <= 1;
  const y = low
    ? a[0] + (b[0] - a[0]) * u + (c[0] - a[0]) * v
    : d[0] + (c[0] - d[0]) * (1 - u) + (b[0] - d[0]) * (1 - v);
  return {
    y,
    green: !!(a[1] && b[1] && c[1] && d[1]),
    wood: !!(a[2] || b[2] || c[2] || d[2]),
    r: a[3] + (b[3] - a[3]) * u + (c[3] - a[3]) * v, // grondkleur (voor de voet van het gras)
    g: a[4] + (b[4] - a[4]) * u + (c[4] - a[4]) * v,
    b: a[5] + (b[5] - a[5]) * u + (c[5] - a[5]) * v,
    nx: (low ? a[0] - b[0] : c[0] - d[0]) / G.cell,
    nz: (low ? a[0] - c[0] : b[0] - d[0]) / G.cell,
  };
}
/** Maakt van een heg een rij struiken. */
function hedgesToBushes(inst) {
  // heggen als rij struiken in plaats van een groen blok: ziet er veel natuurlijker uit
  if (inst.hedge?.length) {
    inst = { ...inst, bush: [...(inst.bush || [])] };
    for (const p of inst.hedge) {
      const hedgeRandom = stripRandom(Math.round(p[0] * 12), Math.round(p[2] * 12), 516);
      const n = Math.max(1, Math.ceil(p[3] / 0.85)),
        c = Math.cos(p[4]),
        sn = Math.sin(p[4]);
      for (let k = 0; k < n; k++) {
        const t = ((k + 0.5) / n) * p[3] - p[3] / 2;
        const s = 0.95 + hedgeRandom() * 0.45;
        inst.bush.push([p[0] + c * t, p[1] - 0.05, p[2] - sn * t, s, hedgeRandom() * 6.28, 1]); // 1: haag, geen wilde struik
      }
    }
    delete inst.hedge;
  }
  return inst;
}
/** Zet alle losse dingen van een tegel neer (bomen, borden, lantaarns), gegroepeerd per model. */
function addInstances(group, inst) {
  const dummy = new THREE.Object3D(),
    tint = new THREE.Color();
  inst = hedgesToBushes(inst);
  for (const [kind, list] of Object.entries(inst)) {
    if (kind.startsWith('sign')) {
      // borden: paal + bordje (per snelheidsgetal eigen materiaal)
      const byNum = {};
      list.forEach(p => (byNum[p[4] || 0] ||= []).push(p));
      Object.entries(byNum).forEach(([num, arr]) => {
        const poles = new THREE.InstancedMesh(MODELS.signpole.geo, MODELS.signpole.mat, arr.length);
        const plates = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.75, 0.75), signMat(kind, +num), arr.length);
        arr.forEach((p, i) => {
          dummy.position.set(p[0], p[1], p[2]);
          dummy.rotation.set(0, p[3], 0);
          dummy.scale.set(1, 1, 1);
          dummy.updateMatrix();
          poles.setMatrixAt(i, dummy.matrix);
          dummy.position.y = p[1] + 2.3;
          dummy.updateMatrix();
          plates.setMatrixAt(i, dummy.matrix);
        });
        group.add(poles, plates);
      });
      continue;
    }
    // bomen: twee vormen afwisselen (rond en hoog/smal)
    let groups =
      kind === 'tree'
        ? [
            ['tree', list.filter((_, i) => i % 3 !== 2)],
            ['tree2', list.filter((_, i) => i % 3 === 2)],
          ]
        : [[kind, list]];
    if (EXT[kind]?.length) {
      // echte modellen; bij bomen ook het getekende model als extra variant
      const vs = [...EXT[kind], ...(kind === 'tree' ? [MODELS.tree] : [])];
      groups = vs.map((m, v) => [m, list.filter((_, i) => i % vs.length === v)]);
    }
    for (const [mk, lst] of groups) {
      const M = typeof mk === 'string' ? MODELS[mk] : mk;
      if (!M || !lst.length) continue;
      const isVeg = ['tree', 'tree2', 'conifer', 'bush', 'fern', 'log', 'stump'].includes(kind);
      const keep = isVeg ? Math.max(1, Math.round(1 / Q.density)) : 1; // minder bomen bij lage kwaliteit
      const arr = lst.filter((_, i) => i % keep === 0);
      let i0 = 0;
      const mats = arr.map(p => {
        dummy.position.set(p[0], p[1], p[2]);
        if (['hedge', 'fence', 'wall', 'guardrail'].includes(kind)) {
          dummy.rotation.set(0, p[4], kind === 'guardrail' && W.lario ? p[5] || 0 : 0, 'YXZ');
          dummy.scale.set(p[3], kind === 'wall' && p[5] ? p[5] : 1, 1);
        } else if (kind === 'rock') {
          dummy.rotation.set(0, p[4], 0);
          dummy.scale.set(p[3], p[3] * (M.ext ? 1 : 0.7 + (i0 = (i0 + 1) % 5) * 0.1), p[3]);
          dummy.position.y -= p[3] * (M.ext ? 0.2 : 0.35);
        } // half in de helling
        else if (isVeg) {
          dummy.rotation.set(0, p[4], 0);
          dummy.scale.setScalar(p[3]);
        } else {
          dummy.rotation.set(0, p[3], 0);
          dummy.scale.set(1, 1, 1);
        }
        dummy.updateMatrix();
        return dummy.matrix.clone();
      });
      const cols = arr.map(() =>
        tint
          .setHSL(0.24 + (Math.random() - 0.5) * 0.06, 0.45, 0.42 + (Math.random() - 0.5) * 0.14)
          .clone()
          .multiplyScalar(2.0)
      );
      for (const part of M.parts || [{ geo: M.geo, mat: M.mat, tint: ['hedge'].includes(kind) }]) {
        const im = new THREE.InstancedMesh(part.geo, part.mat, arr.length);

        mats.forEach((m, i) => {
          if (part.fixed) {
            // vast onderdeel (paal): niet mee uitrekken
            const p = arr[i];
            dummy.position.set(p[0], p[1], p[2]);
            dummy.rotation.set(0, p[4] ?? p[3], 0);
            dummy.scale.set(1, 1, 1);
            dummy.updateMatrix();
            m = dummy.matrix;
          }
          im.setMatrixAt(i, m);
          if (part.tint) im.setColorAt(i, cols[i]);
        });
        im.frustumCulled = true;
        im.computeBoundingSphere();
        im.castShadow = !!M.shadow;
        im.receiveShadow = true;
        if (!isVeg) im.layers.set(MIDDEN);
        group.add(im);
      }
    }
  }
}
/** Haalt een tegel weg en geeft het geheugen op de videokaart vrij; dat doet three.js niet vanzelf. */
function disposeTile(t, houdRaster = false) {
  scene.remove(t.group);
  (t.own || []).forEach(o => o.dispose());
  t.group.traverse(o => {
    if (!houdRaster && o.isMesh && (o.name || o.parent?.name) === 'terrain') heightGrid(o.geometry, false);
  });
  t.group.traverse(o => {
    if (o.isInstancedMesh) o.dispose();
    if (
      o.isMesh &&
      o.geometry &&
      !o.userData.shared &&
      !o.isInstancedMesh &&
      !Object.values(MODELS).some(m => m.geo === o.geometry)
    )
      o.geometry.dispose();
    afmelden(o);
  });
}
// WebGPU: three.js houdt per voorwerp een tekenboekhouding bij en ruimt die pas op als het voorwerp zelf 'dispose' meldt.
// Alleen InstancedMesh doet dat uit zichzelf. Zonder deze melding bleef elke tegel die je achter je liet in het geheugen.
function afmelden(o) {
  if (o.isMesh && !o.isInstancedMesh) o.dispatchEvent({ type: 'dispose' });
}

// ------------------------------------------------------------------ gras en bloemen rond de fietser
const GRASS_N = 7000;
// ruimtelijke index van de weg (wegindex.js): ook in haarspeldbochten, waar een ander stuk route vlakbij ligt, geen gras op
// het asfalt
let wegindex = null;
function raaktWeg(x, z, marge, d) {
  if (wegindex?.net !== W.net)
    wegindex = { net: W.net, raakt: maakWegindex(W.net.route, d => widthAt(W.net, d), W.omit) };
  return wegindex.raakt(x, z, marge, d);
}
const onRoad = (x, z, marge) => raaktWeg(x, z, marge, null);
// ligt (x,z) op een ander stuk van de route (heen-en-terug, haarspeld)? dan geen auto of bord neerzetten
const onOtherPass = (x, z, d, marge) => raaktWeg(x, z, marge, netAfstand(d));
// gras dichtbij als echte 3D-polletjes (MegaKit Grass_Common), verderop de lichte kaartjes
let grass3d = null,
  GRASS3D = null;
/** Laadt het gras voor het klassieke beeld. */
async function loadGrass3D() {
  try {
    const g = await new GLTFLoader().loadAsync(
      new URL('./packs/megakit/', import.meta.url).href + 'Grass_Common_Short.gltf'
    );
    g.scene.updateMatrixWorld(true);
    let mesh = null;
    g.scene.traverse(o => {
      if (o.isMesh && !mesh) mesh = o;
    });
    const box = new THREE.Box3().setFromObject(g.scene),
      sz = box.getSize(new THREE.Vector3()),
      c = box.getCenter(new THREE.Vector3());
    const sc = 0.55 / Math.max(sz.y, 1e-3);
    const geo = mesh.geometry.clone().applyMatrix4(
      new THREE.Matrix4()
        .makeScale(sc, sc, sc)
        .multiply(new THREE.Matrix4().makeTranslation(-c.x, -box.min.y, -c.z))
        .multiply(mesh.matrixWorld)
    );
    {
      const nr = geo.attributes.normal;
      if (nr) for (let i = 0; i < nr.count; i++) nr.setXYZ(i, 0, 1, 0);
    } // gras licht als de grond: geen zwarte achterkanten
    const mat = mesh.material.clone();
    mat.alphaTest = Math.max(mat.alphaTest, 0.4);
    mat.transparent = false;
    mat.side = THREE.DoubleSide;
    mat.vertexColors = false;
    GRASS3D = { geo, mat: plantLit(windify(mat, 0.12)) };
  } catch (e) {
    console.warn('3D-gras', e);
  }
}
// Stable samples per 12 metres. Moving the window adds a strip at the front
// without moving existing blades or changing flowers behind the rider.
function stripRandom(strip, slot, salt) {
  let x = (Math.imul(strip, 1597334677) ^ Math.imul(slot, 3812015801) ^ salt) >>> 0;
  return () => {
    x = (x + 0x6d2b79f5) | 0;
    let a = Math.imul(x ^ (x >>> 15), 1 | x);
    a ^= a + Math.imul(a ^ (a >>> 7), 61 | a);
    return ((a ^ (a >>> 14)) >>> 0) / 4294967296;
  };
}
/** Legt dat gras rond de fietser. */
function updateGrass3D(d) {
  if (!GRASS3D) return;
  const N = Math.round(1600 * (profiel.licht ? grasDeel(Q.grass, 0) : Q.grass) * (season === 'winter' ? 0.31 : 1));
  if (!grass3d) {
    grass3d = new THREE.InstancedMesh(GRASS3D.geo, GRASS3D.mat, 1600);
    grass3d.frustumCulled = false;
    grass3d.receiveShadow = true;
    scene.add(grass3d);
  }
  const dummy = new THREE.Object3D(),
    col = new THREE.Color();
  let n = 0;
  for (let tries = 0; n < N && tries < N * 3; tries++) {
    const strip = Math.floor(d / 12) - 1 + (tries % 5),
      rnd = stripRandom(strip, Math.floor(tries / 5), 1259);
    const dd = strip * 12 + rnd() * 12;
    if (dd < 0 || dd > W.length) continue;
    const p = posAt(dd),
      w = widthAt(W, dd) / 2;
    const side = rnd() < 0.5 ? -1 : 1,
      lat = side * (w + 0.5 + Math.pow(rnd(), 1.5) * 14);
    const x = p.x + Math.cos(p.h) * lat + (rnd() - 0.5) * 2,
      z = p.z + Math.sin(p.h) * lat + (rnd() - 0.5) * 2;
    const h = heightAt(x, z);
    if (!h || !h.green || onRoad(x, z, W.lario || W.europa ? 2.2 : 0.4) || onSideRoad(x, z, 0.5)) continue;
    dummy.position.set(x, h.y - 0.03, z);
    dummy.rotation.set(0, rnd() * 6.28, 0);
    dummy.scale.setScalar(W.lario || W.europa ? 0.32 + rnd() * 0.49 : 0.7 + rnd() * 0.8);
    dummy.updateMatrix();
    grass3d.setMatrixAt(n, dummy.matrix);
    grass3d.setColorAt(
      n,
      col.setHSL(0.2 + rnd() * 0.06, 0.4, 0.55 + rnd() * 0.15).multiplyScalar(W.lario || W.europa ? 0.45 : 1.2)
    );
    n++;
  }
  grass3d.count = n;
  grass3d.instanceMatrix.needsUpdate = true;
  if (grass3d.instanceColor) grass3d.instanceColor.needsUpdate = true;
}
let lawn = null,
  berm = null;
/** Werkt alles langs de weg bij rond de fietser: gras, bloemen, hek en bodem. */
function updateGrass(d) {
  if (Q.grass > 0) {
    // op een laptop een derde van de bloemen; het hek staat er altijd
    berm ||= wildeBerm(scene, m => plantLit(windify(m, 0.047)));
    berm.update(d, {
      W,
      posAt,
      widthAt,
      heightAt,
      onRoad,
      onSideRoad,
      season,
      tiles: tegelsKlaar,
      amount: Q.modern ? 1 : Q.integrated ? 0.35 : 0.7,
    });
  }
  if (berm) berm.groep.visible = Q.grass > 0;
  if (Q.modern) {
    if (Q.grass > 0) {
      lawn ||= meadow(scene);
      lawn.update(d, {
        W,
        posAt,
        widthAt,
        heightAt,
        onRoad,
        onSideRoad,
        season,
        streek: !!streekOp(W),
        tiles: tegelsKlaar,
        amount: Q.grass,
      });
    }
    if (lawn) lawn.mesh.visible = Q.grass > 0;
    if (Math.floor(d / 12) === Math.floor(grassAt / 12)) return;
    grassAt = d;
    verge ||= roadside(scene, windify, plantLit);
    verge.update(d, W, season, Q, posAt, widthAt, heightAt, onRoad, tiles, onSideRoad);
    return;
  }
  if (Math.floor(d / 12) === Math.floor(grassAt / 12)) return;
  grassAt = d;
  verge ||= roadside(scene, windify, plantLit);
  verge.update(d, W, season, Q, posAt, widthAt, heightAt, onRoad, tiles, onSideRoad);
  updateGrass3D(d);
  if (!grass) {
    grass = new THREE.InstancedMesh(MODELS.grass.geo, MODELS.grass.mat, GRASS_N);
    grass.frustumCulled = false;
    scene.add(grass);
  }
  const dummy = new THREE.Object3D(),
    col = new THREE.Color();
  let n = 0;
  // op een laptop krijgt elke strook zijn eigen aantal: dichtbij vol, verderop dunner
  const licht = profiel.licht && !Q.software,
    want = Math.round(GRASS_N * (licht ? 1 : Q.grass) * (season === 'winter' ? 0.26 : 1)),
    over = licht ? Array.from({ length: 8 }, (_, j) => Math.round((want / 8) * grasDeel(Q.grass, j - 2))) : null;
  for (let tries = 0; n < want && tries < want * 2; tries++) {
    if (over && over[tries % 8] <= 0) continue;
    const strip = Math.floor(d / 12) - 2 + (tries % 8),
      rnd = stripRandom(strip, Math.floor(tries / 8), 45631);
    const dd = strip * 12 + rnd() * 12;
    if (dd < 0 || dd > W.length) continue;
    const p = posAt(dd),
      w = widthAt(W, dd) / 2;
    const urb = (W.road.urban || [])[Math.min((W.road.urban || [0]).length - 1, Math.floor(dd / 20))] === 1;
    const side = rnd() < 0.5 ? -1 : 1,
      lat = side * (w + (urb ? 2.2 : 0.4) + Math.pow(rnd(), 1.2) * 34);
    const x = p.x + Math.cos(p.h) * lat + (rnd() - 0.5) * 3,
      z = p.z + Math.sin(p.h) * lat + (rnd() - 0.5) * 3;
    const h = heightAt(x, z);
    if (!h || !h.green) continue;
    if (onRoad(x, z, W.lario || W.europa ? (urb ? 2.45 : 1.04) : urb ? 2.0 : 0.3) || onSideRoad(x, z, 0.5)) continue;
    dummy.position.set(x, h.y, z);
    dummy.rotation.set(0, rnd() * 3.14, 0);
    const patch = 0.5 + 0.5 * Math.sin(0.31 * x + 0.17 * z) * Math.cos(0.13 * z - 0.27 * x);
    const bloom = { lente: 0.145, zomer: 0.085, herfst: 0.013, winter: 0 }[season];
    const flower = rnd() < bloom * patch * (W.lario ? 0.41 : 1);
    dummy.scale.set(1, flower ? 0.7 : 0.45 + rnd() * 0.6, 1).multiplyScalar(flower ? 0.6 : 0.6 + rnd() * 0.5);
    if (W.lario || W.europa) dummy.scale.y *= 0.67;
    dummy.updateMatrix();
    grass.setMatrixAt(n, dummy.matrix);
    if (flower) col.set(['#f4e04d', '#ffffff', '#d64b8a', '#9b6bd6'][n % 4]);
    else col.setHSL(0.2 + rnd() * 0.07, 0.4, 0.42 + rnd() * 0.12);
    if (!flower) {
      col.multiplyScalar((W.lario || W.europa?.styles ? 0.51 : 1) * (0.78 + 0.46 * patch));
      if (season === 'herfst' || season === 'winter') {
        col.r *= 1.53;
        col.g *= 0.85;
      }
    }
    grass.setColorAt(n, col);
    if (over) over[tries % 8]--;
    n++;
  }
  grass.count = n;
  grass.instanceMatrix.needsUpdate = true;
  if (grass.instanceColor) grass.instanceColor.needsUpdate = true;
}

// ------------------------------------------------------------------ minikaart: zie minimap.js
export { cycleMap };

// ------------------------------------------------------------------ fietser en camera
export function chooseRider(colors) {
  state.colors = { ...colors };
  if (scene) {
    ensureRider();
    return rider.userData.ready;
  }
}
/** Zorgt dat de renner de gekozen kleding draagt die bij het jaargetijde past. */
function ensureRider() {
  const seizoen = W ? season : seasonSetting(); // de renner kleedt zich naar het jaargetijde (renner.js)
  if (!state.colors || (rider?.userData.colors === state.colors && rider.userData.seizoen === seizoen)) return;
  removeRider(rider);
  rider = buildRider({ ...state.colors, seizoen });
  rider.userData.seizoen = seizoen;
  rider.userData.colors = state.colors;
  scene.add(rider);
  composer?.volg?.(rider);
  const nieuw = rider;
  opLaag(nieuw, NABIJ);
  rider.userData.ready
    .then(() => {
      if (Q.modern) zonrand(nieuw);
      opLaag(nieuw, NABIJ);
    })
    .catch(err => console.error('Fietser laden mislukt', err));
  if (riderShadow) return;
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d');
  const g = x.createRadialGradient(32, 32, 2, 32, 32, 32);
  g.addColorStop(0, 'rgba(0,0,0,.5)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 64, 64);
  riderShadow = new THREE.Mesh(
    new THREE.PlaneGeometry(0.8, 2),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false })
  );
  scene.add(riderShadow);
}

const shadowU = new THREE.Vector3(),
  shadowV = new THREE.Vector3();
let lastDistance = null,
  lijn = null, // zie rijlijn.js
  lijnVan = null,
  afstand = null,
  leun = null,
  kijk = null;
const tempo = new Tempo();
function loop(nu) {
  requestAnimationFrame(loop);
  if (!W || Q.suspended) return;
  if (!Q.still && !Q.photoState && !Q.voluit && !tempo.mag(nu, schermHz, Q.tempo)) return; // 30 beelden: de rest slaan we over
  Q.getekend = (Q.getekend || 0) + 1;
  const t0 = performance.now();
  eenBeeld();
  lusTijd.push(performance.now() - t0); // wat de processor per beeld kwijt is, voor de controleronde
  if (lusTijd.length > 240) lusTijd.splice(0, 120);
}
const lusTijd = [];
/**
 * Alles wat voor één beeld nodig is: fietser en camera plaatsen, tegels bijhouden, verkeer bewegen en tekenen. De
 * volgorde telt: de camera kijkt naar de fietser van dit beeld.
 */
function eenBeeld() {
  const now = performance.now(),
    dt = Math.min(0.1, (now - Q.last) / 1000);
  Q.last = now;
  if (lightMode === 'echt' && minute !== Math.floor(Date.now() / 60000)) setSun();
  adapt(dt);
  ensureRider();
  if (lijnVan !== W) {
    lijnVan = W;
    lijn = maakRijlijn(W.route, W.length, d => widthAt(W, d));
    afstand = maakAfstand();
    leun = { p: 0, v: 0 };
    kijk = { p: 0, v: 0 };
  }
  const v = state.running ? state.v || 0 : 0;
  const d = afstand(Math.min(W.length - 0.5, Math.max(0, state.d)), v, dt);
  const p = posAt(d),
    ahead = posAt(d + 15),
    hier = lijn(d); // de rijlijn: rechts van het midden, met vloeiende bochten (rijlijn.js)
  if (rider) {
    rider.position.set(hier.x, p.y + 0.04, hier.z);
    rider.rotation.order = 'YXZ';
    rider.rotation.y = -hier.h; // model kijkt langs -z
    // schuin in de bocht zoals in het echt: tan(hoek) = v² · kromming / g. Een fietser zet dat iets voor de bocht al in.
    const voor = lijn(d + v * 0.3);
    const helt = Math.max(-0.5, Math.min(0.5, -Math.atan((v * v * voor.k) / 9.81)));
    rider.rotation.z = veer(leun, helt, 5, dt);
    // hoofd en blik gaan de bocht in, vóór de fiets uit
    const blik = Math.max(-0.75, Math.min(0.75, lijn(d + 3 + v * 0.9).h - hier.h));
    veer(kijk, blik, 4, dt);
    // fiets helt mee met de helling (anders zakt het voorwiel bergop door het wegdek)
    const g0 = posAt(d - 1.2),
      g1 = posAt(d + 1.2);
    rider.rotation.x = Math.atan2(g1.y - g0.y, 2.4);
    const moving = state.running && state.v > 0.1;
    if (moving && state.cadence > 0) crank += (state.cadence / 60) * 2 * Math.PI * dt;
    if (moving) wheelRot += (state.v / 0.34) * dt;
    updateLegs(rider, crank, wheelRot, THREE.MathUtils.clamp(-hier.k * 1.05, -0.3, 0.3), kijk.p, leun.p);
    riderShadow.visible = !Q.shadows;
    riderShadow.material.opacity = Q.shadows ? 0.56 : 1;
    riderShadow.position.set(rider.position.x, p.y + 0.06, rider.position.z);
    riderShadow.rotation.set(-Math.PI / 2, 0, -hier.h);
  }
  poorten?.bij(d, v, straks);
  beweegLeven(dt, d, v, levenEnv);
  beweegSfeer(dt, d, levenEnv, lucht);
  // camera: 0 = eigen ogen (vanaf het stuur), anders zoveel meter achter de fietser, over dezelfde vloeiende lijn
  const cd = Q.cam,
    eyes = cd < 0.5,
    achter = lijn(d - cd),
    turn = Math.cos(hier.h - achter.h), // 1 = rechtdoor, -1 = haarspeld
    reach = Math.max(2, (eyes ? 12 : 4 + cd * 0.48) * Math.max(0.22, turn));
  if (rider) rider.visible = !eyes;
  let want, look;
  if (eyes) {
    const la = lijn(d + reach),
      f = lijn(d + 0.4);
    want = new THREE.Vector3(f.x, posAt(d + 0.4).y + 1.55, f.z);
    look = new THREE.Vector3(la.x, posAt(d + reach).y + 1.2, la.z);
  } else {
    // iets links van de rijlijn, dan zie je langs de fietser de weg in
    const naast = (q, m) => [q.x - Math.cos(q.h) * m, q.z - Math.sin(q.h) * m],
      la = lijn(d + reach),
      [ax, az] = naast(achter, 0.4 * achter.naast),
      [lx, lz] = naast(la, 0.5 * la.naast);
    want = new THREE.Vector3(ax, Math.max(posAt(Math.max(0, d - cd)).y, p.y) + 1.1 + cd * 0.17, az);
    look = new THREE.Vector3(lx, posAt(d + reach).y + 1.0, lz);
    // in een krappe bocht de fietser in beeld houden, en van wat hoger kijken
    const blend = THREE.MathUtils.smoothstep(turn, -0.8, 1) * 0.54;
    look.lerp(new THREE.Vector3(hier.x, p.y + 0.92, hier.z), 1 - blend);
    want.y += Math.max(0, 1 - turn) * 0.85;
    const recht = 1 - THREE.MathUtils.smoothstep(Math.hypot(look.x - want.x, look.z - want.z), 1.2, 3);
    if (recht)
      look.lerp(new THREE.Vector3(hier.x + Math.sin(hier.h) * 6, p.y + 1.15, hier.z - Math.cos(hier.h) * 6), recht);
  }
  if (!camPos || (lastDistance !== null && Math.abs(lastDistance - d) > 40)) {
    camPos = want.clone();
    camLook = look.clone();
  }
  if (vlucht) {
    vlucht.t += Math.min(dt, 0.05) * (vlucht.haast ? 5 : 1); // een hapering tijdens het laden mag geen sprong geven
    const q = baan(vlucht.t / DUUR, p, want, look, vlucht.land, vlucht.kant),
      grond = heightAt(q.x, q.z)?.y;
    camPos.set(q.x, vlucht.t < DUUR * 0.9 && grond != null ? Math.max(q.y, grond + 9) : q.y, q.z);
    camLook.set(q.kx, q.ky, q.kz);
    if (vlucht.t >= DUUR) {
      const { klaar } = vlucht;
      vlucht = null;
      klaar();
    }
  }
  lastDistance = d;
  if (!vlucht) {
    const k = 1 - Math.exp(-dt * (eyes ? 10 : 4));
    camPos.lerp(want, k);
    camLook.lerp(look, k);
  }
  camera.position.copy(camPos);
  if (Q.look) {
    // zijwaarts kijken (controleronde): kijkrichting om de camera draaien, positief = naar rechts
    const dx = camLook.x - camPos.x,
      dz = camLook.z - camPos.z,
      c = Math.cos(Q.look),
      s = Math.sin(Q.look);
    camera.lookAt(camPos.x + dx * c - dz * s, camLook.y, camPos.z + dx * s + dz * c);
  } else camera.lookAt(camLook);
  // zon (met schaduwvak) volgt de fietser, iets vooruit; wolken en lucht schuiven mee
  const sd = sun.userData.dir,
    cx = p.x + (ahead.x - p.x) * 1.5,
    cz = p.z + (ahead.z - p.z) * 1.5;
  sun.target.position.set(cx, p.y, cz);
  if (Q.shadows) {
    const spacing = (2 * sun.shadow.camera.right) / Q.shadows;
    shadowU.set(sd.z, 0, -sd.x).normalize();
    shadowV.crossVectors(sd, shadowU);
    for (const axis of [shadowU, shadowV]) {
      const v = sun.target.position.dot(axis);
      sun.target.position.addScaledVector(axis, Math.round(v / spacing) * spacing - v);
    }
  }
  sun.position.copy(sun.target.position).addScaledVector(sd, 200);
  const panoramic = fotoHemel();
  sky.visible = !panoramic;
  clouds.visible = highClouds.visible = true;
  if (larioSky) {
    larioSky.visible = panoramic;
    larioSky.position.copy(camera.position);
    larioSky.rotation.y = Math.atan2(sd.x, sd.z) - 0.975;
  }
  sky.position.set(camera.position.x, 0, camera.position.z);
  rand.groep.visible = !W.lario;
  rand.groep.position.set(camera.position.x, p.y, camera.position.z);
  clouds.position.set(camera.position.x, p.y + (W.europa ? 4200 : 1800), camera.position.z);
  highClouds.position.set(camera.position.x, clouds.position.y + 1900, camera.position.z);
  TEX.clouds.offset.set(
    0.24 + camera.position.x / 12500 + now / 1750000,
    0.41 + camera.position.z / 12500 + now / 5300000
  );
  highClouds.material.map.offset.set(
    0.7 + camera.position.x / 8000 + now / 2600000,
    0.08 + camera.position.z / 8000 - now / 6600000
  );
  if (far) far.visible = true;
  updateGrass(d);
  updateNearTrees(p.x, p.z);
  updateCover(d);
  windU.value = now / 1000;
  if (W.lario) {
    animateLario(now, sun.userData.dir);
    for (const rec of tiles.values()) detailRange(rec.group, p.x, p.z, Q.integrated ? 110 : 180);
  }
  if (W.europa)
    for (const rec of tiles.values()) europeRange(rec.group, p.x, p.z, Q.integrated ? 0.74 : Q.modern ? 1.7 : 1);
  drawMinimap(now, W, state.d, posAt);
  for (const rec of tiles.values()) updateDetails(rec, p.x, p.z, Q.integrated ? 0.81 : Q.modern ? 1.6 : 1);
  streamTiles(p.x, p.z);
  if (verteland && now - verteAt > 500) {
    verteAt = now;
    verteland.kijk(p.x, p.z, id => tiles.get(id)?.state === 'ready');
  }
  if (Q.modern && bomen) {
    // langzaam, anders zie je de zonnevlekken verspringen aan de bosrand
    bosNu += (bomen.bosBij(p.x, p.z) - bosNu) * (Q.still ? 1 : Math.min(1, dt * 0.8));
    gpu3.setBos(bosNu);
  }
  if (gpu3.active) {
    renderer.info.reset();
    gpu3.tick(now, sd, dusk.value);
  }
  if (!Q.still) drawScene(false);
}
/** Tekent de scène, met alleen de schaduwvakken die aan de beurt zijn. */
function drawScene(force) {
  // alleen tekenen wat je ziet, en alleen de schaduwvakken die aan de beurt zijn
  camera.updateMatrixWorld();
  const vakken = Q.shadows && !Q.zonderSchaduw ? vakken4?.plan(force) || [] : [];
  if (bomen) {
    bomen.kijk(camera, Q.shadows > 0);
    for (const { i, licht } of vakken) bomen.schaduw(i, licht);
  }
  const spiegelt = Q.modern && fx.spiegel.value && MATS.water && !W?.lario;
  if (spiegelt) {
    const vlakken = [];
    for (const rec of tiles.values()) if (rec.water) vlakken.push(...rec.water);
    zoekWater(vlakken, MATS.water, camera, performance.now(), force);
  }
  if (W?.lario || spiegelt) {
    reflectLake(renderer, scene, camera, Q, performance.now(), force);
    if (gpu3.active) gpu3.syncReflection();
  }
  if (composer && Q.ao) {
    try {
      composer.render();
      return;
    } catch (err) {
      console.warn('AO uitgeschakeld', err);
      Q.ao = false;
      composer = null;
      renderer.setRenderTarget(null);
    }
  }
  renderer.render(scene, camera);
}

// ------------------------------------------------------------------ automatische kwaliteit: 60 fps vasthouden
let regelaar = null;
// nieuwe naam sinds 15.5: wie op de processor wachtte, stond in de oude waarde ten onrechte vast op 55%
const SCHAAL = 'gf3d.scherpte';
// Verversing van het scherm, gemeten in het menu. Op een scherm van 50 Hz is 50 beelden per seconde het hoogst haalbare.
let schermHz = 60;
(function meetScherm(vorige, tijden) {
  requestAnimationFrame(t => {
    if (vorige && t - vorige < 100) tijden.push(t - vorige);
    if (tijden.length < 90) return meetScherm(t, tijden);
    schermHz = Math.max(30, 1000 / tijden.sort((a, b) => a - b)[30]);
  });
})(0, []);
/** Schaalt alleen het 3D-beeld binnen het nieuwe beeld (taa.js), of het hele tekenvenster? */
const binnenschaal = () => !!(composer?.modern && composer.vloeiend);
/** Hoogste beeldsnelheid: eigen keuze uit de instellingen, anders die van het profiel. null = zo snel als het scherm. */
function kiesTempo() {
  const eigen = +localStorage.getItem('gf3d.tempo');
  return eigen === 30 || eigen === 60 ? eigen : profiel.tempo;
}
/** Waar de regelaar naar streeft: 60, het scherm als dat trager is, of het gekozen tempo. */
const doelNu = () => Math.min(60, schermHz / deelVoor(schermHz, Q.tempo));
/** Stelt de automatische kwaliteit in voor deze computer: welke stappen er zijn en in welke volgorde. */
function maakRegelaar() {
  const eens = (naam, doe) => ({ naam, doe }),
    zien = (naam, doe) => ({ naam, doe, zichtbaar: true }), // pas als het lang te traag blijft
    klassiek = (naam, doe, stap = zien) => (Q.modern ? [] : [stap(naam, doe)]), // het nieuwe beeld houdt zijn schaduw altijd
    omlaag = (k, v) => () => (Q[k] = Math.min(Q[k], v)),
    doel = doelNu(),
    binnen = binnenschaal();
  let nu = 1;
  if (binnen)
    try {
      // nieuw beeld: alleen de tekenschaal beweegt mee, het venster blijft op volle scherpte (taa.js)
      nu = Math.min(1, Math.max(0.67, +localStorage.getItem(SCHAAL) || (profiel.licht ? 0.85 : 1)));
    } catch {}
  if (profiel.licht && !Q.software) {
    // Laptop: eerst wat je het minst ziet. Lukt 60 dan nog niet, dan liever 30 rustige beelden (en weer volle scherpte) dan
    // een haperende 45. Pas daarna gaat er iets af van wat dichtbij is.
    // In het nieuwe beeld blijft het venster op volle scherpte en mag het beeld daarbinnen kleiner: taa.js vult het aan.
    const top = binnen ? 1 : Q.pixelRatio,
      min = binnen ? 0.72 : 0.85 * top,
      zelf = localStorage.getItem('gf3d.tempo') === '60';
    return new Regelaar({
      doel,
      schaal: { min, max: top, nu: binnen ? Math.max(min, nu) : top },
      trappen: [
        eens('verte', () => verteland?.zetVer((Q.ver = Math.min(profiel.ver, 1000)))),
        eens('zicht', omlaag('drawDist', 460)),
        ...(Q.tempo > 30 && !zelf
          ? [
              eens('30 beelden', () => {
                Q.tempo = 30;
                regelaar.doel = doelNu();
                regelaar.processor = 0;
              }),
            ]
          : []),
        eens('scherpte', () => (regelaar.schaal.min *= 0.8)),
        zien('gras', omlaag('grass', 0.4)),
        zien('bomen', omlaag('density', 0.5)),
        ...klassiek('schaduw', () => setShadow(0)),
      ],
    });
  }
  if (binnen)
    return new Regelaar({
      doel,
      schaal: { min: 0.67, max: 1, nu },
      trappen: [
        zien('gras', omlaag('grass', 0.6)),
        eens('zicht', omlaag('drawDist', 900)),
        zien('bomen', omlaag('density', 0.7)),
        eens('zicht ver', omlaag('drawDist', 650)),
      ],
    });
  return new Regelaar({
    doel,
    schaal: { min: 0.7, max: Math.max(0.7, Q.pixelRatio), nu: Q.pixelRatio },
    trappen: [
      ...klassiek('hoekschaduw', () => (Q.ao = false), eens),
      zien('gras', omlaag('grass', 0.35)),
      eens('zicht', omlaag('drawDist', 500)),
      zien('bomen', omlaag('density', 0.35)),
      // alleen het klassieke beeld op een trage laptop, en dan de hele rit: aan en uit springen is erger dan geen schaduw
      ...klassiek('schaduw', () => setShadow(0)),
    ],
  });
}
function zetSchaal(f) {
  Q.schaal = f;
  if (binnenschaal()) return composer.setScale(f);
  Q.pixelRatio = f;
  renderer.setPixelRatio(f);
  composer?.setPixelRatio(f);
  resize();
}
/** Laat de regelaar meten en voert zijn besluit uit. Draait elk beeld. */
function adapt(dt) {
  if (Q.still) return;
  if (!regelaar) {
    regelaar = maakRegelaar();
    if (Q.auto && !Q.software) zetSchaal(regelaar.schaal.nu);
  }
  if (Q.auto && !Q.software) {
    if (regelaar.tik(dt, loading > 0)) {
      zetSchaal(regelaar.schaal.nu);
      try {
        if (composer?.vloeiend) localStorage.setItem(SCHAAL, regelaar.schaal.nu);
      } catch {}
    }
    Q.fps = regelaar.fps;
  } else {
    Q.fpsHist.push(dt);
    if (Q.fpsHist.length >= 90) {
      Q.fps = Q.fpsHist.length / Q.fpsHist.reduce((x, y) => x + y, 0);
      Q.fpsHist = [];
    }
  }
  const el = document.getElementById('fps');
  if (el)
    el.textContent =
      Q.showFps && Q.fps
        ? `${Q.fps.toFixed(0)} fps · schaal ${Math.round((Q.schaal ?? 1) * 100)}% · zicht ${Math.round(Q.drawDist)} m · gras ${Math.round(Q.grass * 100)}% · schaduw ${Q.shadows ? 'aan' : 'uit'} · randen ${composer?.vloeiend ? 'vloeiend' : 'eenvoudig'} · beeld ${Q.modern ? 'nieuw' : 'klassiek'}`
        : '';
}
/** Zet schaduw aan (met de maat van de schaduwkaart) of uit (0). */
function setShadow(n) {
  // het nieuwe beeld heeft eigen schaduwvakken (beeld.js): alleen aan of uit
  if (Q.modern && !!n === !!Q.shadows) return void (Q.shadows = n);
  Q.shadows = n;
  sun.castShadow = n > 0;
  renderer.shadowMap.enabled = n > 0;
  if (n > 0) {
    sun.shadow.map?.dispose();
    sun.shadow.map = null;
    sun.shadow.mapSize.set(n, n);
  }
  scene.traverse(o => {
    if (o.material) [].concat(o.material).forEach(m => (m.needsUpdate = true));
  });
}
export function setCamera(m) {
  Q.cam = Math.max(0, Math.min(20, +m || 0));
  return Q.cam;
}
// Peiling voor de controleronde: wat ligt er onder en vlak naast de route op afstand d? Per zijafstand de eerste
// vlakken die een straal van 1 m boven de weg naar beneden raakt, met hun hoogte t.o.v. het wegdek (dy, m).
// Zo is te zien of er gras, berm of terrein óp de weg ligt, en welk onderdeel dat is.
export function probe(d) {
  const p = posAt(d),
    a = posAt(Math.max(0, d - 2)),
    b = posAt(Math.min(W.length, d + 2));
  const L = Math.hypot(b.x - a.x, b.z - a.z) || 1,
    nx = -(b.z - a.z) / L,
    nz = (b.x - a.x) / L; // rechts van de rijrichting
  const ray = new THREE.Raycaster(),
    down = new THREE.Vector3(0, -1, 0),
    out = {};
  ray.far = 4;
  const label = o => {
    const names = [];
    for (let q = o; q && names.length < 2; q = q.parent) if (q.name) names.push(q.name);
    return names.reverse().join('/') || o.type;
  };
  // de fietser zelf (met zijn schaduwvlek) rijdt rechts van het midden en telt niet mee
  const vanRenner = o => {
    for (let q = o; q; q = q.parent) if (q === rider || q === riderShadow) return true;
    return false;
  };
  for (const off of [-2.5, -1, 0, 1, 2.5]) {
    ray.set(new THREE.Vector3(p.x + nx * off, p.y + 1, p.z + nz * off), down);
    const hits = ray
      .intersectObjects(scene.children, true)
      .filter(h => h.object.visible && !h.object.isSprite && !vanRenner(h.object));
    out[off] = hits.slice(0, 4).map(h => [label(h.object), +(h.point.y - p.y).toFixed(2)]);
  }
  const t = heightAt(p.x, p.z);
  return { weg_y: +p.y.toFixed(2), terrein_y: t ? +t.y.toFixed(2) : null, raak: out };
}
export function setLook(rad) {
  Q.look = +rad || 0;
}
/** Vaste gegevens over wereld en computer, voor het logboek. */
export function info() {
  // vaste gegevens voor het logboek van de controleronde
  return {
    far: !!W?.far,
    far_ortho: W?.far_ortho ?? null,
    built: W?.built || null,
    length: W?.length,
    region: W?.region || null,
    lario: !!W?.lario,
    europa: !!W?.europa,
    light: lightMode,
    weather: skyMode,
    cam: Q.cam,
    canvas: renderer ? [renderer.domElement.width, renderer.domElement.height] : null,
  };
}
export function toggleFps() {
  Q.showFps = !Q.showFps;
}
export function photoActive() {
  return !!Q.photoState;
}
/** Tijdelijk de hoogste kwaliteit voor een foto, en daarna terug naar wat het was. */
export function setPhotoQuality(enabled) {
  if (!(W?.lario || W?.europa) || !!Q.photoState === enabled) return;
  if (enabled && !Q.photoState) {
    Q.photoState = { auto: Q.auto, ao: Q.ao, shadows: Q.shadows, pixelRatio: Q.pixelRatio };
    Q.auto = false;
    Q.pixelRatio = 1;
    if (gpu3.active) Q.ao = true;
    setShadow(2048);
    zetSchaal(1);
  } else if (!enabled && Q.photoState) {
    const was = Q.photoState;
    delete Q.photoState;
    Q.auto = was.auto;
    Q.ao = was.ao;
    Q.pixelRatio = was.pixelRatio;
    setShadow(was.shadows);
    if (Q.auto && regelaar) zetSchaal(regelaar.schaal.nu);
  }
  renderer.setPixelRatio(Q.pixelRatio);
  resize();
}
/** Teller van echt getekende beelden. Bij 30 beelden per seconde slaat de lus elk tweede schermbeeld over. */
export const getekend = () => Q.getekend || 0;
/** Controleronde: zonder grens tekenen, anders meet je de grens in plaats van de computer. */
export function voluit(on) {
  Q.voluit = !!on;
}
/** Zet de automatische kwaliteit aan of uit. */
export function setAuto(on) {
  Q.auto = on;
  regelaar = null; // aan: opnieuw beginnen met meten
  Q.tempo = kiesTempo();
  Q.ver = undefined;
  if (profiel.ver) verteland?.zetVer(profiel.ver);
  if (!on && profiel.licht) {
    // de laptopstand houdt zijn eigen waarden; alleen het automatisch bijsturen stopt
    zetSchaal(binnenschaal() ? 1 : Q.grens);
    for (const k of ['drawDist', 'grass', 'density']) Q[k] = profiel[k];
    setShadow(profiel.shadows);
  } else if (!on) {
    zetSchaal(1);
    Q.drawDist = Q.modern ? 1200 : 1100;
    Q.density = 1;
    Q.grass = 1;
    setShadow(2048);
  }
}
/** Meetwaarden van dit moment, voor de debugbalk en de controleronde. */
export function stats() {
  return {
    season,
    skyMode,
    verge: verge?.stats(),
    captures,
    ao: !!Q.ao,
    elevation: sun?.userData.elevation,
    at: lastDistance,
    backend: Q.backend,
    beeld: Q.modern ? 'nieuw' : 'klassiek',
    leven: levenStats(),
    sfeer: sfeerStand(),
    bomen: bomen?.stand(),
    grasplukken: lawn?.stand(),
    berm: berm?.stand(),
    gpu: Q.gpu,
    pending: loading,
    ready: Array.from(tiles.values()).filter(r => r.state === 'ready').length,
    mislukt: Array.from(tiles.values()).filter(r => r.state === 'error').length,
    profiel: profiel.naam,
    hardware: Q.hardware,
    tempo: Q.tempo,
    doel: doelNu(),
    getekend: Q.getekend,
    fps: Q.fps,
    drawDist: Q.drawDist,
    pixelRatio: Q.pixelRatio,
    schaal: Q.schaal ?? 1,
    cpu: lusTijd.length ? lusTijd.slice(-90).reduce((a, b) => a + b, 0) / Math.min(90, lusTijd.length) : null,
    botsingen: levenBotsingen(),
    stappen: regelaar?.gedaan,
    shadows: Q.shadows,
    grass: grass?.count,
    tiles: tiles.size,
    verte: verteland?.stand(),
    calls: renderer?.info.render.drawCalls ?? renderer?.info.render.calls,
    tris: renderer?.info.render.triangles,
  };
}
// Meting: teken één beeld en tel per stap (hoofdbeeld, elk schaduwvak, spiegeling) de tekenopdrachten en driehoeken,
// met de grootste verbruikers erbij. Ook te gebruiken in de console: (await import('/static3d/world3d.js')).meting()
export async function meting(top = 6, aantal = 16) {
  if (!gpu3.active) return beelden(aantal); // WebGL telt niet per voorwerp
  const stap = {},
    info = renderer.info,
    oud = info.update;
  const soort = o => {
    const n = [];
    for (let q = o; q && q !== scene; q = q.parent) if (q.name) n.push(q.name.replace(/^tegel .*/, 'tegel'));
    return (
      n.slice(0, 2).reverse().join('/') || (o.isInstancedMesh ? 'los:instances' : 'los:' + (o.material?.type || o.type))
    );
  };
  info.update = function (o, count, n) {
    const doel = renderer.getRenderTarget?.(),
      cam = scene.name.startsWith('Shadow') ? scene.name : null;
    const naam = cam
      ? 'schaduw ' + cam.replace(/\D+/g, '')
      : o.isQuadMesh || !o.parent
        ? 'nabewerking'
        : doel
          ? 'beeld'
          : 'beeld';
    const r = (stap[naam] ||= { calls: 0, tris: 0, wat: {} });
    const t = ((o.isLine || o.isPoints ? 0 : count) / 3) * (o.isInstancedMesh ? o.count : n || 1);
    r.calls++;
    r.tris += t;
    const w = (r.wat[soort(o)] ||= [0, 0]);
    w[0]++;
    w[1] += t;
    return oud.apply(this, arguments);
  };
  try {
    drawScene(true);
  } finally {
    info.update = oud;
  }
  // rekentijd van de processor per beeld: tekenopdrachten klaarzetten (gewone beelden, dus met gespreide schaduwen)
  let cpu = 0,
    calls = 0,
    tris = 0;
  info.update = function (o, count, n) {
    calls++;
    tris += ((o.isLine || o.isPoints ? 0 : count) / 3) * (o.isInstancedMesh ? o.count : n || 1);
    return oud.apply(this, arguments);
  };
  try {
    for (let i = 0; i < aantal; i++) {
      await new Promise(requestAnimationFrame); // een pass tekent hooguit één keer per beeld
      const t0 = performance.now();
      drawScene(false);
      cpu += (performance.now() - t0) / aantal;
    }
  } finally {
    info.update = oud;
  }
  for (const r of Object.values(stap)) {
    r.tris = Math.round(r.tris / 1000);
    r.wat = Object.entries(r.wat)
      .sort((x, y) => y[1][1] - x[1][1])
      .slice(0, top)
      .map(([k, v]) => `${k} ${v[0]}x ${Math.round(v[1] / 1000)}k`);
  }
  const gezien = new Map();
  scene.traverse(o => {
    for (const m of [].concat(o.material || []))
      for (const t of texturenVan(m))
        if (!gezien.has(t.source)) {
          const i = t.image || {},
            mb = ((i.width || 0) * (i.height || 0) * 4 * (t.generateMipmaps ? 1.33 : 1)) / 1e6;
          gezien.set(t.source, [
            mb,
            `${i.width}x${i.height} ${t.name || i.src?.split('/').slice(-2).join('/') || i.constructor?.name} (${soort(o)})`,
          ]);
        }
  });
  const tex = [...gezien.values()].sort((x, y) => y[0] - x[0]);
  return {
    stap, // één beeld met alle schaduwkaarten tegelijk; tijdens het fietsen worden ze gespreid bijgewerkt
    gewoon: { calls: Math.round(calls / (aantal || 1)), tris: Math.round(tris / (aantal || 1) / 1000) }, // zo is het tijdens het fietsen
    cpu: +cpu.toFixed(1),
    geheugen: { ...info.memory },
    texturen: {
      mb: Math.round(tex.reduce((q, t) => q + t[0], 0)),
      top: tex.slice(0, top * 8).map(t => t[0].toFixed(1) + ' MB ' + t[1]),
    },
  };
}
/**
 * Wat kost elk onderdeel op deze computer? Voor de controleronde: hetzelfde beeld, steeds zonder één onderdeel (kosten.js).
 * Alleen met WebGPU, want daar is te zien wanneer de videokaart klaar is.
 */
export async function kosten(n, achterstevoren = false) {
  const rij = renderer?.backend?.device?.queue;
  if (!gpu3.active || !rij || !W) return null;
  const f = Q.schaal ?? 1,
    was = Q.suspended,
    planten = new Set([...tiles.values()].flatMap(r => (r.group?.userData.veg || []).flatMap(e => e.ims))),
    weg = test => () => {
      const uit = [];
      scene.traverse(o => o.visible && o !== scene && test(o) && uit.push(o));
      for (const o of uit) o.visible = false;
      return () => uit.forEach(o => (o.visible = true));
    };
  const delen = [
    [
      'schaduwkaarten bijwerken',
      () => {
        const auto = sun.shadow.autoUpdate;
        Q.zonderSchaduw = true;
        sun.shadow.autoUpdate = false;
        return () => ((Q.zonderSchaduw = false), (sun.shadow.autoUpdate = auto));
      },
    ],
    ...(composer?.zonderHoek
      ? [['omgevingsschaduw berekenen', () => (composer.zonderHoek(true), () => composer.zonderHoek(false))]]
      : []),
    ['30% minder scherp', () => (zetSchaal(f * 0.7), () => zetSchaal(f))],
    ['gras en berm', weg(o => [lawn?.mesh, berm?.groep, grass, grass3d].includes(o))],
    ['bomen en struiken', weg(o => o.name === 'boom dichtbij' || planten.has(o))],
    ['gebouwen', weg(o => /^(b_|walls$|roofs$|puien)/.test(o.name))],
    ['verte', weg(o => o.name === 'Verre aankleding' || o.name === 'verre-bergen')],
    [
      'alles behalve lucht en nabewerking',
      weg(o => o.parent === scene && !o.isLight && ![sky, clouds, highClouds].includes(o)),
    ],
  ];
  Q.suspended = true; // de gewone lus wacht
  try {
    return await meetKosten(
      async () => {
        await new Promise(requestAnimationFrame);
        const t0 = performance.now();
        drawScene(false);
        await rij.onSubmittedWorkDone();
        return performance.now() - t0;
      },
      delen,
      n,
      achterstevoren
    );
  } finally {
    Q.suspended = was;
  }
}
// test: teken n gewone beelden achter elkaar en geef het gemiddelde aantal tekenopdrachten en driehoeken per beeld
export async function beelden(n) {
  const info = renderer.info,
    oud = info.update;
  let calls = 0,
    tris = 0;
  if (gpu3.active)
    info.update = function (o, count, k) {
      calls++;
      tris += (count / 3) * (o.isInstancedMesh ? o.count : k || 1);
      return oud.apply(this, arguments);
    };
  for (let i = 0; i < n; i++) {
    await new Promise(requestAnimationFrame);
    drawScene(false);
    if (!gpu3.active) ((calls += info.render.calls), (tris += info.render.triangles));
  }
  info.update = oud;
  return { calls: Math.round(calls / n), tris: Math.round(tris / n) };
}
// alle texturen van een materiaal, ook die in shaderknopen (WebGPU) zitten
function texturenVan(m) {
  const uit = new Set();
  for (const v of Object.values(m)) {
    if (v?.isTexture) uit.add(v);
    else if (v?.isNode) v.traverse(n => n.isTextureNode && n.value?.isTexture && uit.add(n.value));
  }
  return uit;
}
// test: de lus laat de wereld doorlopen maar tekent niet; alleen snapshot() tekent (rekenen zonder videokaart is traag)
export function still(on) {
  Q.still = on;
}
// test: vaste tekenschaal, zonder automatische regeling
export function schaalProef(f) {
  Q.auto = false;
  zetSchaal(f);
}
/** Voor het afstellen van licht en kleur vanuit de browserconsole. */
export const knoppen = () => ({
  camera,
  regelaar: (regelaar ||= maakRegelaar()),
  beeld: composer?.uniforms,
  sun,
  hemi,
  scene,
  renderer,
  lucht: sky.material.uniforms,
});
export function snapshot() {
  // vloeiende randen hebben een paar beelden nodig; een losse foto tekent er daarom acht achter elkaar
  const n = composer?.vloeiend && Q.ao ? (Q.still ? 8 : 4) : 1;
  for (let i = 0; i < n; i++) {
    if (i) renderer._nodes?.nodeFrame?.update(); // three tekent elke stap hooguit één keer per beeldnummer
    drawScene(i === 0);
  }
  return renderer.domElement.toDataURL('image/jpeg', W?.lario || W?.europa ? 0.955 : 0.88);
}
export function debugHide(key) {
  // test: instanced meshes met dit aantal driehoeken verbergen
  scene.traverse(o => {
    if (o.isInstancedMesh) {
      const g = o.geometry,
        t = Math.round((g.index ? g.index.count : g.attributes.position.count) / 3);
      if (String(t) === String(key)) o.visible = false;
    }
  });
}
/** Telt driehoeken per soort object, om te vinden wat zwaar is. */
export function debugTris() {
  const out = {};
  scene.traverse(o => {
    if (!o.isMesh || !o.visible) return;
    const g = o.geometry,
      t = (g.index ? g.index.count : g.attributes.position.count) / 3;
    const n = o.isInstancedMesh ? o.count : 1;
    const key = (o.isInstancedMesh ? 'inst:' : '') + (o.material?.type || '?') + ':' + Math.round(t);
    out[key] = (out[key] || 0) + t * n;
  });
  return Object.entries(out)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 15)
    .map(([k, v]) => k + ' = ' + Math.round(v / 1000) + 'k');
}
/** Schuiven van de effecten (effecten.js), voor vergelijkingsfoto's: effecten().bundels.value = 0 zet er een uit. */
export const effecten = () => ({ ...fx, toon, gloed: composer?.uniforms?.gloed });
export function setAO(on) {
  Q.ao = !!on && !!composer;
  return Q.ao;
}
