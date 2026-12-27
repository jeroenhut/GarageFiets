// Welke bomen en planten horen bij een plek? Kiest op streek, hoogte en jaargetijde, met de gegevens uit streken.js.
import { STREKEN } from './streken.js';
import { floraOp } from './karakter.js';
// OSM species are authoritative. Infer unknown vegetation at local altitude.
const zones = {
  alpine: [
    ['beech', 'birch', 'beech'],
    ['spruce', 'fir', 'spruce'],
  ],
  north: [
    ['birch', 'birch', 'poplar'],
    ['spruce', 'pine', 'spruce'],
  ],
  south: [
    ['olive', 'oak', 'olive', 'plane'],
    ['pine', 'cypress', 'pine'],
  ],
  lake: [
    ['plane', 'oak', 'beech'],
    ['pine', 'fir', 'cypress'],
  ],
  coast: [
    ['oak', 'birch', 'poplar'],
    ['pine', 'pine', 'spruce'],
  ],
  central: [
    ['oak', 'beech', 'birch', 'poplar'],
    ['pine', 'spruce'],
  ],
};
/** Welke begroeiing hoort bij deze plek? Hangt af van streek, hoogte en breedtegraad. */
export function regionFor(w, relative = 0) {
  const style = (w.europa?.styles || []).join(' ');
  const height = (w.origin?.ele ?? 0) + relative;
  if (height >= 1100 || (/Alpen|hoogland/i.test(style) && (w.europa.styles.length === 1 || height >= 720)))
    return 'alpine';
  if (w.lario) return 'lake';
  if (/Scandin|Baltisch|Noord-Europa/i.test(style)) return 'north';
  if (/Iberisch|Middellandse Zee|Adriatische|Egeïsche|Mediter|Zuid-Itali/i.test(style) || w.origin?.lat < 43)
    return 'south';
  if (/Noordzeekust|Atlantisch|Britse/i.test(style)) return 'coast';
  return 'central';
}
/**
 * Begroeiing van de streek op deze plek (streken.js), of null: dan gelden de grove mengsels hierboven.
 * deel: 0 tot 1 langs de route, voor een rit door meer dan een streek. relatief: hoogte boven het begin van de route.
 */
export function streekOp(w, deel = 0, relatief = 0) {
  if (!w?.europa || w.lario) return null;
  if (w.karakter?.flora) return floraOp(w.karakter, (w.origin?.ele ?? 0) + relatief); // eigen gebied (karakter.json)
  const traject = w.europa.traject,
    namen = w.europa.styles || [];
  let naam = traject ? traject[0]?.[1] : namen.length === 1 ? namen[0] : null; // oude wereld: alleen als er één streek is
  for (const [van, n] of traject || []) if (van <= deel) naam = n;
  if (naam && !/Scandin/.test(naam) && (w.origin?.ele ?? 0) + relatief >= 1100) naam = 'Alpen en hoogland';
  return STREKEN[naam] || null;
}
/** Alle streken waar de route doorheen kan komen. */
export function strekenVan(w) {
  if (w.karakter?.flora && w.europa && !w.lario) {
    // alleen de hoogtes waar je langs komt, en wat je daarvandaan ziet liggen
    const y = w.route?.y || [0],
      laag = y.reduce((a, b) => Math.min(a, b), Infinity) + (w.origin?.ele ?? 0) - 150,
      hoog = y.reduce((a, b) => Math.max(a, b), -Infinity) + (w.origin?.ele ?? 0) + 350;
    return w.karakter.flora.filter(([tot], i, r) => tot > laag && (i ? r[i - 1][0] : -1e9) < hoog).map(f => f[1]);
  }
  const t = w.europa?.traject || [[0]];
  return [...new Set([...t.map(([d]) => streekOp(w, d)), streekOp(w, 0, 2000), streekOp(w, 0, -2000)])].filter(Boolean);
}
const NAALD = ['spruce', 'fir', 'pine', 'cypress', 'lork', 'parasolden', 'canarischeden'],
  ELDERS = { waterkant: 0.5, laan: 0.5, vochtig: 0.8 }, // de speler weet niet waar het nat is of waar een laan staat
  mengsels = new Map();
/** [loofbomen, naaldbomen], elk een lijst waarin een soort vaker staat naarmate hij meer voorkomt. */
export function mixFor(w, y = 0, deel = 0) {
  const s = streekOp(w, deel, y),
    grof = zones[regionFor(w, y)];
  if (!s) return grof;
  if (w.karakter?.flora) {
    // een eigen gebied mengt geen soorten van elders bij: in het Canarische dennenbos staan alleen Canarische dennen
    if (!mengsels.has(s)) {
      const lijst = naald =>
        s.boom
          .filter(b => NAALD.includes(b[2]) === naald)
          .flatMap(b => Array(Math.max(1, Math.round((b[1] * (ELDERS[b[3]] || 1)) / 6))).fill(b[2]));
      const loof = lijst(false),
        naald = lijst(true);
      mengsels.set(s, [loof.length ? loof : naald, naald.length ? naald : grof[1]]);
    }
    return mengsels.get(s);
  }
  if (!mengsels.has(s))
    mengsels.set(
      s,
      grof.map((lijst, naald) => {
        const soorten = s.boom.filter(b => NAALD.includes(b[2]) === !!naald),
          uit = soorten.flatMap(b => Array(Math.max(1, Math.round((b[1] * (ELDERS[b[3]] || 1)) / 6))).fill(b[2]));
        // Eén soort is geen bos: aanvullen met het grove mengsel
        return new Set(uit).size > 1 ? uit : [...uit, ...lijst.flatMap(k => [k, k])];
      })
    );
  return mengsels.get(s);
}
const MAANDEN = { lente: [3, 4, 5], zomer: [6, 7, 8], herfst: [9, 10, 11], winter: [12, 1, 2] };
/** Hoeveel van dit seizoen bloeit de plant? 0 tot 1 */
export const bloeit = (maanden, seizoen) => MAANDEN[seizoen].filter(m => maanden.includes(m)).length / 3;

/**
 * Bloemenvlekken voor de berm in de vorm [kans, dichtheid, {plant: aandeel}]. Gras houdt de boventoon; paars en roze blijven
 * een accent en soorten van bos, kust of nat land komen minder vaak voor, want die plekken kent de speler niet.
 */
export function bermVlekken(s, seizoen) {
  const gras = s.berm.find(p => p[2] === 'pluim')[0];
  if (seizoen === 'winter') return [[1, 0.25, { [gras]: 1 }]];
  const plek = { kust: 0, bosrand: 0.5, loofrand: 0.4, vochtig: 0.8, rots: 0.8 },
    uit = [];
  let som = 0;
  for (const [naam, aandeel, vorm, groei] of s.berm) {
    if (vorm === 'pluim') continue;
    const plant = s.berm.find(p => p[0] === naam),
      kans = (aandeel / 100) * (plek[groei] ?? 1) * (fel(plant[7]) ? 0.4 : 1) * bloeit(plant[8], seizoen) * 1.15;
    if (kans < 0.01) continue;
    som += kans;
    uit.push([kans, 0.8, { [naam]: 6, [gras]: 3 }]);
  }
  const rest = Math.max(0.3, 1 - som),
    mee = Object.fromEntries(uit.map(([kans, , m]) => [Object.keys(m)[0], kans * 6]));
  return [...uit.map(([k, d, m]) => [(k * (1 - rest)) / som, d, m]), [rest, 0.62, { [gras]: 7, ...mee }]];
}
/** Paars, roze of magenta? */
function fel(hex) {
  const [r, g, b] = [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
  return b > g * 1.15 && r > g * 0.95 && Math.max(r, b) - g > 45;
}
/** Kleurfactor voor gras en grond ten opzichte van zomergras in de Lage Landen, waar de grondkleuren op gemaakt zijn. */
export function grasTint(s, seizoen, kracht = 0.52) {
  const kleur = hex => [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16)),
    basis = kleur(STREKEN['Lage Landen'].gras.zomer);
  return kleur(s.gras[seizoen]).map((v, i) => 1 + kracht * (v / basis[i] - 1));
}
