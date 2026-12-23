// Drukte (15.4) hangt af van de weg en de omgeving: zie drukte(). In de stad lopen er mensen en rijden er bussen, op een
// provinciale weg alleen auto's, op een bospad een wandelaar. In Nederland en Vlaanderen zijn er veel meer fietsers.
// Leven op straat (13.1): wandelaars, honden, fietsers, auto's, bussen en treinen rond de fietser.
// Er hoeft niets voor gebouwd te worden: alles volgt de route (posAt) en werkt dus ook in bestaande werelden. Alleen
// treinen hebben de spoorlijnen uit een nieuw gebouwde wereld nodig (W.spoor).
// De modellen bestaan uit delen (packs/leven/maak.py). Per deel is er één InstancedMesh; elk beeld worden de matrices
// opnieuw gezet. Een deelnemer die uit beeld is, komt verderop terug: het aantal blijft gelijk.
// Alles rijdt rechts. Voor de rit zelf (weerstand, snelheid) maakt het niets uit.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MIDDEN } from './lagen.js';

const base = new URL('./packs/', import.meta.url),
  ACHTER = 45, // m achter de fietser
  VOOR = 270, // m ervoor
  VOOR_LOPER = 150; // voetgangers zie je pas van dichtbij: houd ze in de buurt
const bereik = w => (w.rol === 'loper' ? VOOR_LOPER : VOOR);
export const standen = ['uit', 'rustig', 'druk'];
export function levenStand() {
  const s = localStorage.getItem('gf3d.leven');
  return standen.includes(s) ? s : 'rustig';
}
// Hoogste aantal dat tegelijk meedoet: [lopers, fietsers, auto's]. Hoeveel er echt zijn, bepaalt drukte().
const AANTAL = {
  rustig: [20, 14, 9],
  druk: [40, 28, 18],
};
// auto's per kilometer op een rustige dag, in het buitengebied en in de stad
const AUTOS_KM = {
  motorway: [22, 24],
  trunk: [18, 20],
  primary: [13, 18],
  secondary: [9, 15],
  tertiary: [5, 11],
  unclassified: [1.6, 6],
  road: [1.6, 6],
  residential: [0.8, 4],
  living_street: [0.2, 1.2],
  service: [0.2, 1.5],
};
const PAD = ['cycleway', 'path', 'footway', 'track', 'bridleway', 'pedestrian', 'steps'];
/** Hoeveel van deze soort weggebruikers zie je hier per kilometer? */
export function drukte(rol, soort, stads, kom, nl) {
  const s = (soort || (kom ? 'residential' : 'unclassified')).replace('_link', ''),
    pad = PAD.includes(s),
    groot = ['motorway', 'trunk', 'primary', 'secondary'].includes(s);
  if (rol === 'auto') {
    const [land, stad] = AUTOS_KM[s] || (pad ? [0, 0] : [1, 4]);
    return land + (stad - land) * stads;
  }
  if (rol === 'fietser') {
    if (s === 'motorway' || s === 'trunk' || s === 'steps') return 0;
    const buiten = pad ? 5 : groot ? 1.5 : 3,
      binnen = groot ? 14 : 20;
    return (buiten + (binnen - buiten) * stads) * (nl ? 1 : 0.24);
  }
  // voetgangers: in de stad overal, buiten alleen op paden en stille weggetjes
  if (kom || stads > 0.3) return 5 + 55 * stads * (groot ? 0.7 : 1);
  if (pad) return 5;
  return s === 'tertiary' || groot ? 0 : 1.2;
}
/** Past dit model hier? Een bus rijdt niet over een landweg, een trekker niet door de stad. */
function past(w, soort, stads, kom, nl) {
  const s = soort || 'unclassified',
    door = ['primary', 'secondary', 'tertiary', 'trunk'].includes(s);
  switch (w.naam) {
    case 'vrachtwagen':
      return door ? 1 : 0;
    case 'lijnbus':
      return door && stads > 0.08 ? 1 : 0;
    case 'trekker_kar':
      return !kom && stads < 0.12 && s !== 'primary' && s !== 'trunk' ? 1 : 0;
    case 'racer_oranje':
    case 'racer_wit':
      return kom ? 0.3 : 1;
    case 'bakfiets':
    case 'fiets_vrouw':
      return nl ? (kom ? 1.2 : 0.7) : 0.5;
    case 'kind':
      return kom ? 1 : 0.15;
    case 'wandelaar':
      return kom ? 0.35 : 1.6;
  }
  return 1;
}
const AUTOS = ['compact', 'hatchback', 'sedan', 'wagon', 'minivan'],
  LAK = [0xc4c7c9, 0x23262a, 0xf2f2f2, 0x9c2a26, 0x2b4a72, 0x5b6b78, 0x9aa5b4, 0x2f7f74, 0xd0a13a],
  ZWAAR = {
    bestelbus: [0xffffff, 0xe9c23a, 0x8193a0, 0xd9d9d6],
    vrachtwagen: [0xc23a2c, 0x6d8796, 0xf0efe9],
    lijnbus: [0xffffff],
    trekker_kar: [0xffffff],
  };

let wereld = null; // { groep, soorten, wie, treinen }
const m0 = new T.Matrix4(),
  m1 = new T.Matrix4(),
  m2 = new T.Matrix4(),
  NUL = new T.Matrix4().makeScale(0, 0, 0),
  plaats = new T.Vector3(),
  schaal = new T.Vector3(),
  draai = new T.Quaternion(),
  euler = new T.Euler(0, 0, 0, 'YXZ'),
  kegel = new T.Frustum(),
  bol = new T.Sphere();

// ------------------------------------------------------------------ modellen laden
let modellen = null;
export async function laadModellen() {
  if (modellen) return modellen;
  const lader = new GLTFLoader(),
    uit = {},
    mat = new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide }),
    info = await (await fetch(new URL('leven/soorten.json', base))).json();
  await Promise.all([
    ...Object.entries(info).map(async ([naam, s]) => {
      const g = await lader.loadAsync(new URL('leven/' + naam + '.glb', base).href),
        delen = {};
      g.scene.traverse(o => o.isMesh && (delen[o.name || o.parent.name] = o.geometry));
      uit[naam] = { ...s, delen, mat };
    }),
    ...AUTOS.map(async naam => {
      const g = await lader.loadAsync(new URL('cars/' + naam + '.glb', base).href),
        vlakken = [];
      g.scene.updateMatrixWorld(true);
      g.scene.traverse(o => {
        if (!o.isMesh) return;
        const m = o.material.clone();
        if (m.metalnessMap) {
          m.metalnessMap = m.roughnessMap = null;
          m.metalness = 0.1;
          m.roughness = 0.36;
        }
        vlakken.push({ geo: o.geometry.clone().applyMatrix4(o.matrixWorld), mat: m, lak: /body/i.test(m.name) });
      });
      uit[naam] = { soort: 'voertuig', L: 4.4, B: 1.8, v: 13.5, vlakken };
    }),
  ]);
  return (modellen = uit);
}
// één soort op straat: een InstancedMesh per deel, met plek voor `n` stuks
export class Soort {
  constructor(naam, model, n, groep) {
    this.model = model;
    this.n = 0;
    this.naam = naam;
    this.mesh = [];
    this.toon = false;
    const maak = (geo, mat, deel, per, lak) => {
      const im = new T.InstancedMesh(geo, mat, n * per);
      im.frustumCulled = false; // de deelnemers bewegen; het omhullende vlak klopt dan nooit (zie 'toon')
      im.layers.set(MIDDEN);
      im.castShadow = im.receiveShadow = true;
      for (let i = 0; i < n * per; i++) im.setMatrixAt(i, NUL);
      groep.add(im);
      this.mesh.push({ im, deel, per, lak });
    };
    if (model.vlakken) for (const v of model.vlakken) maak(v.geo, v.mat, 'lijf', 1, v.lak);
    else
      for (const [deel, geo] of Object.entries(model.delen))
        maak(
          geo,
          model.mat,
          deel,
          deel === 'lijf' ? 1 : deel === 'wiel' ? 2 : deel === 'crank' ? 1 : deel === 'poot' ? 4 : 2,
          model.soort === 'voertuig'
        );
  }
  kleur(i, hex) {
    const c = new T.Color(hex);
    for (const { im, lak } of this.mesh) {
      if (!lak) continue;
      im.setColorAt(i, c);
      im.instanceColor.needsUpdate = true;
    }
  }
  weg(i) {
    for (const { im, per } of this.mesh) for (let k = 0; k < per; k++) im.setMatrixAt(i * per + k, NUL);
  }
  // stand van alle delen bij wereldmatrix A en fase f (radialen van de stap of trap)
  // juich 0-1 (publiek, sfeer.js): stil op de plaats, armen omhoog en op en neer
  zet(i, A, f, rol = 0, juich = 0) {
    const s = this.model,
      P = s.plek || {};
    for (const { im, deel, per } of this.mesh)
      for (let k = 0; k < per; k++) {
        const o = im,
          at = i * per + k,
          kant = k ? 1 : -1;
        if (deel === 'lijf') {
          m1.copy(A);
          if (s.soort === 'loper') m1.multiply(m0.makeTranslation(0, 0.018 * Math.cos(2 * f), 0));
        } else if (s.soort === 'loper') {
          const g = juich ? 0 : Math.sin(f) * kant,
            heup = juich ? 0 : -(0.03 + 0.46 * g);
          if (deel === 'arm') {
            const [x, y, z] = P.arm[k];
            m1.copy(A)
              .multiply(m0.makeTranslation(x, y, z))
              .multiply(m2.makeRotationX(juich ? -2.75 * juich + 0.32 * Math.sin(f + k * 1.4) : 0.38 * g));
          } else {
            const [x, y, z] = P.dij[k];
            m1.copy(A)
              .multiply(m0.makeTranslation(x, y, z))
              .multiply(m2.makeRotationX(heup));
            // de knie buigt terwijl het been naar voren zwaait
            if (deel === 'scheen')
              m1.multiply(m0.makeTranslation(0, -s.dij, 0)).multiply(
                m2.makeRotationX(juich ? 0 : 0.1 + 0.85 * Math.max(0, Math.cos(f) * kant))
              );
          }
        } else if (s.soort === 'hond') {
          const [x, y, z] = P.poot[k];
          m1.copy(A)
            .multiply(m0.makeTranslation(x, y, z))
            .multiply(m2.makeRotationX(0.5 * Math.sin(f * 2 + (k === 0 || k === 3 ? 0 : Math.PI))));
        } else if (deel === 'wiel') {
          const [x, y, z] = P.wiel[k];
          m1.copy(A)
            .multiply(m0.makeTranslation(x, y, z))
            .multiply(m2.makeRotationX(rol));
        } else if (deel === 'crank') {
          const [x, y, z] = P.crank[0];
          m1.copy(A)
            .multiply(m0.makeTranslation(x, y, z))
            .multiply(m2.makeRotationX(f));
        } else {
          // been van heup naar pedaal: twee staven van vaste lengte, de knie wijst naar voren
          const [hx, hy, hz] = s.heup,
            [tx, ty, tz] = s.trap,
            hoek = f + (k ? Math.PI : 0),
            py = ty + Math.cos(hoek) * s.crank + 0.42 * 0.12,
            pz = tz + Math.sin(hoek) * s.crank - 0.03,
            dy = py - hy,
            dz = pz - hz,
            a = s.dij,
            b = s.scheen,
            L = Math.min(a + b - 0.002, Math.hypot(dy, dz)),
            naar = Math.atan2(-dz, -dy), // draaiing om x die (0,-1,0) naar het pedaal wijst
            w1 = Math.acos((a * a + L * L - b * b) / (2 * a * L)),
            dij = naar - w1;
          m1.copy(A)
            .multiply(m0.makeTranslation(kant * hx, hy, hz))
            .multiply(m2.makeRotationX(dij));
          if (deel === 'scheen') {
            const kny = hy - a * Math.cos(dij),
              knz = hz - a * Math.sin(dij),
              sch = Math.atan2(-(pz - knz), -(py - kny));
            m1.copy(A)
              .multiply(m0.makeTranslation(kant * (hx + tx) * 0.5, kny, knz))
              .multiply(m2.makeRotationX(sch));
          }
        }
        o.setMatrixAt(at, m1);
      }
  }
  // een soort waarvan niemand in beeld of vlakbij is, wordt helemaal niet getekend (scheelt per soort 3 tot 7 opdrachten)
  klaar() {
    for (const { im } of this.mesh) {
      im.visible = this.toon;
      if (this.toon) im.instanceMatrix.needsUpdate = true;
    }
    this.toon = false;
  }
}

// ------------------------------------------------------------------ wie doet er mee
export async function zetLeven(scene, W, env) {
  ruimLeven(scene);
  const stand = levenStand();
  if (stand === 'uit') return;
  const M = await laadModellen();
  if (env.wereld() !== W) return; // intussen een andere route gekozen
  const groep = new T.Group();
  groep.name = 'leven';
  const deel = env.licht ? 0.5 : 1, // laptop: de helft
    [nl, nf, na] = AANTAL[stand].map(n => Math.max(2, Math.round(n * deel))),
    plan = [];
  const kies = (lijst, i) => lijst[i % lijst.length];
  const lopers = Object.keys(M).filter(k => M[k].soort === 'loper'),
    fietsers = env.fietsland
      ? [
          'fiets_vrouw',
          'fiets_man',
          'racer_oranje',
          'fiets_oudere',
          'bakfiets',
          'fiets_man',
          'fiets_vrouw',
          'racer_wit',
        ]
      : ['racer_oranje', 'fiets_man', 'racer_wit', 'fiets_vrouw', 'racer_oranje', 'fiets_oudere'],
    honden = ['hond_bruin', 'hond_wit', 'hond_zwart'];
  for (let i = 0; i < nl; i++)
    plan.push({ naam: kies(lopers, i * 3 + 1), rol: 'loper', hond: i % 4 === 1 ? kies(honden, i >> 2) : null });
  for (let i = 0; i < nf; i++) plan.push({ naam: kies(fietsers, i), rol: 'fietser' });
  for (let i = 0; i < na; i++)
    plan.push({
      naam: i % 4 === 2 ? kies(['bestelbus', 'lijnbus', 'trekker_kar', 'vrachtwagen'], i >> 2) : kies(AUTOS, i),
      rol: 'auto',
    });
  const tel = {};
  for (const p of plan) for (const n of [p.naam, p.hond]) if (n) tel[n] = (tel[n] || 0) + 1;
  const soorten = {};
  for (const [naam, n] of Object.entries(tel)) soorten[naam] = new Soort(naam, M[naam], n, groep);
  const wie = plan.map((p, i) => {
    const s = soorten[p.naam],
      w = { ...p, s, i: s.n++, id: i, f: i * 1.7, rol2: 0, d: -1e9, lat: 0, v: 0, richting: 1, zicht: false };
    if (p.hond) w.h = { s: soorten[p.hond], i: soorten[p.hond].n++ };
    if (p.rol === 'auto') s.kleur(w.i, M[p.naam].vlakken ? kies(LAK, i * 5 + 2) : kies(ZWAAR[p.naam], i));
    return w;
  });
  scene.add(groep);
  const aantal = { loper: nl, fietser: nf, auto: na };
  wereld = { groep, soorten, wie, W, sinds: null, stand, aantal, treinen: maakTreinen(W, M, groep) };
}
export function ruimLeven(scene) {
  if (!wereld) return;
  scene.remove(wereld.groep);
  wereld.groep.traverse(o => o.isInstancedMesh && o.dispose());
  wereld = null;
}

// mag deze deelnemer hier rijden of lopen? Geeft de zijafstand, of null
function plekVoor(w, d, env) {
  const W = wereld.W,
    b = env.widthAt(W, d),
    kom = env.urban(d);
  if (d < 2 || d > W.length - 2) return null;
  if (w.rol === 'loper') {
    const kant = kom ? w.kant : -1; // buiten: links, tegen het verkeer in
    return kant * (b / 2 + (kom ? (kant < 0 ? 1.45 : 1.0) : 0.62));
  }
  if (w.rol === 'fietser') {
    if (w.richting < 0) return b < 2.6 ? null : -(b / 2 - 0.55);
    return b < 5 ? null : b / 2 - 0.5;
  }
  if (env.publiek(d)) return null; // tussen de dranghekken rijdt geen verkeer
  const breed = w.s.model.B;
  if (b < (breed > 2 ? 5.9 : 5)) return null;
  return w.richting * Math.max(breed / 2 + 0.12, b / 2 - breed / 2 - 0.5);
}
/** Kiest een nieuwe plek verderop, en loot of er op die plek iemand rijdt of loopt. Zo niet, dan over een meter of 60 weer. */
function opnieuw(w, d, eerste, env) {
  const r = Math.random;
  plaatsen(w, d, eerste, env);
  const at = Math.max(0, w.d),
    soort = env.wegsoort(at),
    stads = env.stads(at),
    kom = env.urban(at),
    nl = env.fietsland,
    druk = wereld.stand === 'druk' ? 1.9 : 1,
    stuk = ((bereik(w) + ACHTER) / 1000) * (w.rol === 'loper' ? 1.15 : 1);
  w.aan =
    r() < (drukte(w.rol, soort, stads, kom, nl) * druk * stuk * past(w, soort, stads, kom, nl)) / wereld.aantal[w.rol];
  w.tot = d + 35 + r() * 70;
  if (!w.aan) {
    w.zicht = false;
    w.s.weg(w.i);
    w.h?.s.weg(w.h.i);
  }
}
function plaatsen(w, d, eerste, env) {
  const r = Math.random;
  w.kant = r() < 0.7 ? 1 : -1;
  w.richting =
    w.rol === 'loper' ? (r() < 0.5 ? -1 : 1) : w.rol === 'fietser' ? (r() < 0.75 ? -1 : 1) : r() < 0.82 ? -1 : 1;
  if (w.s.model.v > 8 && w.rol === 'fietser') w.richting = -1; // renners komen je tegemoet
  w.d = eerste ? d + (w.rol === 'loper' ? 8 : 18) + r() * (bereik(w) - 25) : d + bereik(w) * (0.8 + r() * 0.2);
  // meerijdend verkeer komt van achteren
  if (w.rol === 'auto' && w.richting > 0) w.d = d - ACHTER + 2;
  w.basis = w.s.model.v * (0.88 + r() * 0.24);
  w.v = w.basis;
  w.lat = plekVoor(w, w.d, env) ?? 0;
  w.wacht = 0;
}
/** Elk beeld: dt in seconden, d = afstand van de fietser (m), v = snelheid (m/s). */
export function beweegLeven(dt, d, v, env) {
  if (!wereld) return;
  const { wie, soorten } = wereld,
    sprong = wereld.sinds === null || Math.abs(d - wereld.sinds) > 60;
  wereld.sinds = d;
  const cam = env.camera,
    hier = env.posAt(d);
  kegel.setFromProjectionMatrix(
    m2.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse),
    cam.coordinateSystem
  );
  // ruim genomen: de camera schuift dit beeld nog iets op, en wie vlak achter je zit kan zijn schaduw naar voren werpen
  const teZien = (x, y, z, r) =>
    (x - hier.x) ** 2 + (z - hier.z) ** 2 < 26 * 26 || kegel.intersectsSphere(bol.set(plaats.set(x, y + 1, z), r + 4));
  for (const w of wie) {
    if (sprong) opnieuw(w, d, true, env);
    else if (w.aan ? w.d < d - ACHTER || w.d > d + bereik(w) + 4 : d > w.tot) opnieuw(w, d, false, env);
    if (!w.aan) continue;
    // --- snelheid: in de bocht, achter een ander, of achter de fietser
    let wil = w.basis;
    if (w.rol !== 'loper') {
      if (w.rol === 'auto' && env.urban(w.d)) wil = Math.min(wil, 8.6);
      const p0 = env.posAt(w.d - 7),
        p1 = env.posAt(w.d + 7),
        bocht = Math.abs(((p1.h - p0.h + 3 * Math.PI) % (2 * Math.PI)) - Math.PI);
      if (bocht > 0.04) wil = Math.min(wil, Math.sqrt((2.6 * 14) / bocht));
      for (const o of wie) {
        if (o === w || o.richting !== w.richting || !o.zicht || o.rol === 'loper') continue;
        const gat = (o.d - w.d) * w.richting;
        if (gat > 0 && gat < 9 + w.v * 1.1 + (w.s.model.L || 2) / 2 && (w.rol === 'auto' || o.rol === 'fietser'))
          wil = Math.min(wil, o.v * (gat < 8 ? 0.6 : 0.95));
      }
    }
    let plek = plekVoor(w, w.d, env);
    if (w.rol === 'auto' && w.richting > 0) {
      // achter de fietser blijven tot de andere helft vrij is, dan ruim erlangs
      const gat = w.d - d,
        L = w.s.model.L / 2;
      // alleen inhalen als er naast de fietser en de camera een hele rijstrook is
      const ruim = env.widthAt(wereld.W, w.d) > 2 * w.s.model.B + 1.7;
      const vrij =
        ruim && !wie.some(o => o.richting < 0 && o.zicht && o.rol !== 'loper' && o.d > d - 8 && o.d < d + 95);
      if (gat < -4 && gat > -16 - L && !vrij && !w.haalt) wil = Math.min(wil, v * (gat > -9 - L ? 0.8 : 1));
      else if (gat > -24 && gat < 14 + L) w.haalt = true;
      else w.haalt = false;
      if (w.haalt && plek !== null) {
        plek = -Math.max(w.s.model.B / 2 + 0.45, env.widthAt(wereld.W, w.d) / 2 - w.s.model.B / 2 - 0.35);
        wil = Math.max(wil, v + 4.5);
      }
    }
    // --- een fietser die je inhaalt gaat niet langzamer rijden dan jij als je vlak achter hem hangt
    w.v += (wil - w.v) * Math.min(1, dt * 1.6);
    w.d += w.v * w.richting * dt;
    w.f +=
      w.rol === 'loper'
        ? (w.v * dt * 2 * Math.PI) / (1.38 * (w.s.model.schaal || 1))
        : w.rol === 'fietser'
          ? dt * 2 * Math.PI * (w.basis > 7 ? 1.45 : 1.05)
          : 0;
    w.rol2 += (w.v * dt) / (w.s.model.r || 0.34);
    if (plek !== null) w.lat = sprong ? plek : w.lat + (plek - w.lat) * Math.min(1, dt * 1.3);
    // --- neerzetten
    const p = env.posAt(w.d),
      x = p.x + Math.cos(p.h) * w.lat,
      z = p.z + Math.sin(p.h) * w.lat;
    w.zicht = plek !== null && !env.opAnder(x, z, w.d);
    // nooit door de camera heen: vlak ernaast valt een voertuig even weg
    if (w.rol === 'auto' && Math.hypot(x - cam.position.x, z - cam.position.z) < w.s.model.L / 2 + 1.4) w.zicht = false;
    if (!w.zicht) {
      w.s.weg(w.i);
      w.h?.s.weg(w.h.i);
      continue;
    }
    let y = p.y + 0.045,
      hel = 0;
    if (w.rol === 'loper') y = env.urban(w.d) ? p.y + 0.16 : (env.heightAt(x, z)?.y ?? p.y);
    else {
      const a = env.posAt(w.d + 1.5),
        b = env.posAt(w.d - 1.5);
      hel = Math.atan2(a.y - b.y, 3) * w.richting;
    }
    const kijk = w.richting > 0 ? Math.PI - p.h : -p.h;
    euler.set(-hel, kijk, 0);
    draai.setFromEuler(euler);
    const s = w.s.model.schaal || 1;
    const A = (w.A ||= new T.Matrix4()).compose(plaats.set(x, y, z), draai, schaal.set(s, s, s));
    w.s.zet(w.i, A, w.f, w.rol2);
    if (teZien(x, y, z, (w.s.model.L || 2) / 2)) {
      w.s.toon = true;
      if (w.h) w.h.s.toon = true;
    }
    if (w.h) {
      const q = w.h.s.model.schaal,
        ox = 0.55 * w.richting * (w.kant || 1);
      w.h.A = (w.h.A || new T.Matrix4()).compose(
        plaats.set(
          x + Math.cos(p.h) * ox * -0.8 + Math.sin(p.h) * 0.7 * w.richting,
          y,
          z + Math.sin(p.h) * ox * -0.8 - Math.cos(p.h) * 0.7 * w.richting
        ),
        draai,
        schaal.set(q, q, q)
      );
      w.h.s.zet(w.h.i, w.h.A, w.f);
    }
  }
  for (const s of Object.values(soorten)) s.klaar();
  beweegTreinen(dt, d, env);
}

// ------------------------------------------------------------------ treinen
// W.spoor: [[[x, y, z], ...], ...]. Een trein rijdt een lijn in één keer af en is dan even weg. Kruist de lijn de route,
// dan rijdt hij alleen als de fietser ver genoeg van de overweg is (de slagbomen staan open).
function maakTreinen(W, M, groep) {
  const lijnen = (W.spoor || [])
    .map(l => {
      const s = [0];
      for (let i = 1; i < l.p.length; i++)
        s.push(s[i - 1] + Math.hypot(l.p[i][0] - l.p[i - 1][0], l.p[i][2] - l.p[i - 1][2]));
      return { p: l.p, s, L: s[s.length - 1], over: l.over || [], wacht: 6 + Math.random() * 25, at: null };
    })
    .filter(l => l.L > 90);
  if (!lijnen.length) return null;
  const kop = new Soort('trein_kop', M.trein_kop, 2, groep),
    wagen = new Soort('trein_rijtuig', M.trein_rijtuig, 2, groep);
  return { lijnen, kop, wagen };
}
function opLijn(l, s) {
  let i = 1;
  while (i < l.s.length - 1 && l.s[i] < s) i++;
  const t = (s - l.s[i - 1]) / Math.max(0.01, l.s[i] - l.s[i - 1]),
    a = l.p[i - 1],
    b = l.p[i];
  return [0, 1, 2].map(k => a[k] + (b[k] - a[k]) * t);
}
function beweegTreinen(dt, d, env) {
  const t = wereld.treinen;
  if (!t) return;
  let actief = t.lijnen.find(l => l.at !== null);
  if (!actief)
    for (const l of t.lijnen) {
      l.wacht -= dt;
      const me = env.posAt(d),
        dicht = l.p.some(q => Math.hypot(q[0] - me.x, q[2] - me.z) < 420),
        veilig = l.over.every(o => d > o + 30 || d < o - 260);
      if (l.wacht < 0 && dicht && veilig) {
        l.at = 0;
        actief = l;
        break;
      }
    }
  const stuks = [t.kop, t.wagen, t.wagen, t.kop],
    LEN = 20.5;
  let k = 0;
  if (actief) actief.at += 24 * dt;
  stuks.forEach((s, i) => {
    const nr = i === 0 || i === 1 ? 0 : 1,
      m = actief ? actief.at - LEN * (i + 0.5) : -1;
    if (!actief || m < 8 || m > actief.L - 8) return s.weg(nr);
    k++;
    const a = opLijn(actief, m + 6.6),
      b = opLijn(actief, m - 6.6),
      kijk = Math.atan2(a[0] - b[0], a[2] - b[2]) + (i === 3 ? Math.PI : 0);
    euler.set((i === 3 ? 1 : -1) * Math.atan2(a[1] - b[1], 13.2), kijk, 0);
    draai.setFromEuler(euler);
    m1.compose(plaats.set((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.43, (a[2] + b[2]) / 2), draai, schaal.set(1, 1, 1));
    s.zet(nr, m1.clone(), 0);
    s.toon = true;
  });
  if (actief && !k && actief.at > LEN * 4) {
    actief.at = null;
    actief.wacht = 45 + Math.random() * 60;
  }
  t.kop.klaar();
  t.wagen.klaar();
}
/** Test: laat de trein nu rijden, vanaf `deel` (0-1) van de lijn. */
export function treinNu(deel = 0.5) {
  const l = wereld?.treinen?.lijnen[0];
  if (l) l.at = l.L * deel;
  return l?.L;
}
/** Test en logboek: wie is er nu te zien? */
export function levenStats() {
  if (!wereld) return null;
  const n = {};
  for (const w of wereld.wie) if (w.zicht) n[w.rol] = (n[w.rol] || 0) + 1;
  n.lijst = wereld.wie
    .filter(w => w.zicht)
    .map(w => [w.naam, Math.round(w.d - wereld.sinds), +w.lat.toFixed(1), w.richting]);
  return n;
}
// voor de overzichtsplaat en tests: één model in een vaste stand
export async function pose(naam, f = 0.9) {
  const M = await laadModellen(),
    g = new T.Group(),
    s = new Soort(naam, M[naam], 1, g);
  if (M[naam].soort === 'voertuig') s.kleur(0, 0xd9d9d6);
  s.zet(0, new T.Matrix4(), f, 0);
  return g;
}
