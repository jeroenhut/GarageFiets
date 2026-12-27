// Dieren per gebied (15.14): koeienrassen, geiten en haflingers in de wei, marmotten, gemzen en steenbokken boven de boomgrens,
// en vogels die bij de streek horen. Welke waar voorkomen staat in karakter.json (wei, hoog, vogel). De vormen komen uit de
// bestaande modellen in packs/europa; hier krijgen ze een andere vacht, maat en hoorns.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const pack = new URL('./packs/europa/models/', import.meta.url).href,
  lader = new GLTFLoader(),
  TAU = Math.PI * 2;
// Delen van een model, herkend aan de kleur die ze in het bestand hebben (rood van de puntkleur, 0-255).
const DELEN = {
  koe: { 3: 'vlek', 215: 'lijf', 197: 'poot', 153: 'snuit' },
  schaap: { 199: 'wol', 168: 'wol', 188: 'wol', 6: 'kop' },
  paard: { 2: 'manen', 38: 'lijf', 26: 'poot', 17: 'snuit' },
  ree: { 84: 'lijf', 66: 'poot', 71: 'kop', 26: 'hoorn', 225: 'spiegel' },
};
// kop: alles voorbij deze lengte (m) hoort bij de kop, voor koeien met een witte kop
export const RASSEN = {
  koe_bont: { van: 'koe' },
  koe_blaar: { van: 'koe', vlek: '6B2E1C', lijf: '6B2E1C', poot: 'E4DCCB', wittekop: 1.08 },
  koe_grijs: { van: 'koe', vlek: '9C9385', lijf: 'B4AB9A', poot: '857D70', snuit: '4A4440' },
  koe_vlek: { van: 'koe', vlek: 'A2582C', lijf: 'EFE7D8', poot: 'E9E0D0', wittekop: 1.08 },
  koe_wit: { van: 'koe', vlek: 'E3DBCB', lijf: 'EDE6D8', poot: 'E2D9C8' },
  koe_rood: { van: 'koe', vlek: '76391D', lijf: '874725', poot: '65301A' },
  schaap: { van: 'schaap' },
  schaap_heide: { van: 'schaap', wol: 'B3A994', kop: '221C18', hoorns: 'krul' },
  paard: { van: 'paard' },
  haflinger: { van: 'paard', manen: 'EDE1C2', lijf: 'BE7838', poot: 'B06C32', snuit: 'C79A72', maat: 0.9 },
  geit: {
    van: 'ree',
    lijf: 'E6DDCC',
    kop: 'DDD2BE',
    poot: 'D3C7B2',
    hoorn: '6D6152',
    maat: 0.76,
    tinten: ['FFFFFF', 'FFFFFF', 'A9805E', '6E625A'],
  },
  gems: { van: 'ree', lijf: '4E3626', kop: 'D3C09C', poot: '271C15', hoorn: '191411', maat: 0.8 },
  steenbok: { van: 'ree', lijf: '8E7A63', kop: '85705A', poot: '4C3D30', hoorn: '85705A', maat: 0.92, hoorns: 'lang' },
  marmot: { maat: 1 },
};
export const isKoe = naam => naam.startsWith('koe');
const lin = hex => new T.Color('#' + hex).toArray(); // puntkleuren zijn lineair

/** Driehoeken bij een vorm voegen: { position, normal, color } als gewone lijsten. */
function erbij(uit, geo, hex) {
  const g = geo.index ? geo.toNonIndexed() : geo,
    k = lin(hex);
  for (const n of ['position', 'normal']) uit[n].push(...g.attributes[n].array);
  for (let i = 0; i < g.attributes.position.count; i++) uit.color.push(...k);
}
/** Gebogen, spits toelopende buis voor hoorns en geweien. */
const boog = (punten, dik, spits = 0.35) => {
  const lijn = new T.CatmullRomCurve3(punten.map(p => new T.Vector3(...p))),
    g = new T.TubeGeometry(lijn, 9, dik, 5),
    P = g.attributes.position,
    c = new T.Vector3();
  for (let i = 0; i < P.count; i++) {
    const t = Math.floor(i / 6) / 9;
    lijn.getPointAt(Math.min(1, t), c);
    const f = 1 - (1 - spits) * t;
    P.setXYZ(i, c.x + (P.getX(i) - c.x) * f, c.y + (P.getY(i) - c.y) * f, c.z + (P.getZ(i) - c.z) * f);
  }
  return g;
};
const klaar = uit => {
  const g = new T.BufferGeometry();
  for (const n in uit) g.setAttribute(n, new T.Float32BufferAttribute(uit[n], 3));
  g.computeBoundingBox();
  g.computeBoundingSphere();
  return g;
};
/** Marmot, rechtop op de uitkijk. */
function marmot() {
  const uit = { position: [], normal: [], color: [] },
    bol = (x, y, z, a, b, c, hex) => erbij(uit, new T.SphereGeometry(1, 9, 7).scale(a, b, c).translate(x, y, z), hex);
  bol(0, 0.2, 0, 0.12, 0.2, 0.13, '8F7350'); // rechtop op de uitkijk
  bol(0, 0.17, 0.06, 0.09, 0.15, 0.1, 'B59A6E');
  bol(0, 0.43, 0.04, 0.075, 0.075, 0.1, '7C6246');
  bol(0, 0.41, 0.12, 0.04, 0.035, 0.04, '3A2D22');
  for (const s of [-1, 1]) bol(s * 0.065, 0.49, 0.01, 0.02, 0.025, 0.012, '6A523A');
  bol(0, 0.05, -0.2, 0.04, 0.035, 0.13, '4A3828');
  for (const s of [-1, 1]) bol(s * 0.07, 0.24, 0.12, 0.022, 0.07, 0.03, '7C6246');
  return klaar(uit);
}
/** Een bestaand model met de vacht, maat en hoorns van een ras. */
export function verf(geo, ras) {
  const g = geo.index ? geo.toNonIndexed() : geo,
    P = g.attributes.position,
    N = g.attributes.normal,
    C = g.attributes.color,
    deel = DELEN[ras.van],
    s = ras.maat || 1,
    uit = { position: [], normal: [], color: [] },
    kl = {};
  for (const n of ['vlek', 'lijf', 'poot', 'snuit', 'wol', 'kop', 'manen', 'hoorn', 'spiegel'])
    if (ras[n]) kl[n] = lin(ras[n]);
  const wit = lin('EFE7D8');
  for (let i = 0; i < P.count; i++) {
    uit.position.push(P.getX(i) * s, P.getY(i) * s, P.getZ(i) * s);
    uit.normal.push(N.getX(i), N.getY(i), N.getZ(i));
    const rood = Math.round(C.getX(i) * 255),
      wat = deel[rood];
    let k = kl[wat];
    // een kleur is per vlak: kijk dus naar het eerste punt van de driehoek
    if (ras.wittekop && wat === 'vlek' && P.getZ(i - (i % 3)) > ras.wittekop) k = wit;
    uit.color.push(...(k || [C.getX(i), C.getY(i), C.getZ(i)]));
  }
  for (const u of [-1, 1]) {
    if (ras.hoorns === 'lang')
      erbij(
        uit,
        boog(
          [
            [0.04 * u, 1.1, 0.55],
            [0.07 * u, 1.36, 0.5],
            [0.13 * u, 1.5, 0.32],
            [0.18 * u, 1.46, 0.1],
          ],
          0.032
        ),
        '4B4034'
      );
    if (ras.hoorns === 'krul')
      erbij(
        uit,
        boog(
          [
            [0.05 * u, 0.49, 0.7],
            [0.12 * u, 0.55, 0.65],
            [0.18 * u, 0.48, 0.63],
            [0.19 * u, 0.38, 0.7],
            [0.16 * u, 0.36, 0.79],
          ],
          0.022
        ),
        '8E8064'
      );
  }
  return klaar(uit);
}
const bron = {},
  vormen = {};
/** Vorm van een dier; bestanden en vormen blijven bewaard. */
export async function dier(naam) {
  if (vormen[naam]) return vormen[naam];
  const ras = RASSEN[naam];
  if (!ras) throw new Error('Onbekend dier: ' + naam);
  if (!ras.van) return (vormen[naam] = marmot());
  const g = await (bron[ras.van] ||= lader.loadAsync(pack + ras.van + '.glb'));
  return (vormen[naam] ||= verf(g.scene.children[0].geometry, ras));
}
export const dierNu = naam => vormen[naam];

// Dieren die bij het bouwen al een plek kregen (functies.py): welk ras staat daar in dit gebied?
const VAST = { koe: 0, koe_bruin: 1, schaap: 1, paard: 1 };
export function vervang(K, naam) {
  if (!(naam in VAST) || !K?.id) return null;
  const wei = K.wei,
    zelfde = wei.filter(q => q.split('_')[0] === naam.split('_')[0] || (naam === 'paard' && q === 'haflinger'));
  return zelfde[0] || wei[Math.min(VAST[naam], wei.length - 1)];
}
/** Wat loopt er buiten? In de winter staan koeien op stal en slapen marmotten. */
export const buiten = (naam, seizoen) => seizoen !== 'winter' || !(isKoe(naam) || naam === 'marmot');
export const HOEVEEL = { koe: 7, schaap: 11, geit: 8, paard: 4, haflinger: 4, marmot: 6, gems: 5, steenbok: 5 };

// ------------------------------------------------------------------ vogels
// n = aantal, maat = keer de gewone vleugel (0,46 m), hoog = meters boven de weg, straal van de cirkel, tempo = rondjes, slag = hoe
// druk ze met de vleugels slaan (0 = zweven), v = in V-vorm overvliegen
const VOGELS = {
  kraai: { n: 26, maat: 1.5, kleur: '2b2633', hoog: 22, straal: 34, tempo: 0.17, slag: 1 },
  zwaluw: { n: 24, maat: 0.75, kleur: '26304a', hoog: 9, straal: 26, tempo: 0.42, slag: 0.8, smal: true },
  meeuw: { n: 16, maat: 2, kleur: 'e9ecee', hoog: 20, straal: 40, tempo: 0.15, slag: 0.45 },
  ooievaar: { n: 4, maat: 3.6, kleur: 'd9d5cc', hoog: 46, straal: 48, tempo: 0.12, slag: 0.08 },
  reiger: { n: 3, maat: 3.2, kleur: '8b949c', hoog: 18, straal: 70, tempo: 0.08, slag: 0.5 },
  buizerd: { n: 2, maat: 2.6, kleur: '4b3626', hoog: 42, straal: 42, tempo: 0.13, slag: 0.05 },
  wouw: { n: 3, maat: 3, kleur: '6a3722', hoog: 38, straal: 46, tempo: 0.13, slag: 0.08 },
  arend: { n: 2, maat: 4, kleur: '35261a', hoog: 62, straal: 70, tempo: 0.09, slag: 0.03 },
  gier: { n: 7, maat: 4.8, kleur: '5a4632', hoog: 70, straal: 64, tempo: 0.075, slag: 0.02 },
  gans: { n: 22, maat: 2.5, kleur: '4a443f', hoog: 52, v: true, slag: 0.85, tempo: 11 },
  kraanvogel: { n: 26, maat: 3.6, kleur: '6d7278', hoog: 80, v: true, slag: 0.55, tempo: 10 },
};
/** Trekvogels en ganzen zijn er niet het hele jaar; dan vliegen er gewone vogels. */
export function vogelNu(naam, seizoen) {
  if (naam === 'kraanvogel') return seizoen === 'lente' || seizoen === 'herfst' ? naam : 'kraai';
  if (naam === 'gans') return seizoen === 'zomer' ? 'kraai' : naam;
  if (naam === 'zwaluw' || naam === 'ooievaar') return seizoen === 'winter' ? 'kraai' : naam;
  return VOGELS[naam] ? naam : 'kraai';
}
export const vogelSoorten = Object.keys(VOGELS);
/**
 * Halve vogel: vleugel met een half lijf en een halve staart. Twee gespiegelde helften maken een vogel die kan
 * klappen.
 */
function vleugel(smal, breed) {
  // binnenvleugel, buitenvleugel met een knik, een half lijf en een halve staart
  const a = smal ? 0.09 : breed ? 0.21 : 0.15,
    p = [
      [0, 0, a],
      [0, 0, -a],
      [0.24, 0.025, 0.06 - a],
      [0, 0, a],
      [0.24, 0.025, 0.06 - a],
      [0.22, 0.025, a + 0.03],
      [0.22, 0.025, a + 0.03],
      [0.24, 0.025, 0.06 - a],
      [0.46, 0.01, breed ? 0.1 : 0.15],
      [0, -0.02, -0.3],
      [0.035, 0, 0],
      [0, 0.02, 0.12],
      [0, 0, 0.1],
      [0.07, 0, 0.38],
      [0, 0, 0.36],
    ].flat(),
    g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  g.computeVertexNormals();
  return g;
}
const o = new T.Object3D();
/** Een groep vogels van één soort, met de manier van vliegen die erbij hoort. */
export class Vogels {
  constructor(naam, vast, toeval) {
    const s = (this.s = VOGELS[naam]);
    this.naam = naam;
    this.toeval = toeval;
    const mat = new T.MeshBasicMaterial({ color: '#' + s.kleur, side: T.DoubleSide }),
      geo = vleugel(s.smal, s.maat > 2.4 && !s.v);
    this.deel = [vast(geo, mat, s.n), vast(geo, mat, s.n)];
    this.rij = Array.from({ length: s.n }, (_, i) => {
      const r = toeval(i * 91 + 5),
        los = s.n > 10 ? 9 : 26;
      return {
        zwerm: s.n > 10 ? i % 2 : 0,
        x: (r() - 0.5) * los,
        y: r() * (s.n > 10 ? 4 : 14),
        z: (r() - 0.5) * los,
        f: r() * TAU,
        v: (7 + r() * 2.4) / Math.sqrt(s.maat / 1.5),
        i,
      };
    });
  }
  /** Zet de vogels op hun plek voor tijd t. Er wordt niets onthouden: de plek volgt uit de tijd en de afstand. */
  beweeg(t, d, env, W, aan) {
    for (const m of this.deel) m.visible = aan;
    if (!aan) return;
    const s = this.s;
    for (const v of this.rij) {
      let x, y, z, kijk;
      if (s.v) {
        // elke twee kilometer trekt er een V schuin over de weg; één poot is wat langer dan de andere
        const deel = Math.floor(d / 1900),
          r = this.toeval(deel * 311 + 7),
          at = env.posAt(Math.min(W.length, deel * 1900 + 700)),
          richting = r() * TAU,
          langs = ((t * s.tempo + r() * 900) % 1300) - 650,
          kant = v.i % 2 ? 1 : -1,
          rang = Math.ceil(v.i / 2) + (kant > 0 ? 0 : 0.15 * v.i),
          a = langs - rang * 0.95 * s.maat,
          b = kant * rang * 0.62 * s.maat;
        kijk = richting;
        x = at.x - Math.sin(richting) * a + Math.cos(richting) * b;
        z = at.z - Math.cos(richting) * a - Math.sin(richting) * b;
        y = at.y + s.hoog + r() * 25 + Math.sin(t * 0.5 + v.f) * 0.7;
      } else {
        const deel = Math.floor((d + v.zwerm * 260) / 520),
          r = this.toeval(deel * 311 + v.zwerm * 97),
          at = env.posAt(Math.min(W.length, deel * 520 + 330 - v.zwerm * 130)),
          R = s.straal * (0.8 + r() * 0.75),
          om = v.zwerm ? -1 : 1,
          // roofvogels cirkelen ieder voor zich, een zwerm blijft bij elkaar
          w = t * s.tempo * om + r() * TAU + (s.n > 10 ? 0 : v.f);
        x = at.x + Math.cos(w) * R + v.x;
        z = at.z + Math.sin(w) * R + v.z;
        y = at.y + s.hoog + r() * 16 + v.y + Math.sin(t * 0.6 + v.f) * 1.2;
        kijk = Math.atan2(Math.sin(w) * om, -Math.cos(w) * om);
      }
      const golf = Math.sin(t * v.v + v.f) * (Math.sin(t * 0.8 + v.f) > 1 - 2 * s.slag ? 0.75 : 0.1),
        slag = golf + (s.slag < 0.1 ? 0.16 : 0),
        helt = s.v ? 0 : s.slag < 0.1 ? 0.28 * (v.zwerm ? -1 : 1) : 0;
      for (const k of [0, 1]) {
        o.position.set(x, y, z);
        // de rechtervleugel is de linker in spiegelbeeld
        o.rotation.set(0, kijk, (k ? -slag : slag) + helt, 'YXZ');
        o.scale.set(k ? -s.maat : s.maat, s.maat, s.maat);
        o.updateMatrix();
        this.deel[k].setMatrixAt(v.i, o.matrix);
      }
      this.midden = [x, y, z].map(Math.round);
    }
    for (const m of this.deel) m.instanceMatrix.needsUpdate = true;
  }
}
