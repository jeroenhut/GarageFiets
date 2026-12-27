// Eén bundel voor alles wat beweegt (15.5): mensen, fietsers, honden, auto's en treinen in drie tekenopdrachten in plaats
// van zeventig. Drijft op BatchedMesh: elk deel (been, wiel, carrosserie) is een vorm met een eigen plek en zichtbaarheid;
// wat buiten beeld is, ook buiten het beeld van een schaduwkaart, wordt per stuk overgeslagen.
// Eerst alles aanmelden met plek(), dan maak(). Voertuigen: kleur, ruwheid en metaal zitten in de punten (tools/voertuigen).
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MIDDEN } from './lagen.js';
import { afwerking } from './afwerking.js';

/** Zelfde soort punten voor alle vormen: losse Float32-lijsten met index. deel: 'lak' of 'rest' kiest vlakken op de lakvlag. */
function gelijk(geo, metUv, deel) {
  const kern = { position: 3, normal: 3, color: 3, ...(metUv ? { uv: 2 } : {}) },
    uit = new T.BufferGeometry(),
    n = geo.attributes.position.count;
  let ix = geo.index ? Array.from(geo.index.array) : Array.from({ length: n }, (_, i) => i);
  const c = geo.attributes.color;
  if (deel) ix = ix.filter((v, k) => c.getW(ix[k - (k % 3)]) > 0.5 === (deel === 'lak'));
  const nieuw = new Map();
  const index = ix.map(v => {
    if (!nieuw.has(v)) nieuw.set(v, nieuw.size);
    return nieuw.get(v);
  });
  for (const [k, maat] of Object.entries(kern)) {
    const a = geo.attributes[k],
      f = new Float32Array(nieuw.size * maat).fill(k === 'color' ? 1 : 0);
    if (a) for (const [v, i] of nieuw) for (let q = 0; q < maat; q++) f[i * maat + q] = a.getComponent(v, q);
    uit.setAttribute(k, new T.BufferAttribute(f, maat));
  }
  uit.setIndex(new T.BufferAttribute(Uint32Array.from(index), 1));
  uit.computeBoundingSphere();
  return uit;
}

const klaar = new WeakMap();
/** Vorm van een figuur, één keer omgezet. */
export function vorm(geo) {
  if (!klaar.has(geo)) klaar.set(geo, gelijk(geo, false));
  return klaar.get(geo);
}

let glansPlaat = null;
/** Opzoekplaat: u = ruwheid, v = metaal. Zo kan één materiaal lak, glas, rubber en chroom tegelijk zijn. */
function glans() {
  if (glansPlaat) return glansPlaat;
  const n = 32,
    d = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) d.set([255, ((x + 0.5) / n) * 255, ((y + 0.5) / n) * 255, 255], (y * n + x) * 4);
  glansPlaat = new T.DataTexture(d, n, n);
  glansPlaat.magFilter = glansPlaat.minFilter = T.LinearFilter;
  glansPlaat.needsUpdate = true;
  return glansPlaat;
}
const stof = {
  figuur: () => new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide }),
  lak: () => afwerking.lak(new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.3, metalness: 0.12 })),
  rest: () =>
    new T.MeshStandardMaterial({
      vertexColors: true,
      roughness: 1,
      metalness: 1,
      roughnessMap: glans(),
      metalnessMap: glans(),
    }),
};

/**
 * Bundelt veel kleine bewegende dingen tot een paar tekenopdrachten. Eerst meldt iedereen zijn plekken aan (`plek`),
 * daarna maakt `maak` er één model per laag van.
 */
export class Bundel {
  constructor(groep) {
    this.groep = groep;
    this.wacht = { figuur: [], lak: [], rest: [] }; // aangemeld, nog niet gemaakt
    this.mesh = {};
  }
  /** Meldt n plekken aan voor een vorm. ver: grovere vorm voor in de verte. -> { zet, weg, kleur, ver } per plek */
  plek(laag, geo, n, ver = null) {
    const p = { laag, geo, ver, n, id: null, aan: new Uint8Array(n), grof: new Uint8Array(n), mesh: null };
    this.wacht[laag].push(p);
    return p;
  }
  /** Maakt van alles wat is aangemeld één BatchedMesh per laag. Elke plek begint onzichtbaar. */
  maak() {
    for (const [laag, rij] of Object.entries(this.wacht)) {
      if (!rij.length) continue;
      const vormen = new Map();
      for (const p of rij) for (const g of [p.geo, p.ver]) if (g) vormen.set(g, null);
      let punten = 0,
        hoeken = 0;
      for (const g of vormen.keys()) {
        punten += g.attributes.position.count;
        hoeken += g.index.count;
      }
      const m = new T.BatchedMesh(
        rij.reduce((s, p) => s + p.n, 0),
        punten,
        hoeken,
        stof[laag]()
      );
      m.name = 'bundel-' + laag;
      m.frustumCulled = false;
      m.sortObjects = false;
      m.castShadow = m.receiveShadow = true;
      m.layers.set(MIDDEN);
      for (const g of vormen.keys()) vormen.set(g, m.addGeometry(g));
      for (const p of rij) {
        p.mesh = m;
        p.vorm = [vormen.get(p.geo), p.ver ? vormen.get(p.ver) : null];
        p.id = Array.from({ length: p.n }, () => {
          const id = m.addInstance(p.vorm[0]);
          m.setVisibleAt(id, false);
          return id;
        });
      }
      this.mesh[laag] = m;
      this.groep.add(m);
    }
    this.wacht = { figuur: [], lak: [], rest: [] };
    return this;
  }
  weg() {
    for (const m of Object.values(this.mesh)) {
      m.removeFromParent();
      m.material.dispose();
      m.dispose();
    }
    this.mesh = {};
  }
}
/** Zet ding `i` op zijn plek en maakt het zichtbaar. `ver` = teken de grovere vorm. */
export function zet(p, i, matrix, ver = false) {
  const id = p.id[i];
  p.mesh.setMatrixAt(id, matrix);
  if (!p.aan[i]) {
    p.aan[i] = 1;
    p.mesh.setVisibleAt(id, true);
  }
  if (p.vorm[1] !== null && !!p.grof[i] !== ver) {
    p.grof[i] = ver ? 1 : 0;
    p.mesh.setGeometryIdAt(id, p.vorm[ver ? 1 : 0]);
  }
}
export function verberg(p, i) {
  if (!p.aan[i]) return;
  p.aan[i] = 0;
  p.mesh.setVisibleAt(p.id[i], false);
}
export const kleur = (p, i, c) => p.mesh.setColorAt(p.id[i], c);

// ------------------------------------------------------------------ voertuigen
let voertuigen = null;
/** { naam: { soort: 'voertuig', L, B, H, r, wielen: [[x, y, z]], vlakken: [{ laag, geo, ver }], wiel } } */
export function laadVoertuigen() {
  return (voertuigen ??= (async () => {
    const base = new URL('./packs/leven/', import.meta.url),
      [info, glb] = await Promise.all([
        fetch(new URL('voertuigen.json', base)).then(r => r.json()),
        new GLTFLoader().loadAsync(new URL('voertuigen.glb', base).href),
      ]),
      geo = {},
      uit = {};
    glb.scene.traverse(o => o.isMesh && (geo[o.name] = o.geometry));
    const wiel = Object.fromEntries(['wiel5', 'wiel10', 'wielzwaar'].map(k => [k, gelijk(geo[k], true)]));
    Object.entries(info).forEach(([naam, s], nr) => {
      const zwaar = s.L > 7;
      uit[naam] = {
        ...s,
        wielen: s.wiel,
        v: zwaar ? 11.5 : 13.5,
        wiel: wiel[zwaar ? 'wielzwaar' : nr % 2 ? 'wiel10' : 'wiel5'],
        vlakken: ['lak', 'rest'].map(laag => ({
          laag,
          geo: gelijk(geo[naam], true, laag),
          ver: gelijk(geo[naam + '_ver'], true, laag),
        })),
      };
    });
    return uit;
  })());
}
export const AUTOS = ['hatchback', 'suv', 'klein', 'stationwagon', 'stadsauto', 'hatchback', 'sedan', 'klein', 'mpv'];
export const LAK = [
  0xc4c7c9, 0x23262a, 0xf2f2f2, 0x6d7278, 0x2b4a72, 0x9c2a26, 0x3a3f45, 0x9aa5b4, 0xf2f2f2, 0x2f5f57, 0xb9bcbd,
  0x7a2e2b, 0x4c7196, 0xc98f2e,
];
const m0 = new T.Matrix4(),
  m1 = new T.Matrix4(),
  OM = new T.Matrix4().makeRotationY(Math.PI);
/** Een groep auto's van één model in een bundel. */
export class Wagens {
  constructor(bundel, model, n) {
    this.model = model;
    this.vlak = model.vlakken.map(v => bundel.plek(v.laag, v.geo, n, v.ver));
    this.wiel = bundel.plek('rest', model.wiel, n * model.wielen.length);
  }
  kleur(i, hex) {
    const c = new T.Color(hex);
    kleur(this.vlak[0], i, c);
  }
  weg(i) {
    for (const p of this.vlak) verberg(p, i);
    const w = this.model.wielen.length;
    for (let k = 0; k < w; k++) verberg(this.wiel, i * w + k);
  }
  /** A = plek en richting, rol = draaihoek van de wielen, stuur = hoek van de voorwielen, ver = grove vorm zonder losse wielen */
  zet(i, A, rol = 0, stuur = 0, ver = false) {
    for (const p of this.vlak) zet(p, i, A, ver);
    const { wielen, r } = this.model;
    wielen.forEach(([x, y, z], k) => {
      m1.copy(A).multiply(m0.makeTranslation(x, y, z));
      if (stuur && z > 0) m1.multiply(m0.makeRotationY(stuur));
      if (x > 0) m1.multiply(OM);
      m1.multiply(m0.makeRotationX(x > 0 ? -rol : rol)).multiply(m0.makeScale(r, r, r));
      zet(this.wiel, i * wielen.length + k, m1);
    });
  }
}
/** Vaste groep voor bij de weg: [{ x, y, z, h }] met willekeurige modellen en kleuren (geparkeerde auto's). */
export async function geparkeerd(groep, plekken, kans) {
  const M = await laadVoertuigen(),
    bundel = new Bundel(groep),
    per = {};
  for (const p of plekken) (per[AUTOS[Math.floor(kans() * AUTOS.length)]] ??= []).push(p);
  const rij = Object.entries(per).map(([naam, lijst]) => [new Wagens(bundel, M[naam], lijst.length), lijst]);
  bundel.maak();
  const A = new T.Matrix4(),
    e = new T.Euler(0, 0, 0, 'YXZ'),
    q = new T.Quaternion(),
    een = new T.Vector3(1, 1, 1);
  for (const [w, lijst] of rij)
    lijst.forEach((p, i) => {
      w.kleur(i, LAK[Math.floor(kans() * LAK.length)]);
      w.zet(
        i,
        A.compose(new T.Vector3(p.x, p.y, p.z), q.setFromEuler(e.set(p.hel || 0, p.h, p.scheef || 0)), een),
        kans() * 6
      );
    });
  return bundel;
}
