// Uitbreiding op de bestaande plaatsingen. Oude tegels werken met hetzelfde [x,y,z,...].
// Eerst verdelen, dan Europa.scatter voor de overgebleven voorwerpen. Geen tweede plaatsingslus per beeld.
import * as T from 'three';
import { MIDDEN } from '../lagen.js';
import { afwerking } from '../afwerking.js';
import { catalogus, maak, recept } from './catalogus.js';

const tint = new T.Color(),
  cache = new Map(),
  mat = new T.MeshLambertMaterial({ vertexColors: true });
let lampMat = null;
// Welke kleuren zijn het glas van een lantaarn (straat.js)? Die punten krijgen het kenmerk 'gloei': de kleur van het licht.
const GLAS = [0xffe6ae, 0xfff1cf, 0xffd69a, 0xfff9ed, 0xece7d7].map(c => new T.Color(c).toArray());
const LICHT = [
  [1, 0.62, 0.27],
  [1, 0.72, 0.42],
  [1, 0.55, 0.2],
  [1, 0.84, 0.62],
  [1, 0.72, 0.42],
];
/** Geeft het glas in een model een eigen gloed, herkend aan de kleur. */
function gloei(g) {
  if (g.attributes.gloei) return g;
  const c = g.attributes.color,
    uit = new Float32Array(c.count * 3);
  for (let i = 0; i < c.count; i++) {
    const k = GLAS.findIndex(
      q => Math.abs(q[0] - c.getX(i)) + Math.abs(q[1] - c.getY(i)) + Math.abs(q[2] - c.getZ(i)) < 0.01
    );
    if (k >= 0) uit.set(LICHT[k], i * 3);
  }
  g.setAttribute('gloei', new T.BufferAttribute(uit, 3));
  return g;
}
function code(x, z) {
  let k = Math.imul(x, 73856093) ^ Math.imul(z, 19349663);
  k = Math.imul(k ^ (k >>> 16), 0x45d9f3b);
  return (k ^ (k >>> 16)) >>> 0;
}
// Twee detailniveaus. Bomen hebben ook een seizoen en maximaal drie takstanden. Eenmaal gemaakt blijft een model bestaan.
function model(id, licht, seizoen, zaad) {
  const boom = recept(id).groep === 'boom';
  const key = id + (licht ? ':laag' : ':hoog') + (boom ? seizoen + zaad : '');
  if (cache.has(key)) return cache.get(key);
  const r = recept(id),
    g = maak(id, boom ? { seizoen, zaad } : {}, licht);
  const m = r.groep === 'fietser' ? g : g.vast;
  cache.set(key, m);
  return m;
}
/** Eén figuur uit de bouwdoos, voor het atelier en leven.js. */
export const figuur = (id, licht = false) => model(id, licht);
/**
 * Fietsers in het verkeer: de renners van leven.js krijgen het nauwkeuriger lichaam uit fiets.js. In Nederland blijven de
 * gewone stadsfietsers zonder helm; elders rijdt iedereen op een sportieve fiets. Auto's horen bij verkeer.js.
 */
export function rijders(M, plan, env, W) {
  const pak = ['herfst', 'winter'].includes(env.seizoen) ? '_lang' : '_kort',
    sportief = catalogus
      .filter(r => r.groep === 'fietser' && r.id.endsWith(pak))
      .filter(r => ['race', 'gravel', 'mtb', 'toer', 'tijdrit'].includes(r.standaard.fiets))
      .map(r => r.id);
  let k = code(Math.round(W.length), W.route?.x?.length || 0) % sportief.length;
  for (const p of plan) {
    if (p.rol !== 'fietser' || (env.fietsland && !p.naam.startsWith('racer_'))) continue;
    p.naam = sportief[k++ % sportief.length];
    M[p.naam] = model(p.naam, !!env.licht);
  }
}
const grenzen = [
  '',
  'schutting',
  'lamel',
  'rabat',
  'zweeds',
  'spijl',
  'weide',
  'latten',
  'draad',
  'metsel',
  'stapel',
  'korf',
  'pleister',
];
const wissel = {
  eu_laadpaal: ['laadpunt'],
  eu_trekker: ['fruittrekker', 'akkerbouwer'],
  eu_tuinset: ['bistro'],
  eu_terras: ['gevelterras', 'krukterras', 'ijssalon'],
  eu_marktkraam: ['groentekraam', 'kaasstal', 'bakkerskraam', 'plantenkraam'],
  eu_bloemenstal: ['bloementrap', 'boomkweker', 'plantenrek'],
  eu_terras_parasol: ['koffie', 'strand'],
  eu_pot: ['buxus', 'halmgrassen', 'margriet', 'viooltjes', 'geranium', 'laurier', 'lavendel'],
  eu_bloembak: ['kruidentrog'],
  eu_straatbank: ['zitblok', 'parkbank'],
  eu_beekbank: ['bosbank'],
  eu_woodpile: ['houtwal'],
  bench: ['bosbank', 'parkbank'],
  bin: ['afval'],
  rack: ['beugels'],
};
/**
 * Welk model uit de bouwdoos komt op deze plek? De keuze is per vak van 160 meter gelijk, zodat een straat één soort
 * lantaarn heeft.
 */
function kies(kind, p, land, licht) {
  const [x, , z] = p,
    vak = code(Math.floor(x / 160), Math.floor(z / 160));
  if (kind.startsWith('bd_')) {
    const id = kind.slice(3),
      r = recept(id);
    if (!r || r.groep === 'fietser') return;
    return id;
  }
  if (kind === 'lamp') {
    const keuze =
      land === 'nl'
        ? ['wijklicht', 'havenlicht', 'tuindorp', 'kegel', 'dijklicht']
        : ['gracht', 'parklicht', 'dijklicht', 'wijklicht', 'kegel'];
    return keuze[vak % keuze.length];
  }
  if (kind === 'wall' && p[5]) return;
  if ((kind === 'fence' || kind === 'wall') && grenzen[p[7]]) return grenzen[p[7]];
  if (kind === 'fence') return ['weide', 'kruis', 'latten'][vak % 3];
  if (kind === 'wall' && !p[5]) return ['stapel', 'pleister', 'metsel', 'siermuur'][vak % 4];
  const pool = wissel[kind];
  if (!pool) return;
  const i = code(Math.round(x * 10), Math.round(z * 10));
  if (i % 5 < (licht ? 4 : 3)) return; // behoud ook oorspronkelijke modellen
  return pool[Math.floor(i / 5) % pool.length];
}
// Vergelijk de vier lokale randen, ook bij een dissel of een bank met schuine rug.
// Maximaal 10% kleiner en alleen een korte verschuiving binnen het bestaande vak.
function pasIn(oud, nieuw) {
  if (!oud || !nieuw || oud.isEmpty() || nieuw.isEmpty()) return;
  const f = Math.min(1, ...['x', 'z'].map(a => (oud.max[a] - oud.min[a]) / (nieuw.max[a] - nieuw.min[a])));
  if (!Number.isFinite(f) || f < 0.9) return;
  const verschuif = a => Math.min(Math.max(0, oud.min[a] - f * nieuw.min[a]), oud.max[a] - f * nieuw.max[a]);
  const x = verschuif('x'),
    z = verschuif('z');
  if (Math.abs(x) > 0.21 || Math.abs(z) > 0.21) return;
  return { x, z, f };
}
/** Zet de modellen uit de bouwdoos op de plekken die de bouwer koos. Oude tegels gebruiken dezelfde lijst. */
export function plaats(groep, inst, W, licht = false, seizoen = 'zomer', modelgrens) {
  if (!W.europa || W.lario) return;
  const batches = new Map();
  for (const [kind, lijst] of Object.entries(inst)) {
    if (
      !(kind in wissel || ['lamp', 'fence', 'wall'].includes(kind) || kind.startsWith('bd_')) ||
      !Array.isArray(lijst)
    )
      continue;
    const rest = [];
    for (const p of lijst) {
      const id = kind === 'bd_aardappels' && seizoen === 'winter' ? 'voren' : kies(kind, p, W.land, licht);
      if (!id) {
        rest.push(p);
        continue;
      }
      const [x, y, z] = p,
        eu = kind.startsWith('eu_'),
        eigen = kind.startsWith('bd_'),
        lijn = kind === 'fence' || kind === 'wall',
        hoek = kind === 'lamp' ? p[3] - Math.PI / 2 : (eu || eigen || lijn ? p[4] : p[3]) || 0;
      let schaal = eu || eigen ? p[3] : 1;
      const m = new T.Matrix4().makeRotationY(hoek).setPosition(x, y, z);
      if (eu) {
        const oud = modelgrens?.(kind.slice(3));
        // Hellingsnormalen van de bron, seizoensbeplanting en bezette zitjes blijven behouden.
        if (
          !oud ||
          p[5] ||
          p[6] ||
          (seizoen === 'winter' && ['eu_bloemenstal', 'eu_pot', 'eu_bloembak'].includes(kind))
        ) {
          rest.push(p);
          continue;
        }
        const geo = model(id, licht, seizoen, 1);
        if (!geo.boundingBox) geo.computeBoundingBox();
        const dwars = kind === 'eu_tuinset' && id === 'bistro';
        const kwart = dwars ? new T.Matrix4().makeRotationY(Math.PI / 2) : null;
        const pas = pasIn(oud, dwars ? geo.boundingBox.clone().applyMatrix4(kwart) : geo.boundingBox);
        if (!pas) {
          rest.push(p);
          continue;
        }
        if (pas.x || pas.z) m.multiply(new T.Matrix4().makeTranslation(pas.x * schaal, 0, pas.z * schaal));
        if (dwars) m.multiply(kwart);
        schaal *= pas.f;
      }
      if (lijn) {
        m.scale(new T.Vector3(Math.max(0.02, p[3] - (p.length >= 7 ? 0.15 : 0)) / 2, 1, 1));
        // Hoogteverschil indien aanwezig. Stijlen blijven verticaal.
        m.elements[1] = (p[6] || 0) / 2;
      } else {
        m.scale(new T.Vector3(schaal, schaal, schaal));
        if (eigen && p.length >= 7) {
          m.elements[1] = p[5] * schaal;
          m.elements[9] = p[6] * schaal;
        }
      }
      const veld = recept(id).groep === 'akker' || id === 'druiven';
      const vak = veld ? 70 : 110;
      const zaad = recept(id).groep === 'boom' && !licht ? code(Math.round(x), Math.round(z)) % 3 : 1;
      const key = id + '/' + zaad + '/' + Math.floor(x / vak) + '/' + Math.floor(z / vak);
      if (!batches.has(key)) batches.set(key, { id, veld, zaad, ms: [] });
      batches.get(key).ms.push(m);
    }
    if (rest.length) inst[kind] = rest;
    else delete inst[kind];
  }
  const volg = (groep.userData.europe ||= []);
  for (const { id, veld, zaad, ms } of batches.values()) {
    const lantaarn = recept(id).groep === 'lantaarn',
      geo = model(id, licht, seizoen, zaad);
    if (lantaarn) lampMat ||= afwerking.lamp(new T.MeshLambertMaterial({ vertexColors: true }));
    const mesh = new T.InstancedMesh(lantaarn ? gloei(geo) : geo, lantaarn ? lampMat : mat, ms.length);
    ms.forEach((m, i) => mesh.setMatrixAt(i, m));
    // Verf en hout verschillen per buurtje en een beetje per stuk. Kost geen extra tekenopdracht. Borden houden hun kleur.
    if (!['verkeersbord', 'boom', 'akker'].includes(recept(id).groep))
      ms.forEach((m, i) => {
        const e = m.elements,
          b = code(Math.floor(e[12] / 45), Math.floor(e[14] / 45)) / 2 ** 32,
          p = code(Math.round(e[12] * 7), Math.round(e[14] * 7)) / 2 ** 32,
          f = 0.84 + 0.2 * b + 0.08 * p;
        mesh.setColorAt(i, tint.setRGB(f * (1.03 - 0.06 * p), f, f * (0.92 + 0.12 * b)));
      });
    mesh.name = 'bouwdoos_' + id;
    mesh.layers.set(MIDDEN);
    mesh.castShadow = !veld;
    mesh.receiveShadow = true;
    mesh.computeBoundingSphere();
    groep.add(mesh);
    volg.push({ mesh, c: mesh.boundingSphere.center, r: mesh.boundingSphere.radius, range: veld ? 62 : 118 });
  }
}
