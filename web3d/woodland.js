// Bomen uit web3d/packs/woodland: soortkeuze per plek (biome.js), dichtbij 3D-takken, verderop kruisvlakken.
import { mixFor, streekOp, strekenVan, bloeit } from './biome.js';
import * as T from 'three';
import { groeikracht } from './karakter.js';
import { modern } from './gpu.js';
import { tree, SPECIES } from './bomen.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const pack = new URL('./packs/woodland/', import.meta.url),
  loader = new GLTFLoader();
const trees = new Map(),
  loads = new Map();
let library;
const names = [
  'oak',
  'beech',
  'poplar',
  'birch',
  'apple',
  'olive',
  'spruce',
  'fir',
  'pine',
  'cypress',
  'plane',
  'hazel',
  'lork',
  'steeneik',
  'parasolden',
  'canarischeden',
  'palm',
  'citrus',
  'amandel',
];
// Zonder WebGPU zijn er alleen de bomen uit packs/woodland: dan de soort die er het meest op lijkt.
const LIJKT_OP = {
  lork: 'fir',
  steeneik: 'olive',
  parasolden: 'pine',
  canarischeden: 'pine',
  palm: 'cypress',
  citrus: 'apple',
  amandel: 'apple',
};
const soortNu = k => (modern ? k : LIJKT_OP[k] || k);
// bomen die de bouwdoos bij naam kent, getekend zoals de andere: [soort, maat]. Knotwilg, leilinde en treurwilg
// bestaan alleen in het nieuwe beeld (bomen.js).
const BIJ_NAAM = {
  bd_knotwilg: ['knotwilg', 1],
  bd_knotpopulier: ['knotwilg', 1.3],
  bd_leilinde: ['leilinde', 1],
  bd_treurwilg: ['treurwilg', 0.85],
  bd_els: ['birch', 0.85],
  bd_kastanje: ['beech', 0.8],
  bd_walnoot: ['oak', 0.75],
  bd_sierkers: ['apple', 1],
  bd_peer: ['apple', 0.85],
  bd_pruim: ['apple', 0.7],
};
/** Struik van de streek (streken.js): hazelaar als bouwplan, met eigen maat, blad en bloei. Geeft de soortnaam. */
// Deze bloeien wel, maar dat zie je vanaf de fiets niet: katjes en stuifmeel
const ONOPVALLEND = ['hazelaar', 'jeneverbes', 'duindoorn', 'mastiekboom', 'blauwe bosbes'];
/** Maakt van een regel uit de streekgegevens een struiksoort. */
function struik([naam, , , , laag, hoog, blad, bloei, maanden], seizoen) {
  const k = 'struik ' + naam;
  if (!SPECIES[k]) {
    const hsl = new T.Color('#' + blad).getHSL({}, T.SRGBColorSpace),
      h = Math.min(2.5, (laag * 1.4 + hoog) / 2.4),
      fijn = h < 1.7; // heide, brem, rozemarijn: smal blad
    SPECIES[k] = {
      ...SPECIES.hazel,
      h,
      w: Math.min(h * 1.15 + 0.3, 2.9),
      n: h < 0.7 ? 24 : 58,
      leaf: fijn ? 'slim' : 'oval',
      size: fijn ? 0.26 : 0.34,
      green: [hsl.h * 360, hsl.s, Math.min(0.36, hsl.l * 0.85)],
      ever: fijn,
      bloei: ['#' + bloei],
      maanden,
    };
  }
  // met en zonder bloei zijn twee soorten: bomen.js bewaart één uitvoering per naam
  if (bloeit(maanden, seizoen) < 0.5 || ONOPVALLEND.includes(naam)) return k;
  SPECIES[k + ' bloei'] ||= { ...SPECIES[k], bloeit: true };
  return k + ' bloei';
}
export const isTree = k => names.includes(k);
const colors = {
  zomer: [1, 1, 1],
  lente: [1.24, 1.28, 0.97],
  herfst: [2.68, 0.74, 0.38],
  winter: [1, 1, 1],
};
const up = new T.Vector3(0, 1, 0),
  temp = new T.Object3D();
/** Twee gekruiste platen. stam = deel van de hoogte zonder kroon: dat stuk is een eigen vak, zodat de herfstkleur van het blad
 * niet ook de stam kleurt (zie bast). */
function distant(h, w, stam) {
  const pos = [],
    uv = [],
    idx = [],
    normal = [],
    col = [];
  for (const a of [0, Math.PI / 2])
    for (const [y0, y1] of stam > 0.02
      ? [
          [0, stam],
          [stam, 1],
        ]
      : [[0, 1]]) {
      const i = pos.length / 3,
        dx = (w * Math.cos(a)) / 2,
        dz = (w * Math.sin(a)) / 2,
        Y = q => (q ? h * q : -0.04),
        V = q => 0.993 - 0.99 * q;
      pos.push(-dx, Y(y0), -dz, dx, Y(y0), dz, dx, Y(y1), dz, -dx, Y(y1), -dz);
      uv.push(0.501, V(y0), 0.874, V(y0), 0.874, V(y1), 0.501, V(y1));
      for (let j = 0; j < 4; j++) {
        normal.push(0, 1, 0);
        col.push(1, 1, 1);
      }
      idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
    }
  const geo = new T.BufferGeometry();
  for (const [key, data, size] of [
    ['position', pos, 3],
    ['normal', normal, 3],
    ['color', col, 3],
    ['uv', uv, 2],
  ])
    geo.setAttribute(key, new T.Float32BufferAttribute(data, size));
  geo.setIndex(idx);
  geo.userData.stam = stam > 0.02;
  return geo;
}
/** De seizoenskleur van het materiaal geldt voor de hele boom. Deel hem weg bij stam en takken, anders zijn die in de herfst oranje. */
function bast(entry, tint) {
  if (entry.tint === tint.join()) return;
  entry.tint = tint.join();
  const delen = entry.variants.map(v => v.parts[0].geo);
  if (entry.geo.userData.stam) delen.push(entry.geo);
  for (const geo of delen) {
    const oud = geo.attributes.color,
      uv = geo.attributes.uv,
      n = oud.count;
    if (!geo.userData.kleur) {
      geo.userData.kleur = Float32Array.from({ length: n * 3 }, (_, i) => oud.getComponent((i / 3) | 0, i % 3));
      geo.setAttribute('color', new T.Float32BufferAttribute(n * 3, 3));
    }
    const basis = geo.userData.kleur,
      nu = geo.attributes.color;
    for (let i = 0; i < n; i++) {
      // hout zit in de atlas op u 0,38 tot 0,5; bij de verre platen zijn de eerste vier punten van elke plaat de stam
      const hout = geo === entry.geo ? i % 8 < 4 : uv.getX(i) > 0.376;
      for (let k = 0; k < 3; k++) nu.setComponent(i, k, basis[3 * i + k] / (hout ? tint[k] : 1));
    }
    nu.needsUpdate = true;
  }
}
/** Laadt of maakt de boomsoorten die in deze wereld voorkomen. */
export async function prepareWoodland(w, season, plantLit, windify, renderer) {
  library ||= await (await fetch(new URL('catalog.json', pack))).json();
  const eigen = w.karakter?.flora ? strekenVan(w).flatMap(s => s.boom.map(b => b[2])) : null,
    active = new Set(
      [...(eigen || [...mixFor(w).flat(), ...mixFor(w, 2000).flat(), ...mixFor(w, -2000).flat()]), 'pine', 'hazel'].map(
        soortNu
      )
    );
  for (const [d] of w.europa?.traject || []) for (const k of mixFor(w, 0, d).flat()) active.add(soortNu(k));
  if (modern) for (const s of strekenVan(w)) for (const p of s.struik) active.add(struik(p, season));
  for (const tile of w.tiles)
    for (const k of Object.keys(tile.n || {}))
      if (k.startsWith('eu_') && isTree(k.slice(3))) active.add(k.slice(3));
      else if (BIJ_NAAM[k] && (modern || library[BIJ_NAAM[k][0]])) active.add(BIJ_NAAM[k][0]);
  if (modern) {
    // nieuw beeld: bomen groeien in de speler (bomen.js); steeds even ademhalen zodat het laadscherm blijft lopen
    for (const name of active) {
      const made = tree(name, season, renderer);
      if (made) trees.set(name, made);
      await new Promise(done => setTimeout(done));
    }
    trees.set('meidoorn', tree('meidoorn', season, renderer));
    return;
  }
  await Promise.all(
    [...active].map(async name => {
      if (!loads.has(name)) {
        const spec = library[name];
        const job = loader.loadAsync(new URL(spec.file, pack).href).then(({ scene }) => {
          const map = scene.children[0].material.map;
          const raw = new T.MeshLambertMaterial({
            map,
            vertexColors: true,
            side: T.DoubleSide,
            alphaTest: 0.285,
          });
          const mat = plantLit(windify(raw, 0.009));
          const variants = scene.children.map(m => ({
            parts: [{ geo: m.geometry, mat }],
          }));
          trees.set(name, { variants, mat, summer: map, geo: distant(spec.height, spec.width, spec.stam || 0) });
        });
        loads.set(name, job);
      }
      await loads.get(name);
      const entry = trees.get(name),
        { mat } = entry;
      if (season === 'winter' && !library[name].evergreen) {
        if (!entry.winter) {
          entry.winter = await new T.TextureLoader().loadAsync(new URL(name + '-winter.png', pack));
          entry.winter.flipY = false;
          entry.winter.colorSpace = T.SRGBColorSpace;
        }
        mat.map = entry.winter;
        mat.alphaTest = 0.225;
      } else {
        mat.map = entry.summer;
        mat.alphaTest = 0.285;
      }
      mat.needsUpdate = true;
      mat.color.fromArray(library[name].evergreen ? [1, 1, 1] : colors[season]);
      if (season === 'herfst' && !library[name].evergreen) {
        if (name === 'birch' || name === 'poplar') mat.color.setRGB(2.66, 1.32, 0.42);
        if (name === 'beech') mat.color.setRGB(2.31, 0.45, 0.26);
      }
      bast(entry, mat.color.toArray());
    })
  );
}
// Deterministic species mosaics. Rows with an explicit species always take precedence.
function noise(x, z) {
  const n = Math.sin(23.217 * x + 11.381 * z) * 13413.714;
  return n - Math.floor(n);
}
function kiesStruik(s, q, seizoen) {
  let som = 0;
  for (const p of s?.struik || []) if (q * 100 < (som += p[1])) return struik(p, seizoen);
  return null;
}
/** Een platte boom voor in de verte: dezelfde soorten als dichtbij, per stuk land van 700 m twee of drie door elkaar. */
export function verreBoom(w, naald, x, z, deel = 0, y = 0) {
  const pool = mixFor(w, y, deel)[naald ? 1 : 0],
    n = noise(Math.floor(x / 700), Math.floor(z / 700)) + (noise(z, x) < 0.35 ? 0.37 : 0);
  return trees.get(soortNu(pool[Math.floor((n % 1) * pool.length)])) || trees.get(soortNu(pool[0]));
}
/** Zet de bomen van een tegel in de wereld, met de soorten die bij de streek passen. */
export function grow(group, inst, w, density, deel = 0, seizoen = 'zomer') {
  const batches = new Map();
  for (const [k, [soort, maat]] of Object.entries(BIJ_NAAM)) {
    const profiel = trees.get(soort); // geen eigen soort in deze weergave: dan tekent bouwdoos/plaatsen.js de boom
    if (!inst[k] || !profiel) continue;
    if (!batches.has(profiel)) batches.set(profiel, []);
    batches.get(profiel).push(...inst[k].map(([x, y, z, s, a]) => [x, y, z, s * maat, a]));
    delete inst[k];
  }
  for (const k of Object.keys(inst)) {
    const species = k.startsWith('eu_') ? k.slice(3) : null;
    if (!['tree', 'conifer', 'bush'].includes(k) && !isTree(species)) continue;

    for (const row of inst[k]) {
      const [x, y, z] = row;
      // naar de boomgrens toe worden bomen ijler en krom; erboven staan ze niet meer
      const kracht = groeikracht(w.karakter, (w.origin?.ele ?? 0) + y - (k === 'bush' ? 280 : 0), noise(x * 1.7, z));
      if (kracht <= 0 || (k !== 'bush' && kracht < 0.75 && noise(z * 2.1, x) > kracht + 0.25)) continue;
      const pool = mixFor(w, y, deel)[k === 'conifer' ? 1 : 0].map(soortNu);
      if (!species && noise(z, x) > Math.max(0.38, density)) continue;
      const n = (noise(Math.floor(x / 36), Math.floor(z / 36)) + 0.29 * noise(z, x)) % 1;
      let name = species || (k === 'bush' ? 'hazel' : pool[Math.floor(n * pool.length)]);
      // hier en daar een meidoorn in bloei tussen de gewone bomen (nieuw beeld)
      if (modern && k === 'tree' && noise(x * 0.37, z * 0.53) < 0.08) name = 'meidoorn';
      // Wilde struiken komen uit de streek. De lage in tuinen en hagen blijven zoals ze zijn.
      if (modern && k === 'bush' && row[3] >= 0.6 && !row[5]) {
        const soort = kiesStruik(streekOp(w, deel, y), noise(Math.floor(x / 23), Math.floor(z / 23)), seizoen);
        if (trees.has(soort)) name = soort;
      }
      const profile = trees.get(name) || trees.get(pool[0]);
      if (!batches.has(profile)) batches.set(profile, []);
      batches.get(profile).push(kracht < 1 ? [x, y, z, row[3] * kracht, ...row.slice(4)] : row);
    }
    delete inst[k];
  }
  for (const [{ geo, mat, variants, mids, laag, small }, arr] of batches) {
    const im = new T.InstancedMesh(geo, mat, arr.length);
    const mats = arr.map(([x, y, z, s, a], i) => {
      temp.position.set(x, y, z);
      temp.quaternion.setFromAxisAngle(up, a);
      const width = s * (0.76 + noise(x, z) * 0.33);
      temp.scale.set(width, s, width);
      temp.updateMatrix();
      im.setMatrixAt(i, temp.matrix);
      return temp.matrix.clone();
    });
    im.computeBoundingSphere();
    im.receiveShadow = true;
    im.castShadow = modern;
    group.add(im);
    (group.userData.veg ||= []).push({ arr, mats, ims: [im], variants, mids, laag, small, hidden: new Set() });
  }
}
