// De vlag van het land waar je rijdt (15.15). Het model vlaggenmast.glb heeft een Nederlandse vlag, en die wapperde daardoor ook
// in Duitsland. De speler weeft hier een nieuw doek in de kleuren van het land, dus ook in werelden die al gebouwd zijn.
// Alleen vlaggen die uit banen of een kruis bestaan; een wapen op de vlag (Spanje, Portugal) laten we weg.

// liggend: van boven naar beneden, staand: van de mast af; [deel van de vlag, kleur]
const liggend = (...b) => ({ soort: 'liggend', b }),
  staand = (...b) => ({ soort: 'staand', b }),
  gelijk = (f, ...k) => f(...k.map(q => [1, q])),
  kruis = (grond, kleur, rand) => ({ soort: 'noords', grond, kleur, rand });
export const VLAGGEN = {
  NLD: gelijk(liggend, 'AD1D2D', 'F7F6F2', '1E4785'),
  DEU: gelijk(liggend, '1B1A1C', 'C8102E', 'F0B400'),
  BEL: gelijk(staand, '1B1A1C', 'F2C81E', 'D2202E'),
  LUX: gelijk(liggend, 'D7222F', 'F7F6F2', '37A0DA'),
  FRA: gelijk(staand, '1F3A7D', 'F7F6F2', 'D2202E'),
  MCO: gelijk(liggend, 'C8102E', 'F7F6F2'),
  ITA: gelijk(staand, '1F8A48', 'F7F6F2', 'C9252F'),
  SMR: gelijk(liggend, 'F7F6F2', '5BA6D6'),
  ESP: liggend([1, 'B3161F'], [2, 'F0B90B'], [1, 'B3161F']),
  PRT: staand([2, '12633A'], [3, 'CF1F25']),
  AUT: gelijk(liggend, 'C8202F', 'F7F6F2', 'C8202F'),
  CHE: { soort: 'plus', grond: 'CF1A22', kleur: 'F7F6F2' },
  LIE: gelijk(liggend, '1B3F8B', 'C8202F'),
  AND: gelijk(staand, '1F3A7D', 'F2C81E', 'C9252F'),
  GBR: { soort: 'union' },
  IRL: gelijk(staand, '1F8A55', 'F7F6F2', 'E8872E'),
  DNK: kruis('C2202F', 'F7F6F2'),
  SWE: kruis('1B5C94', 'F2C41E'),
  NOR: kruis('B9202F', '1C2F5F', 'F7F6F2'),
  FIN: kruis('F7F6F2', '1C3F7D'),
  ISL: kruis('1C4A8C', 'C9252F', 'F7F6F2'),
  FRO: kruis('F7F6F2', 'C9252F', '1C5FA8'),
  POL: gelijk(liggend, 'F7F6F2', 'CB1F3A'),
  CZE: { soort: 'driehoek', b: [[1, 'F7F6F2'], [1, 'C8202F']], kleur: '1E4785' }, // prettier-ignore
  SVK: gelijk(liggend, 'F7F6F2', '1E4F96', 'C8202F'),
  SVN: gelijk(liggend, 'F7F6F2', '1E4F96', 'C8202F'),
  HRV: gelijk(liggend, 'C8202F', 'F7F6F2', '1E3F85'),
  HUN: gelijk(liggend, 'C22B3B', 'F7F6F2', '3C6E4C'),
  ROU: gelijk(staand, '1E3F85', 'F2C81E', 'C9252F'),
  BGR: gelijk(liggend, 'F7F6F2', '1F8A66', 'C9252F'),
  EST: gelijk(liggend, '2F74B8', '1B1A1C', 'F7F6F2'),
  LVA: liggend([2, '8E2436'], [1, 'F7F6F2'], [2, '8E2436']),
  LTU: gelijk(liggend, 'EDB51E', '1D6B44', 'B9252F'),
};
const ANDERS = gelijk(liggend, '1F3F8F'); // land onbekend: een effen blauw doek

const baan = (b, t) => {
  let q = t * b.reduce((s, [deel]) => s + deel, 0);
  for (const [deel, kleur] of b) if ((q -= deel) < 1e-6) return kleur;
  return b.at(-1)[1];
};
/** Kleur (hex) van de vlag op u (0 = mast, 1 = uiteinde) en v (0 = boven, 1 = onder). De vlag is 1,5 keer zo breed als hoog. */
export function vlagKleur(land, u, v) {
  const V = VLAGGEN[land] || ANDERS;
  if (V.soort === 'liggend') return baan(V.b, v);
  if (V.soort === 'staand') return baan(V.b, u);
  if (V.soort === 'driehoek') return u < 0.5 - Math.abs(v - 0.5) ? V.kleur : baan(V.b, v);
  const x = (u - 0.5) * 1.5,
    y = v - 0.5;
  if (V.soort === 'plus') {
    const a = Math.max(Math.abs(x), Math.abs(y)),
      b = Math.min(Math.abs(x), Math.abs(y));
    return a < 0.32 && b < 0.1 ? V.kleur : V.grond;
  }
  if (V.soort === 'noords') {
    const d = Math.min(Math.abs(u - 0.36) * 1.5, Math.abs(y));
    return d < (V.rand ? 0.07 : 0.1) ? V.kleur : V.rand && d < 0.13 ? V.rand : V.grond;
  }
  // Groot-Brittannië
  const recht = Math.min(Math.abs(x), Math.abs(y)),
    schuin = Math.abs(Math.abs(x) / 1.5 - Math.abs(y)) * 0.83;
  if (recht < 0.1) return 'C8202F';
  if (recht < 0.17) return 'F7F6F2';
  return schuin < 0.035 ? 'C8202F' : schuin < 0.1 ? 'F7F6F2' : '1F2F6B';
}
