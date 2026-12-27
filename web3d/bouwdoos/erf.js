// Modellen voor tuin en erf: hekken, muren, perken, terrassen, kassen en schuurtjes. Gereedschap: vorm.js.
import { staal, ijzer, zink, licht, hout, eik, rood, blad, mos, Z, pi } from './vorm.js';

const baksteen = 0xa3654c,
  kalk = 0xd4c4a4,
  lei = 0x5e635d,
  grijs = 0x928879,
  groen = 0x2b504a;
function penant(b, x, h, k, d) {
  b.blok(k, x, h / 2 - 0.055, 0, d, h + 0.11, d);
  b.blok(k === baksteen ? kalk : lei, x, h + 0.037, 0, d + 0.066, 0.074, d + 0.066);
}
/** Hek, muur of poort, in vakken van twee meter die op elkaar aansluiten. */
function hek(b, naam, k, h, vakken = 1) {
  // Basismodule 2 m. Aan de rechterkant begint het volgende vak. Korte poorten hebben twee stijlen.
  const muur = ['metsel', 'stapel', 'pleister', 'korf', 'siermuur'].includes(naam),
    poort = naam.startsWith('poort'),
    paal = muur ? 0.22 : poort ? 0.115 : 0.078;
  b.deel('staanders');
  if (muur) penant(b, -1, h + 0.08, k, paal);
  else {
    for (const x of poort ? [-0.94, 0.94] : [-0.96]) {
      b.blok(k, x, h / 2 - 0.038, 0, paal, h + 0.204, paal);
      b.blok(k === ijzer ? staal : lei, x, h + 0.087, 0, paal + 0.017, 0.044, paal + 0.017);
    }
  }
  b.deel('vulling');
  if (muur) {
    const hoog = naam === 'siermuur' ? 0.42 : h;
    b.blok(k, 0, hoog / 2 - 0.09, 0, 2, hoog + 0.18, 0.176);
    b.blok(naam === 'pleister' ? baksteen : kalk, 0, hoog + 0.028, 0, 2, 0.056, 0.218);
    if (!b.klein && ['stapel', 'metsel', 'korf'].includes(naam)) {
      const n = naam === 'metsel' ? 5 : 4,
        m = naam === 'metsel' ? 7 : 5;
      for (let i = 0; i < n; i++)
        for (let j = 0; j < m - 1; j++) {
          const x = -0.84 + ((j + 0.53 + 0.44 * (i % 2)) * 1.76) / (m - 1);
          const c = naam === 'metsel' ? [0x944f39, 0xad6a4e, 0x965840] : [0x887f73, 0xa69b85, 0xb0a491];
          b.blok(c[(i * 2 + j) % 3], x, (hoog * (i + 0.48)) / n, 0, 1.67 / (m - 1), (0.87 * hoog) / n, 0.198);
        }
      if (naam === 'korf') for (let i = -6; i <= 6; i++) b.blok(ijzer, i * 0.14, h / 2, 0, 0.014, h, 0.209);
    }
    if (naam !== 'siermuur') return;
  }
  if (naam === 'draad') {
    for (const y of [0.29, 0.68, 1.08]) b.blok(zink, 0, y, 0.048, 2, 0.014, 0.014);
    return;
  }
  if (naam === 'zweeds' || naam === 'rabat' || naam === 'lamel') {
    const n = b.klein ? 3 : vakken;
    for (let i = 0; i < n; i++)
      b.blok(
        i % 2 ? k : naam === 'zweeds' ? 0x953e2f : naam === 'rabat' ? 0x98633e : 0x5d5a50,
        0,
        ((i + 0.54) * h) / n,
        0.008,
        1.96,
        (h / n) * 0.92,
        0.048,
        naam === 'lamel' ? [0.22, 0, 0] : null
      );
    return;
  }
  const staalhek = ['spijl', 'siermuur', 'poort_ijzer'].includes(naam);
  const lo = muur ? 0.52 : 0.18,
    limit = poort ? 0.88 : 1,
    top = h - 0.13;
  for (const y of [lo, top]) b.blok(staalhek ? ijzer : k, 0, y, 0, limit * 2, staalhek ? 0.038 : 0.084, 0.048);
  if (['weide', 'kruis', 'poort_land'].includes(naam)) {
    b.blok(k, 0, (top + lo) * 0.5, 0.003, limit * 2, 0.074, 0.05);
    if (naam !== 'weide')
      for (const s of Z)
        b.lat(k, [-limit, s < 0 ? lo : top, s * 0.046], [limit, s < 0 ? top : lo, s * 0.046], 0.056, 0.032);
  } else {
    const n = b.klein ? Math.max(4, Math.round(vakken * 0.6)) : vakken;
    for (let i = 0; i < n; i++) {
      const x = limit * ((2 * (i + 0.5)) / n - 1),
        hh = h + (poort ? 0.21 * (1 - x * x) : naam === 'boog' ? -0.16 * (1 - x * x) : 0);
      if (staalhek) {
        b.blok(ijzer, x, (hh + lo) / 2 - 0.036, 0.028, 0.026, hh - lo + 0.092, 0.027);
        if (!b.klein) b.buis(ijzer, [x, hh, 0.028], [x, hh + 0.095, 0.028], 0.038, 4, 0.004);
      } else {
        const d = naam === 'schutting' ? 1.91 : 1.04;
        b.blok(
          i % 2 || naam !== 'schutting' ? k : 0xb07d55,
          x,
          hh / 2 + 0.02,
          0.048,
          (d * limit) / n,
          hh - 0.04,
          0.045
        );
        if (!b.klein && naam !== 'schutting')
          b.blok(k, x, hh, 0.048, (0.7 * limit) / n, (0.7 * limit) / n, 0.045, [0, 0, pi / 4]);
      }
    }
  }
  if (poort) {
    b.deel('beslag');
    for (const y of [lo, top]) b.blok(staal, -0.72, y, 0.085, 0.38, 0.042, 0.026);
    b.blok(zink, 0.79, h * 0.76, 0.096, 0.18, 0.042, 0.055);
  }
}
/** Eén plant voor in een bak of perk. */
function plant(b, x, y, z, r, soort) {
  const bloem = soort === 1 || soort === 2;
  if (soort === 3) {
    b.buis(hout, [x, y, z], [x, y + 2 * r, z], r * 0.115, 5);
    b.bol(mos, x, y + r * 2.35, z, 0.88 * r, 1.23 * r, 0.84 * r, 7);
  } else {
    b.bol(mos, x, y + 0.48 * r, z, 0.96 * r, 0.68 * r, 0.86 * r, 6);
    for (let i = 0; i < (b.klein ? 2 : 5); i++) {
      const u = x + Math.sin(i * 2.4) * r * 0.58,
        v = z + Math.cos(i * 2.4) * r * 0.6;
      b.bol(i % 2 ? blad : 0x809143, u, y + r * 0.73, v, 0.49 * r, r * (i % 2 ? 0.62 : 0.87), 0.48 * r, 5);
      if (bloem)
        b.bol(
          soort === 2 ? 0x9e85ba : i % 2 ? 0xca4630 : 0xffe6be,
          u,
          y + r * 1.41,
          v,
          0.29 * r,
          r * 0.29,
          0.28 * r,
          5
        );
    }
  }
}
/** Plantenbak of perk met planten. */
function bed(b, naam, k, vorm, hoog, soort) {
  const r = vorm === 'pot' ? 0.33 : vorm === 'bak' ? 0.27 : 0.38;
  b.deel('bak');
  if (vorm === 'pot') {
    b.buis(k, [0, 0, 0], [0, hoog, 0], 0.21, 10, 0.33);
    b.ring(k, [0, hoog, 0], 0.33, 0.038, 'y', 12, 4);
  } else {
    const breed = vorm === 'bak' ? 1.36 : 2.4;
    b.blok(k, 0, hoog / 2, 0, breed, hoog, 2 * r);
    for (const s of Z) b.blok(k, 0, hoog, s * r, breed + 0.04, 0.075, 0.075);
    for (const s of Z) b.blok(k, (s * breed) / 2, hoog, 0, 0.075, 0.075, 2 * r);
    b.blok(0x543a2a, 0, hoog + 0.01, 0, breed - 0.04, 0.025, 2 * r - 0.044);
  }
  b.deel('beplanting');
  const n = vorm === 'pot' ? 0 : 1;
  for (let i = -n; i <= n; i++) plant(b, i * r * 1.77, hoog, 0, r * (vorm === 'bed' ? 1.13 : 1), soort);
  if (naam === 'klimrek') {
    b.deel('trellis');
    for (let i = -4; i <= 4; i++) b.blok(eik, i * 0.155, 1, -0.28, 0.032, 2, 0.038);
    for (let i = 1; i <= 6; i++) b.blok(hout, 0, 0.35 + i * 0.25, -0.31, 1.4, 0.039, 0.037);
    for (const s of Z)
      for (let i = 0; i < 4; i++)
        plant(b, s * (0.42 + 0.1 * Math.sin(i * 2)), 0.73 + i * 0.31, -0.23, 0.17, i % 3 === 0 ? 1 : 0);
  }
}
function stoel(b, k, laag = false) {
  const h = laag ? 0.38 : 0.47;
  for (const s of Z) {
    b.lat(ijzer, [s * 0.2, 0, 0.21], [s * 0.2, h, -0.16], 0.034);
    b.lat(ijzer, [s * 0.2, 0, -0.21], [s * 0.2, h, 0.16], 0.034);
    b.lat(ijzer, [s * 0.2, h, -0.16], [s * 0.2, h + 0.43, -0.25], 0.035);
  }
  b.blok(k, 0, h, 0, 0.48, 0.055, 0.44);
  for (let i = 0; i < 2; i++) b.blok(k, 0, h + 0.25 + i * 0.115, -0.207 - i * 0.025, 0.475, 0.095, 0.047, [-0.2, 0, 0]);
}
/** Tuintafel, rond of lang. */
function tafel(b, k, lang, h = 0.74) {
  b.deel('blad');
  if (lang) b.blok(k, 0, h, 0, 1.55, 0.064, 0.78);
  else b.buis(k, [0, h - 0.035, 0], [0, h + 0.035, 0], 0.417, 12);
  if (lang) for (const s of Z) for (const r of Z) b.blok(ijzer, s * 0.64, h / 2, r * 0.31, 0.062, h, 0.062);
  else {
    b.buis(ijzer, [0, 0, 0], [0, h, 0], 0.046);
    b.buis(ijzer, [0, 0, 0], [0, 0.05, 0], 0.265, 8);
  }
  if (!b.klein) {
    b.deel('servies');
    for (const s of Z) {
      b.buis(licht, [s * 0.202, h + 0.034, 0], [s * 0.202, h + 0.051, 0], 0.113, 10);
      b.buis(s > 0 ? rood : groen, [s * 0.202, h + 0.051, 0], [s * 0.202, h + 0.137, 0], 0.049, 7, 0.056);
    }
  }
}
/** Parasol met een doek in banen. */
function parasol(b, k, maat) {
  b.deel('parasoldoek');
  b.buis(hout, [0, 0, 0], [0, 2.52, 0], 0.036);
  for (let i = 0; i < 10; i++) {
    const p = (j, y) => [Math.cos((j * pi) / 5) * maat, y, Math.sin((j * pi) / 5) * maat],
      a = p(i, 2.04),
      c = p(i + 1, 2.04),
      d = p(i, 1.889),
      e = p(i + 1, 1.889),
      mid = [0, 2.48, 0],
      col = i % 2 ? k : licht;
    b.vlak(col, mid, c, a);
    b.vlak(col, mid, a, c);
    b.vlak(col, c, e, d, a);
    b.vlak(col, a, d, e, c);
    if (!b.klein) b.buis(eik, [0, 2.32, 0], a, 0.014, 4);
  }
}
/** Terras met tafel, zitjes en soms een parasol. */
function terras(b, k, n, dak, laag) {
  b.deel('vloer');
  b.blok(laag ? grijs : 0xbaab90, 0, -0.021, 0, n === 4 ? 2.36 : 2.1, 0.068, n === 4 ? 2.32 : 1.54);
  if (!b.klein) for (let j = -2; j <= 2; j++) b.blok(0x988772, j * 0.393, 0.014, 0, 0.016, 0.005, 1.54);
  tafel(b, laag ? hout : licht, n === 4, laag ? 0.51 : 0.74);
  b.deel('zitjes');
  for (const s of Z)
    for (const r of n === 4 ? Z : [0])
      b.lokaal(n === 4 ? [r * 0.45, 0, s * 0.81] : [s * 0.76, 0, 0], n === 4 ? (s < 0 ? 0 : pi) : (-s * pi) / 2, t =>
        stoel(t, k, laag)
      );
  if (dak) parasol(b, k, n === 4 ? 1.46 : 1.18);
}
/** Tuinkas met glas en gebinten. */
function kas(b, k, open) {
  b.deel('fundering');
  b.blok(grijs, 0, 0.09, 0, 2.38, 0.22, 2.95);
  if (!open) {
    b.deel('beglazing');
    b.blok(0x668981, 0, 0.91, 0, 2.24, 1.54, 2.8);
  }
  b.deel('gebinten');
  for (const s of Z) {
    b.blok(k, 1.14 * s, 1.69, 0, 0.1, 0.13, 3.04);
    for (let i = -2; i <= 2; i++) {
      const z = i * 0.698;
      b.blok(k, 1.14 * s, 0.86, z, 0.082, 1.72, 0.085);
      if (!open) b.lat(k, [s * 1.14, 1.69, z], [0, 2.32, z], 0.081);
      else b.blok(eik, 0, 1.797, z, 2.53, 0.1, 0.114);
    }
    if (!open) {
      b.blok(0x839d98, 0.57 * s, 2.003, 0, 1.28, 0.04, 2.8, [0, 0, -s * 0.505]);
      b.vlak(0x67807d, [-s * 1.14, 1.68, 1.4 * s], [s * 1.14, 1.68, 1.4 * s], [0, 2.32, 1.4 * s]);
      b.blok(k, 0, 0.96, 1.435 * s, 0.075, 1.55, 0.08);
      b.blok(k, 0, 1.68, 1.4 * s, 2.27, 0.09, 0.09);
    } else if (!b.klein) for (let j = 0; j < 4; j++) plant(b, s * 1.08, 0.22, -0.86 + j * 0.54, 0.31, 1);
  }
  if (open) b.lokaal([0, 0.2, 0], pi / 2, t => tafel(t, hout, true));
  else {
    b.deel('schuifdeur');
    b.blok(0x456367, 0, 0.92, 1.46, 0.86, 1.48, 0.06);
    for (const s of Z) b.blok(k, s * 0.434, 0.92, 1.49, 0.051, 1.48, 0.06);
    b.blok(k, 0, 1.22, 1.49, 0.88, 0.054, 0.06);
    b.blok(k, 0, 2.329, 0, 0.088, 0.088, 2.9);
  }
}
/** Houten schuurtje. */
function schuur(b, k, plat) {
  b.deel('gepotdekseld');
  b.blok(k, 0, 1, 0, 2.54, 2, 2.42);
  for (const s of Z) {
    b.blok(licht, s * 1.25, 1, 1.21, 0.084, 2.018, 0.07);
    if (!plat) b.vlak(k, [-s * 1.27, 2, s * 1.21], [s * 1.27, 2, s * 1.21], [0, 2.62, s * 1.21]);
    if (!b.klein) for (let j = 1; j <= 9; j++) b.blok(k, s * 1.27, j * 0.2, 0, 0.042, 0.035, 2.41);
  }
  b.deel('dak');
  if (plat) b.blok(lei, 0, 2.06, 0, 2.86, 0.13, 2.76);
  else for (const s of Z) b.blok(ijzer, s * 0.694, 2.296, 0, 1.615, 0.105, 2.74, [0, 0, -s * 0.454]);
  b.deel('deur');
  b.blok(licht, -0.56, 0.96, 1.244, 1.03, 1.92, 0.1);
  b.blok(k, -0.56, 0.91, 1.31, 0.84, 1.82, 0.066);
  b.lat(licht, [-0.96, 0.14, 1.358], [-0.16, 1.7, 1.358], 0.057);
  b.blok(licht, 0.59, 1.2, 1.245, 0.84, 0.79, 0.095);
  b.blok(0x3e5e68, 0.59, 1.2, 1.3, 0.73, 0.68, 0.03);
  b.blok(licht, 0.59, 1.2, 1.32, 0.052, 0.7, 0.033);
  b.blok(licht, 0.59, 1.2, 1.32, 0.74, 0.052, 0.033);
}
/** Meldt hekken, perken, terrassen en schuren aan bij de catalogus. */
export function erf(reg) {
  for (const [naam, c, h, n] of [
    ['draad', hout, 1.15],
    ['spijl', ijzer, 1.09, 11],
    ['latten', licht, 0.89, 11],
    ['boog', groen, 1.06, 10],
    ['weide', eik, 1.14],
    ['kruis', hout, 1.21],
    ['schutting', hout, 1.83, 13],
    ['rabat', 0xa16e4b, 1.81, 10],
    ['lamel', staal, 1.68, 14],
    ['zweeds', 0x823226, 1.58, 8],
    ['poort_land', eik, 1.07],
    ['poort_ijzer', ijzer, 1.33, 10],
    ['poort_tuin', licht, 0.87, 10],
    ['metsel', baksteen, 0.77],
    ['siermuur', baksteen, 1.1, 10],
    ['stapel', grijs, 0.67],
    ['pleister', kalk, 1.12],
    ['korf', lei, 1.15],
  ])
    reg('erfgrens', naam, { materiaal: c, hoogte: h, vakken: n || 1 }, (b, o) =>
      hek(b, naam, o.materiaal, o.hoogte, o.vakken)
    );
  for (const [naam, k, vorm, h, plant] of [
    ['lavendel', 0xad5d3c, 'pot', 0.42, 2],
    ['laurier', lei, 'pot', 0.52, 3],
    ['geranium', 0xc57750, 'pot', 0.32, 1],
    ['kruidentrog', eik, 'bak', 0.47, 0],
    ['klimrek', hout, 'bak', 0.46, 1],
    ['moestuin', hout, 'bed', 0.32, 0],
    ['plukbed', baksteen, 'bed', 0.22, 1],
    ['bloemborder', kalk, 'bed', 0.17, 2],
  ])
    reg('beplanting', naam, { materiaal: k, vorm, hoogte: h, plant }, (b, o) =>
      bed(b, naam, o.materiaal, o.vorm, o.hoogte, o.plant)
    );
  for (const [naam, k, n, dak, laag] of [
    ['bistro', groen, 2, false, false],
    ['strand', 0x457a88, 2, true, true],
    ['koffie', rood, 2, true, false],
    ['gezinstafel', eik, 4, false, false],
    ['luwte', 0x51775b, 4, true, false],
    ['lounge', 0xe8c491, 4, false, true],
  ])
    reg('terras', naam, { stof: k, stoelen: n, parasol: dak, laag }, (b, o) =>
      terras(b, o.stof, o.stoelen, o.parasol, o.laag)
    );
  for (const [naam, k] of [
    ['tuinkas', zink],
    ['prieel', eik],
    ['tuinhuis', groen],
    ['berging', 0x833e34],
  ])
    reg('achtertuin', naam, { materiaal: k }, (b, o) =>
      ['prieel', 'tuinkas'].includes(naam)
        ? kas(b, o.materiaal, naam === 'prieel')
        : schuur(b, o.materiaal, naam === 'berging')
    );
}
