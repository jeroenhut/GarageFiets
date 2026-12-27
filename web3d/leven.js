// Drukte (15.4) hangt af van de weg en de omgeving: zie drukte(). In de stad lopen er mensen en rijden er bussen, op een
// provinciale weg alleen auto's, op een bospad een wandelaar. In Nederland en Vlaanderen zijn er veel meer fietsers.
// Leven op straat (13.1): wandelaars, honden, fietsers, auto's, bussen en treinen rond de fietser.
// Er hoeft niets voor gebouwd te worden: alles volgt de route (posAt) en werkt dus ook in bestaande werelden. Alleen
// treinen hebben de spoorlijnen uit een nieuw gebouwde wereld nodig (W.spoor).
// De modellen bestaan uit delen (packs/leven/maak.py), de auto's komen uit tools/voertuigen. Alles zit in één bundel
// (bundel.js); elk beeld worden de plekken opnieuw gezet. Wie uit beeld is, komt verderop terug: het aantal blijft gelijk.
// Alles rijdt rechts, en sinds 15.5 volgens de verkeersregels: afstand houden, voorrang en afslaan staan in verkeer.js.
// Voor de rit zelf (weerstand, snelheid) maakt het niets uit.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Bundel, Wagens, vorm, laadVoertuigen, zet, verberg, AUTOS, LAK } from './bundel.js';
import { Verkeer, opBaan } from './verkeer.js';
import { figuur, rijders } from './bouwdoos/plaatsen.js';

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
  if (w.naam.startsWith('rijder_')) return kom ? 0.3 : 1; // zoals de racers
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
const ZWAAR = {
  bestelbus: [0xffffff, 0xe9c23a, 0x8193a0, 0xd9d9d6],
  busje: [0xffffff, 0xd9d9d6, 0x3f5b78, 0xffffff],
  vrachtwagen: [0xc23a2c, 0x6d8796, 0xf0efe9],
  lijnbus: [0xe9ecec, 0x2f7f74],
  trekker_kar: [0xffffff],
};

let wereld = null; // { groep, soorten, wie, treinen }
const m0 = new T.Matrix4(),
  m1 = new T.Matrix4(),
  m2 = new T.Matrix4(),
  plaats = new T.Vector3(),
  schaal = new T.Vector3(),
  draai = new T.Quaternion(),
  euler = new T.Euler(0, 0, 0, 'YXZ');

// ------------------------------------------------------------------ modellen laden
let modellen = null;
/** Laadt mensen, fietsers en voertuigen, één keer. */
export async function laadModellen() {
  if (modellen) return modellen;
  const lader = new GLTFLoader(),
    uit = {},
    [info, wagens] = await Promise.all([
      fetch(new URL('leven/soorten.json', base)).then(r => r.json()),
      laadVoertuigen(),
    ]);
  await Promise.all(
    Object.entries(info).map(async ([naam, s]) => {
      const g = await lader.loadAsync(new URL('leven/' + naam + '.glb', base).href),
        delen = {};
      g.scene.traverse(o => o.isMesh && (delen[o.name || o.parent.name] = o.geometry));
      for (const [k, geo] of Object.entries(delen)) if (!geo.index) delen[k] = metIndex(geo);
      uit[naam] = { ...s, delen };
    })
  );
  return (modellen = { ...uit, ...wagens });
}
function metIndex(geo) {
  const n = geo.attributes.position.count;
  geo.setIndex(Array.from({ length: n }, (_, i) => i));
  return geo;
}
const PER = { lijf: 1, wiel: 2, crank: 1, poot: 4 }; // hoe vaak een deel in een figuur zit; benen en armen twee keer
// één soort op straat: per deel plaatsen in de bundel, voor `n` stuks. Na het aanmelden: bundel.maak()
export class Soort {
  constructor(naam, model, n, bundel) {
    this.model = model;
    this.n = 0;
    this.naam = naam;
    this.wagens = model.vlakken ? new Wagens(bundel, model, n) : null;
    this.mesh = this.wagens
      ? []
      : Object.entries(model.delen).map(([deel, geo]) => {
          const per = PER[deel] || 2;
          return { im: bundel.plek('figuur', vorm(geo), n * per), deel, per };
        });
  }
  kleur(i, hex) {
    this.wagens?.kleur(i, hex);
  }
  weg(i) {
    if (this.wagens) return this.wagens.weg(i);
    for (const { im, per } of this.mesh) for (let k = 0; k < per; k++) verberg(im, i * per + k);
  }
  // stand van alle delen bij wereldmatrix A en fase f (radialen van de stap of trap)
  // juich 0-1 (publiek, sfeer.js): stil op de plaats, armen omhoog en op en neer
  zet(i, A, f, rol = 0, juich = 0) {
    if (this.wagens) return this.wagens.zet(i, A, rol, f, juich > 0);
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
        zet(o, at, m1);
      }
  }
}

// ------------------------------------------------------------------ wie doet er mee
export async function zetLeven(scene, W, env) {
  ruimLeven(scene);
  const stand = levenStand();
  if (stand === 'uit') return;
  const M = { ...(await laadModellen()) };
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
      naam:
        i % 4 === 2 ? kies(['bestelbus', 'lijnbus', 'trekker_kar', 'vrachtwagen', 'busje'], i >> 2) : kies(AUTOS, i),
      rol: 'auto',
    });
  if (W.europa && !W.lario) rijders(M, plan, env, W);
  const tel = {};
  for (const p of plan) for (const n of [p.naam, p.hond]) if (n) tel[n] = (tel[n] || 0) + 1;
  const soorten = {},
    bundel = new Bundel(groep);
  for (const [naam, n] of Object.entries(tel)) soorten[naam] = new Soort(naam, M[naam], n, bundel);
  const treinen = maakTreinen(W, M, bundel);
  bundel.maak();
  const wie = plan.map((p, i) => {
    const s = soorten[p.naam],
      w = { ...p, s, i: s.n++, id: i, f: i * 1.7, rol2: 0, d: -1e9, lat: 0, v: 0, richting: 1, zicht: false };
    w.L = M[p.naam].L || (p.rol === 'fietser' ? 1.8 : 0.5);
    w.B = M[p.naam].B || 0.6;
    if (p.hond) w.h = { s: soorten[p.hond], i: soorten[p.hond].n++ };
    if (p.rol === 'auto') s.kleur(w.i, ZWAAR[p.naam] ? kies(ZWAAR[p.naam], i) : kies(LAK, i * 5 + 2));
    return w;
  });
  scene.add(groep);
  const aantal = { loper: nl, fietser: nf, auto: na };
  wereld = { groep, bundel, soorten, wie, W, sinds: null, stand, aantal, treinen, verkeer: regels(W, env) };
}
const regels = (W, env) =>
  new Verkeer(
    W.road.armen,
    W.length,
    { posAt: env.posAt, widthAt: d => env.widthAt(W, d) },
    (w, d) => plekVoor(w, d, env) ?? (env.widthAt(W, d) >= 3.4 ? w.richting * (w.B / 2 + 0.12) : null)
  );
/** De route loopt vanaf d anders (app/bijsturen.py): wie daar reed, komt straks ergens anders terug. */
export function levenOpnieuw(W, env, d) {
  if (!wereld) return;
  wereld.verkeer = regels(W, env);
  for (const w of wereld.wie)
    if (w.aan && (w.baan || w.gaat || w.d > d - 20)) {
      w.aan = w.zicht = false;
      w.tot = (wereld.sinds || 0) + 5 + Math.random() * 40;
      w.s.weg(w.i);
      w.h?.s.weg(w.h.i);
    }
}
export function ruimLeven(scene) {
  if (!wereld) return;
  scene.remove(wereld.groep);
  wereld.bundel.weg();
  wereld = null;
}

// mag deze deelnemer hier rijden of lopen? Geeft de zijafstand, of null
function plekVoor(w, d, env) {
  const W = wereld.W,
    b = env.widthAt(W, d),
    kom = env.urban(d);
  if (d < 2 || d > W.length - 2) return null;
  if (w.rol === 'loper') {
    // Iedereen houdt zijn eigen kant (15.15). Eerst moest wie rechts liep aan de rand van het dorp naar links, en stak
    // daar vlak voor de fietser ineens over.
    return w.kant * (b / 2 + (kom ? (w.kant < 0 ? 1.45 : 1.0) : 0.62));
  }
  if (w.rol === 'fietser') {
    if (w.richting < 0) return b < 2.6 ? null : -(b / 2 - 0.55);
    return b < 5 ? null : b / 2 - 0.5;
  }
  if (env.publiek(d)) return null; // tussen de dranghekken rijdt geen verkeer
  const breed = w.B;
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
  if (w.aan && w.rol !== 'loper') {
    // een deel van de auto's komt uit een zijstraat; de rest alleen als er plaats is
    const V = wereld.verkeer,
      me = wereld.ik;
    if (!(w.rol === 'auto' && r() < 0.5 && V.uitZijstraat(w, d, wereld.wie)) && !V.ruimte(w, w.d, wereld.wie, me)) {
      w.aan = false;
      w.tot = d + 8 + r() * 15;
    }
  }
  if (!w.aan) {
    w.zicht = false;
    w.s.weg(w.i);
    w.h?.s.weg(w.h.i);
  }
}
/** Zet een voetganger, fietser of auto die uit beeld is op een nieuwe plek langs de route. */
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
  if (w.rol === 'loper' && !env.urban(w.d)) w.kant = -1; // buiten het dorp: links, tegen het verkeer in
  w.lat = plekVoor(w, w.d, env) ?? 0;
  w.wacht = 0;
  w.baan = w.gaat = w.haalt = w.geloot = null;
  w.klaar = false;
}
const A0 = new T.Matrix4(),
  ver = (x, z, cam) => (x - cam.position.x) ** 2 + (z - cam.position.z) ** 2 > 70 * 70;
/** Elk beeld: dt in seconden, d = afstand van de fietser (m), v = snelheid (m/s). */
export function beweegLeven(dt, d, v, env) {
  if (!wereld) return;
  const { wie, verkeer } = wereld,
    sprong = wereld.sinds === null || Math.abs(d - wereld.sinds) > 60;
  wereld.sinds = d;
  const cam = env.camera,
    b = env.widthAt(wereld.W, d),
    me = (wereld.ik = { d, v, L: 1.8, B: 0.6, lat: Math.min(1.2, b / 4), richting: 1, rol: 'fietser', aan: true });
  if (sprong) for (const w of wie) w.aan = false;
  for (const w of wie) {
    if (sprong) opnieuw(w, d, true, env);
    else if (w.aan ? w.klaar || w.d < d - ACHTER || w.d > d + bereik(w) + 4 : d > w.tot) opnieuw(w, d, false, env);
    if (!w.aan) continue;
    // --- snelheid en plek
    if (w.rol === 'loper') {
      w.v += (w.basis - w.v) * Math.min(1, dt * 1.6);
      w.d += w.v * w.richting * dt;
    } else {
      let wil = w.basis;
      if (w.rol === 'auto' && env.urban(w.d)) wil = Math.min(wil, 8.6);
      const p0 = env.posAt(w.d - 7),
        p1 = env.posAt(w.d + 7),
        bocht = Math.abs(((p1.h - p0.h + 3 * Math.PI) % (2 * Math.PI)) - Math.PI);
      if (bocht > 0.04) wil = Math.min(wil, Math.sqrt((2.6 * 14) / bocht));
      verkeer.stap(w, dt, me, wie, wil);
      if (w.klaar) continue;
    }
    const plek = plekVoor(w, w.d, env);
    w.f +=
      w.rol === 'loper'
        ? (w.v * dt * 2 * Math.PI) / (1.38 * (w.s.model.schaal || 1))
        : w.rol === 'fietser'
          ? dt * 2 * Math.PI * (w.basis > 7 ? 1.45 : 1.05)
          : 0;
    w.rol2 += (w.v * dt) / (w.s.model.r || 0.34);
    if (plek !== null && (sprong || w.rol === 'loper'))
      w.lat = sprong ? plek : w.lat + (plek - w.lat) * Math.min(1, dt * 1.3);
    // --- neerzetten
    if (w.baan) {
      const as_ = w.L > 7 ? 2.6 : 1.3,
        a = opBaan(w.baan, w.at + as_),
        c = opBaan(w.baan, w.at - as_),
        dx = a[0] - c[0],
        dz = a[2] - c[2],
        x = (a[0] + c[0]) / 2,
        z = (a[2] + c[2]) / 2,
        kijk = Math.atan2(dx, dz);
      w.zicht = !env.opAnder(x, z, w.d) && Math.hypot(x - cam.position.x, z - cam.position.z) > w.L / 2 + 1.2;
      if (!w.zicht) {
        w.s.weg(w.i);
        continue;
      }
      w.plek = [x, z];
      euler.set(-Math.atan2(a[1] - c[1], Math.hypot(dx, dz) || 1), kijk, 0);
      const voor = opBaan(w.baan, w.at + as_ + 2),
        stuur = Math.atan2(voor[0] - a[0], voor[2] - a[2]) - kijk;
      A0.compose(plaats.set(x, (a[1] + c[1]) / 2, z), draai.setFromEuler(euler), schaal.set(1, 1, 1));
      w.s.zet(
        w.i,
        A0,
        Math.max(-0.6, Math.min(0.6, Math.atan2(Math.sin(stuur), Math.cos(stuur)) * 1.4)),
        w.rol2,
        ver(x, z, cam) ? 1 : 0
      );
      continue;
    }
    const p = env.posAt(w.d),
      x = p.x + Math.cos(p.h) * w.lat,
      z = p.z + Math.sin(p.h) * w.lat;
    w.zicht = plek !== null && !env.opAnder(x, z, w.d);
    // nooit door de camera heen: vlak ernaast valt een voertuig even weg
    if (w.rol === 'auto' && Math.hypot(x - cam.position.x, z - cam.position.z) < w.L / 2 + 1.4) w.zicht = false;
    if (!w.zicht) {
      w.s.weg(w.i);
      w.h?.s.weg(w.h.i);
      continue;
    }
    w.plek = [x, z];
    let y = p.y + 0.045,
      hel = 0;
    if (w.rol === 'loper') y = env.urban(w.d) ? p.y + 0.16 : (env.heightAt(x, z)?.y ?? p.y);
    else {
      const a = env.posAt(w.d + 1.5),
        b = env.posAt(w.d - 1.5);
      hel = Math.atan2(a.y - b.y, 3) * w.richting;
    }
    // bij het inhalen draait de auto een beetje mee met zijn zijwaartse beweging
    const opzij =
      w.latVorig === undefined || sprong ? 0 : (w.lat - w.latVorig) / Math.max(0.001, dt * Math.max(2, w.v));
    w.latVorig = w.lat;
    w.schuin = (w.schuin || 0) + (Math.max(-0.2, Math.min(0.2, opzij)) - (w.schuin || 0)) * Math.min(1, dt * 5);
    const kijk = (w.richting > 0 ? Math.PI - p.h : -p.h) - w.schuin;
    euler.set(-hel, kijk, 0);
    draai.setFromEuler(euler);
    const s = w.s.model.schaal || 1;
    const A = (w.A ||= new T.Matrix4()).compose(plaats.set(x, y, z), draai, schaal.set(s, s, s));
    if (w.s.wagens) w.s.zet(w.i, A, 0, w.rol2, ver(x, z, cam) ? 1 : 0);
    else w.s.zet(w.i, A, w.f, w.rol2);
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
  beweegTreinen(dt, d, env);
}

// ------------------------------------------------------------------ treinen
// W.spoor: [[[x, y, z], ...], ...]. Een trein rijdt een lijn in één keer af en is dan even weg. Kruist de lijn de route,
// dan rijdt hij alleen als de fietser ver genoeg van de overweg is (de slagbomen staan open).
function maakTreinen(W, M, bundel) {
  const lijnen = (W.spoor || [])
    .map(l => {
      const s = [0];
      for (let i = 1; i < l.p.length; i++)
        s.push(s[i - 1] + Math.hypot(l.p[i][0] - l.p[i - 1][0], l.p[i][2] - l.p[i - 1][2]));
      return { p: l.p, s, L: s[s.length - 1], over: l.over || [], wacht: 6 + Math.random() * 25, at: null };
    })
    .filter(l => l.L > 90);
  if (!lijnen.length) return null;
  const kop = new Soort('trein_kop', M.trein_kop, 2, bundel),
    wagen = new Soort('trein_rijtuig', M.trein_rijtuig, 2, bundel);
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
/** Laat af en toe een trein rijden als er spoor in de buurt is. */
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
  });
  if (actief && !k && actief.at > LEN * 4) {
    actief.at = null;
    actief.wacht = 45 + Math.random() * 60;
  }
}
/** Test: laat de trein nu rijden, vanaf `deel` (0-1) van de lijn. */
export function treinNu(deel = 0.5) {
  const l = wereld?.treinen?.lijnen[0];
  if (l) l.at = l.L * deel;
  return l?.L;
}
/** Test en logboek: wie is er nu te zien? */
/** Rijden er nu voertuigen door elkaar heen? Voor de controleronde. */
export function levenBotsingen() {
  if (!wereld) return 0;
  const a = wereld.wie.filter(w => w.rol === 'auto' && w.aan && w.zicht && w.plek);
  let n = 0;
  for (let i = 0; i < a.length; i++)
    for (let j = 0; j < i; j++) if (Math.hypot(a[i].plek[0] - a[j].plek[0], a[i].plek[1] - a[j].plek[1]) < 1.7) n++;
  return n;
}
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
    b = new Bundel(g),
    model = M[naam] || figuur(naam),
    s = new Soort(naam, model, 1, b);
  b.maak();
  if (model.soort === 'voertuig') s.kleur(0, 0xd9d9d6);
  s.zet(0, new T.Matrix4(), s.wagens ? 0 : f, 0);
  return g;
}
