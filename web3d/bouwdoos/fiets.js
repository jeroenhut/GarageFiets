// Zelfstandige passanten. +Z vooruit, Y omhoog. Draaipunten volgens Soort.zet in leven.js.
// De speler houdt zijn eigen Cube, skelet en kledingmeshes. tenue() geeft optionele kleuren.
import { Bouw, staal, ijzer, zink, licht, band, rood, Z, pi } from './vorm.js';
const KITS = {
  veld: [0x527958, 0xf2bc5d, 0x24352e, licht, 'band'],
  dijk: [0x187883, 0xbce0d4, 0x1d2b37, 0x254652, 'strepen'],
  sprint: [0xc84426, 0xffd96d, 0x232231, licht, 'baan'],
  violet: [0x705583, 0xd1a9c1, 0x251e38, 0x272838, 'band'],
  regen: [0xe8b934, 0x342e23, 0x263244, 0x43535c, 'regen'],
  club: [0xf6ebdf, 0xb82e36, 0x22334b, 0xb82e36, 'strepen'],
  post: [0xc75b2e, 0x263740, 0x343938, 0xf0af42, 'hesje'],
  woonwerk: [0x384c61, 0xafca5a, 0x323234, licht, 'hesje'],
  reis: [0x99473c, 0xdbc699, 0x3c393b, 0x633f3d, 'baan'],
  vorst: [0x11364b, 0x53c2cc, 0x1f292e, 0xf7eedd, 'regen'],
  kust: [0x382d51, 0xf29981, 0x221f2f, licht, 'baan'],
  heuvel: [0x2d5a92, 0xffc247, 0x243048, 0x25376a, 'strepen'],
};
export function tenue(naam, seizoen = 'zomer') {
  const [jersey, jersey2, shorts, helmet] = KITS[naam].slice(0, 4).map(n => '#' + n.toString(16).padStart(6, '0'));
  return { jersey, jersey2, shorts, helmet, seizoen };
}
const types = {
  race: [0.545, 0.0145, 0.202, 0.946, 9.3],
  gravel: [0.574, 0.022, 0.236, 0.974, 7.6],
  stad: [0.592, 0.023, 0.264, 1.108, 4.7],
  toer: [0.581, 0.022, 0.28, 1.026, 5.9],
  elektrisch: [0.593, 0.026, 0.267, 1.084, 6.1],
  mtb: [0.622, 0.034, 0.349, 0.989, 6.7],
  koerier: [0.638, 0.026, 0.284, 1.061, 4.9],
  tijdrit: [0.565, 0.014, 0.101, 0.928, 10.2],
};
const r = 0.34,
  zA = -0.484,
  trap = [0, 0.298, 0],
  heup = [0.094, 0.972, -0.212];
/** Maten van het frame per soort fiets. */
function geometrie(o) {
  const [voor, dikte, breed, y, v] = types[o.fiets];
  return {
    voor,
    dikte,
    breed,
    y,
    v,
    stuur:
      o.fiets === 'tijdrit'
        ? 0.632
        : o.fiets === 'race' || o.fiets === 'gravel'
          ? 0.516
          : o.fiets === 'mtb'
            ? 0.442
            : 0.325,
  };
}
/** Draaipunten van benen en trapas, zodat leven.js de fietser kan laten trappen. */
export function scharnieren(o) {
  const { voor, v } = geometrie(o);
  return {
    soort: 'fietser',
    schaal: o.maat,
    v,
    dij: 0.454,
    scheen: 0.447,
    heup,
    trap: [0.102, trap[1], 0],
    crank: 0.17,
    r,
    plek: {
      wiel: [
        [0, r, voor],
        [0, r, zA],
      ],
      crank: [trap],
    },
  };
}
/** Bouwt het frame met alles wat erop zit. */
function fiets(b, o) {
  const k = o.lak,
    f = o.fiets,
    { voor: z, y, breed: w, stuur: d } = geometrie(o),
    laag = ['stad', 'elektrisch'].includes(f),
    race = ['race', 'gravel', 'tijdrit'].includes(f);
  const a = [0, 0.797, -0.168],
    h = [0, 0.812, z - 0.136],
    u = [0, 0.645, z - 0.088];
  b.deel('frame');
  b.buis(k, trap, a, 0.022, 7, 0.017);
  b.buis(k, trap, u, f === 'elektrisch' ? 0.049 : f === 'tijdrit' ? 0.041 : 0.029, 7, 0.021);
  b.buis(k, u, h, 0.027);
  if (!laag) b.buis(k, f === 'mtb' ? [0, 0.681, -0.122] : a, h, 0.018, 7, 0.021);
  else
    b.lijn(
      k,
      [
        [0, 0.472, -0.058],
        [0, 0.49, 0.136],
        [0, 0.711, z - 0.11],
      ],
      0.017
    );
  b.buis(ijzer, a, [0, 0.929, -0.217], 0.016);
  b.bol(band, 0, 0.926, -0.212, 0.079, 0.03, 0.144, 9);
  for (const s of Z) {
    const as = [s * 0.063, r, zA];
    b.buis(k, [s * 0.058, trap[1], 0], as, 0.013, 6);
    b.buis(k, [s * 0.012, 0.746, -0.147], as, 0.009, 5);
    b.buis(k, [s * 0.023, u[1], u[2]], [s * 0.058, r, z], f === 'mtb' ? 0.026 : 0.014);
    if (f === 'mtb') b.buis(zink, [s * 0.034, 0.59, z - 0.075], [s * 0.043, 0.482, z - 0.042], 0.027);
    b.buis(zink, [0.074, r + s * 0.035, zA], [0.074, trap[1] + s * 0.086, 0], 0.004, 4);
  }
  if (race || f === 'mtb') {
    b.deel('bidon');
    b.buis(licht, [0, 0.464, 0.109], [0, 0.627, -0.012], 0.037, 7);
    b.buis(rood, [0, 0.62, -0.005], [0, 0.651, -0.027], 0.028, 6, 0.015);
  }
  b.deel('cockpit');
  const kop = [0, y, z - 0.154];
  b.buis(ijzer, h, kop, 0.016);
  if (race && f !== 'tijdrit') {
    b.buis(ijzer, kop, [0, y, d - 0.082], 0.015);
    for (const s of Z) {
      b.lijn(
        band,
        [
          [0, y, d - 0.082],
          [s * w, y, d - 0.082],
          [s * w, y, d],
          [s * w, y - 0.053, d + 0.042],
          [s * w, y - 0.121, d - 0.023],
          [s * (w + 0.019), y - 0.132, d - 0.112],
        ],
        0.014
      );
      b.buis(band, [s * w, y, d], [s * w, y + 0.053, d + 0.021], 0.019);
    }
  } else {
    b.buis(staal, kop, [0, y, d], 0.015);
    for (const s of Z) {
      if (f === 'tijdrit')
        b.lijn(ijzer, [kop, [s * w, y, z - 0.124], [s * w, y, d], [s * w, y + 0.079, d + 0.052]], 0.015);
      else b.lijn(band, [kop, [s * w * 0.49, y, d + 0.046], [s * w, y, d]], 0.016);
    }
  }
  if (!race && f !== 'mtb') {
    b.deel('spatborden');
    for (const p of [z, zA])
      b.lijn(
        ijzer,
        Array.from({ length: 10 }, (_, i) => [
          0,
          r + 0.362 * Math.sin(0.28 + i * 0.287),
          p + 0.362 * Math.cos(0.28 + i * 0.287),
        ]),
        0.014,
        5
      );
    b.bol(licht, 0, 0.779, z - 0.039, 0.041, 0.046, 0.048, 6);
    b.blok(rood, 0, 0.635, zA - 0.24, 0.08, 0.032, 0.037);
    for (const s of Z) b.buis(staal, [s * 0.063, r, zA], [s * 0.071, 0.736, zA - 0.122], 0.009, 4);
    b.blok(staal, 0, 0.741, zA - 0.059, 0.175, 0.023, 0.405);
  }
  if (o.bagage) {
    b.deel('bagage');
    if (o.bagage === 'tassen') {
      for (const s of Z) {
        b.blok(o.tas, s * 0.145, 0.579, zA - 0.081, 0.127, 0.319, 0.316);
        b.blok(band, s * 0.145, 0.69, zA - 0.081, 0.136, 0.056, 0.329);
        b.blok(licht, s * 0.145, 0.574, zA - 0.245, 0.1, 0.036, 0.014);
      }
    } else if (o.bagage === 'krat') {
      b.blok(ijzer, 0, 0.741, z + 0.012, 0.394, 0.033, 0.331);
      for (const s of Z) {
        b.blok(o.tas, 0.186 * s, 0.856, z + 0.012, 0.024, 0.219, 0.33);
        b.blok(o.tas, 0, 0.856, z + 0.169 * s, 0.393, 0.219, 0.027);
      }
      b.buis(staal, [0, 0.744, z], [0, 0.647, z - 0.089], 0.013);
    } else {
      b.buis(o.tas, [0, 0.892, -0.286], [0, 0.841, -0.531], 0.068, 7, 0.054);
      b.buis(staal, [0, 0.838, -0.172], [0, 0.847, -0.375], 0.014);
    }
  }
}
/** Wiel met band, velg en spaken. Een los deel, omdat het draait. */
function wiel(b, o, naam = 'wiel') {
  const { dikte: d } = geometrie(o),
    aero = o.fiets === 'tijdrit',
    n = b.klein ? 15 : 24;
  b.deel(naam);
  b.ring(band, [0, 0, 0], r - d, d, 'x', n, 6);
  if (aero) b.ring(ijzer, [0, 0, 0], r - 0.057, 0.036, 'x', n, 5);
  else b.ring(o.fiets === 'race' ? staal : zink, [0, 0, 0], r - 2 * d - 0.004, 0.009, 'x', n, 4);
  b.buis(ijzer, [-0.052, 0, 0], [0.052, 0, 0], 0.021, 7);
  const count = b.klein ? 6 : aero ? 8 : 14;
  for (let i = 0; i < count; i++) {
    const a = (2 * pi * i) / count;
    b.buis(staal, [0.025 * (-1) ** i, 0, 0], [0, (r - 2 * d) * Math.sin(a), (r - 2 * d) * Math.cos(a)], 0.0026, 3);
  }
  if (!b.klein) b.ring(zink, [-0.037, 0, 0], 0.067, 0.01, 'x', 12, 4);
}
function crank(b) {
  b.deel('crank');
  b.ring(ijzer, [0.074, 0, 0], 0.082, 0.011, 'x', 18, 5);
  for (const s of Z) {
    b.buis(staal, [s * 0.073, 0, 0], [s * 0.082, -0.17 * s, 0], 0.013);
    b.blok(band, s * 0.115, -0.17 * s, 0, 0.077, 0.014, 0.065);
  }
}
/** Bouwt het bovenlijf in de houding die bij de fiets past. */
function fietser(b, o) {
  const { stuur: z, y, breed: w } = geometrie(o),
    race = ['race', 'tijdrit', 'gravel'].includes(o.fiets),
    recht = ['stad', 'elektrisch', 'koerier'].includes(o.fiets);
  const [trui, accent, broek, helm, patroon] = KITS[o.kleding],
    huid = o.huid;
  const dy = recht ? 0.485 : o.fiets === 'tijdrit' ? 0.196 : race ? 0.32 : 0.393,
    dz = Math.sqrt(0.52 ** 2 - dy ** 2);
  const sy = heup[1] + dy,
    sz = heup[2] + dz,
    dik = o.lang ? 0.011 : 0;
  const romp = (u, j, x, r) => [
    x * Math.cos((j * pi) / 6),
    heup[1] + dy * u + (dz / 0.52) * r * Math.sin((j * pi) / 6),
    heup[2] + dz * u - (dy / 0.52) * r * Math.sin((j * pi) / 6),
  ];
  const lagen = [
    [0, 0.141, 0.116],
    [0.19, 0.15, 0.117],
    [0.242, 0.143, 0.115],
    [0.41, 0.138, 0.101],
    [0.53, 0.145, 0.105],
    [0.65, 0.161, 0.115],
    [0.72, 0.17, 0.118],
    [0.78, 0.174, 0.113],
    [0.918, 0.179, 0.104],
    [1.067, 0.108, 0.073],
  ];
  const deel = (i, j) => romp(lagen[i][0], j, lagen[i][1] * o.breed + dik, lagen[i][2] + dik);
  b.deel('shirt');
  for (let i = 0; i < lagen.length - 1; i++)
    for (let j = 0; j < 12; j++) {
      const streep =
        patroon === 'strepen'
          ? [2, 4, 6].includes(i)
          : patroon === 'band'
            ? [4, 5].includes(i)
            : patroon === 'baan'
              ? [1, 7].includes(i)
              : patroon === 'hesje'
                ? [1, 6].includes(i)
                : i === 6;
      b.vlak(i === 0 ? broek : streep ? accent : trui, deel(i, j), deel(i, j + 1), deel(i + 1, j + 1), deel(i + 1, j));
    }
  b.deel('broek');
  b.bol(broek, 0, 0.988, -0.22, 0.164 * o.breed, 0.119, 0.14, 10);
  for (const s of Z) {
    const a = [s * 0.169 * o.breed, sy - 0.033, sz - 0.031],
      h = [s * w, y + 0.017, z],
      mid = [(s * (0.196 * o.breed + w)) / 2, (sy + y) * 0.5 - 0.087, (sz + z) * 0.5 - 0.077];
    b.deel('mouwen');
    b.bol(trui, ...a, 0.067, 0.067, 0.073);
    b.buis(trui, a, mid, 0.059 + dik, 8, 0.041 + dik);
    b.buis(o.lang ? trui : huid, mid, h, 0.045 + dik, 7, 0.027 + dik);
    b.buis(
      accent,
      mid,
      mid.map((v, i) => 0.84 * v + 0.16 * a[i]),
      0.045 + dik,
      7,
      0.048 + dik
    );
    b.bol(band, ...h, 0.034, 0.04, 0.05);
  }
  b.deel('hoofd');
  const Y = sy + 0.161,
    D = sz + (recht ? 0.049 : 0.14);
  b.buis(huid, [0, sy, sz], [0, Y - 0.039, D - 0.017], 0.067);
  b.bol(huid, 0, Y, D, 0.092, 0.121, 0.102, 10, [0.21, 0, 0]);
  b.bol(huid, 0, Y - 0.024, D + 0.092, 0.019, 0.027, 0.026, 6);
  b.bol(0x392722, 0, Y + 0.008, D - 0.049, 0.095, 0.102, 0.087);
  for (const s of Z) b.bol(huid, s * 0.087, Y, D - 0.008, 0.018, 0.028, 0.021, 6);
  if (o.staart) b.buis(0x48322a, [0, Y + 0.03, D - 0.119], [0, Y - 0.093, D - 0.222], 0.047, 7, 0.024);
  b.deel('bril');
  b.bol(0x203545, 0, Y + 0.017, D + 0.072, 0.105, 0.034, 0.049, 9);
  b.deel('helm');
  b.bol(helm, 0, Y + 0.089, D - 0.008, 0.115, 0.087, 0.15, 11, [0.077, 0, 0]);
  if (!b.klein)
    for (const s of [-1, 0, 1]) b.bol(ijzer, 0.057 * s, Y + 0.167 - s * s * 0.009, D, 0.013, 0.012, 0.065, 7);
  for (const s of Z)
    b.lijn(
      ijzer,
      [
        [s * 0.093, Y + 0.077, D + 0.058],
        [s * 0.091, Y - 0.053, D],
        [s * 0.06, Y - 0.098, D + 0.055],
      ],
      0.006,
      4
    );
}
/** Boven- en onderbeen als losse delen, omdat ze bewegen. */
function been(b, o) {
  const [trui, accent, broek] = KITS[o.kleding];
  b.deel('dij');
  b.buis(broek, [0, 0, 0], [0, -0.303, 0], 0.092, 9, 0.068);
  b.buis(accent, [0, -0.288, 0], [0, -0.32, 0], 0.071, 9, 0.068);
  b.buis(o.lang ? broek : o.huid, [0, -0.32, 0], [0, -0.455, 0], 0.067, 9, 0.051);
  b.bol(o.lang ? broek : o.huid, 0, -0.45, 0, 0.051, 0.056, 0.056);
  b.deel('scheen');
  b.buis(o.lang ? broek : o.huid, [0, 0, 0], [0, -0.132, -0.016], 0.051, 8, 0.058);
  b.buis(o.lang ? broek : o.huid, [0, -0.131, -0.016], [0, -0.263, 0], 0.058, 8, 0.038);
  b.buis(o.lang ? broek : licht, [0, -0.259, 0], [0, -0.447, 0], 0.04, 8, 0.03);
  b.buis(trui, [0, -0.267, 0], [0, -0.292, 0], 0.042, 8);
  b.bol(o.lang ? ijzer : licht, 0, -0.448, 0.04, 0.047, 0.045, 0.128, 9);
  b.blok(band, 0, -0.481, 0.045, 0.072, 0.016, 0.2);
}
// Onderdelen op hun lokale oorsprong. Het loopwerk maakt per frame de 2 knieën en pedalen.
export function bewegend(o, klein = false, losseKleding = false) {
  const lijf = new Bouw(klein),
    los = new Bouw(klein);
  fiets(lijf, o);
  fietser(lijf, o);
  wiel(los, o);
  crank(los);
  been(los, o);
  return {
    ...scharnieren(o),
    ...(losseKleding ? { kleding: lijf.samen(true) } : {}),
    delen: { lijf: lijf.samen().vast, ...los.samen(true) },
  };
}
/** Meldt fietsen en fietsers aan bij de catalogus. */
export function fietsen(reg) {
  for (const [fiets, lak, bagage] of [
    ['race', 0xc4432c],
    ['gravel', 0x678575, 'rol'],
    ['mtb', 0xd1a843],
    ['stad', 0x31535a, 'krat'],
    ['elektrisch', 0x883626, 'tassen'],
    ['toer', 0x265079, 'tassen'],
    ['koerier', 0x477145, 'krat'],
    ['tijdrit', 0x223842],
  ]) {
    const opties = { fiets, lak, bagage: bagage || null, tas: 0x9b622f };
    reg('fiets', 'fiets_' + fiets, opties, (b, o) => {
      fietsModel(b, o);
      for (const z of [zA, geometrie(o).voor])
        b.lokaal([0, r, z], 0, t => wiel(t, o, z < 0 ? 'achterwiel' : 'voorwiel'));
      b.lokaal(trap, 0, crank);
    });
  }
  const namen = Object.keys(KITS),
    soorten = [
      'mtb',
      'toer',
      'race',
      'gravel',
      'stad',
      'race',
      'koerier',
      'elektrisch',
      'toer',
      'gravel',
      'tijdrit',
      'race',
    ];
  // Per tenue een zomers of lang pak, met verwisselbare fiets, helm en bagage.
  for (let i = 0; i < namen.length; i++)
    for (const lang of [false, true]) {
      const fiets = soorten[i],
        kleding = namen[i];
      const breed = [0.91, 1, 0.95, 1.04][i % 4];
      const opties = {
        fiets,
        kleding,
        lang,
        breed,
        maat: [0.964, 1.025, 1, 0.98][i % 4],
        lak: [0x32908b, 0xe4d590, 0xa2463a, 0x34506b, 0xbec5ba][i % 5],
        staart: [1, 3, 7, 10].includes(i),
        huid: [0xb27351, 0xe3aa84, 0xd79c73, 0x86543a, 0xf0bc8b][i % 5],
        bagage: { koerier: 'krat', elektrisch: 'tassen', gravel: 'rol', toer: 'tassen' }[fiets] || null,
        tas: i % 2 ? 0xa66036 : 0x415041,
      };
      reg('fietser', 'rijder_' + kleding + (lang ? '_lang' : '_kort'), opties, null);
    }
}
const fietsModel = fiets;
