// Kleine voorwerpen op bestaande plaatsen. Breedte langs de gevel, +Z naar de straat.
import { staal, ijzer, zink, licht, hout, eik, rood, geel, blad, mos, Z } from './vorm.js';
const blauw = 0x345268,
  donker = 0x315347,
  kalk = 0xdbc692,
  steen = 0xa35032;
/** Bloempot met plant. */
function pot(b, x, y, z, kleur, hoog, soort) {
  const r = hoog * 0.56,
    a = y + hoog;
  const eigen = b.groep === 'pot_en_plant';
  if (eigen) b.deel('aardewerk');
  b.buis(kleur, [x, y, z], [x, a, z], r * 0.72, 9, r);
  b.buis(kleur, [x, a - 0.043, z], [x, a + 0.014, z], r * 1.09, 9);
  if (!b.klein) b.buis(0x513a30, [x, a + 0.014, z], [x, a + 0.02, z], r * 0.94, 8);
  if (eigen) b.deel('groen');
  if (soort === 'bol') {
    b.buis(hout, [x, a, z], [x, a + hoog * 0.85, z], 0.024);
    b.bol(mos, x, a + hoog, z, r * 1.13, r * 1.2, r * 1.13, 8);
  } else if (soort === 'gras') {
    for (let i = 0; i < 7; i++) {
      const hoek = i * 2.39;
      b.lat(
        i % 2 ? blad : mos,
        [x, y + hoog * 0.9, z],
        [x + Math.cos(hoek) * r * 1.12, a + hoog * ((i % 3) * 0.34 + 0.58), z + Math.sin(hoek) * r * 1.12],
        r * 0.25,
        r * 0.35
      );
    }
  } else {
    b.bol(blad, x, a + hoog * 0.28, z, r * 1.12, r * 0.75, r * 1.1, 7);
    const c = soort === 'viool' ? 0x865488 : soort === 'margriet' ? licht : rood;
    for (let i = 0; i < (b.klein ? 2 : 6); i++) {
      const k = i * 2.4;
      b.bol(
        c,
        x + r * 0.68 * Math.cos(k),
        a + r * (1 + 0.21 * (i % 2)),
        z + r * 0.68 * Math.sin(k),
        r * 0.35,
        r * 0.23,
        r * 0.35,
        5
      );
    }
  }
}
/** Marktkraam; `waar` bepaalt wat erop ligt. */
function stal(b, { waar, kleur }) {
  b.deel('frame');
  for (const s of Z)
    for (const t of Z) {
      const x = s * 1.46,
        z = t * 0.78;
      b.blok(staal, x, 1.12, z, 0.051, 2.24, 0.051);
      b.lat(staal, [x, 1.75, z], [x - s * 0.41, 2.21, z], 0.053);
    }
  b.blok(ijzer, 0, 2.44, 0, 3.35, 0.067, 0.067);
  b.deel('markies');
  for (const s of Z) {
    for (let i = 0; i < 10; i++) {
      const k = i % 2 ? kleur : licht,
        x = (i - 4.5) * 0.352;
      b.blok(k, x, 2.34, s * 0.542, 0.352, 0.034, 1.128, [s * 0.25, 0, 0]);
      b.blok(k, x, 2.12, s * 1.087, 0.352, 0.172, 0.028);
    }
    b.blok(staal, 0, 2.198, s * 0.8, 3.31, 0.055, 0.061);
  }
  b.deel('toonbank');
  b.blok(kleur, 0, 0.446, 0.519, 3.03, 0.86, 0.675);
  b.blok(eik, 0, 0.904, 0.514, 3.16, 0.061, 0.783);
  b.blok(licht, 0, 0.69, 0.864, 3.03, 0.053, 0.025);
  b.blok(hout, 0, 0.995, -0.72, 2.91, 0.083, 0.423);
  for (const s of Z) b.blok(hout, s * 1.15, 0.496, -0.72, 0.078, 0.99, 0.313);
  b.deel('assortiment');
  for (let j = 0; j < 5; j++) {
    const x = (j - 2) * 0.598;
    if (waar === 'plant') {
      pot(b, x, 0.942, 0.53, steen, 0.32, ['viool', 'gras', 'bol', 'margriet', 'roos'][j]);
      pot(b, x, 1.04, -0.72, zink, 0.25, 'gras');
    } else if (waar === 'kaas') {
      for (let h = 0; h < 2 + (j % 2); h++)
        b.buis(h === 2 ? steen : geel, [x, 0.94 + h * 0.12, 0.49], [x, 1.054 + h * 0.12, 0.49], 0.24, 10);
      b.buis(kalk, [x, 1.04, -0.73], [x, 1.28, -0.73], 0.19, 9);
    } else {
      b.blok(waar === 'fruit' ? donker : hout, x, 1.02, 0.52, 0.558, 0.17, 0.586, [-0.14, 0, 0]);
      const brood = waar === 'brood';
      for (let i = 0; i < (b.klein ? 2 : brood ? 3 : 6); i++) {
        const c = brood ? (i % 2 ? kalk : 0xca8740) : [0x95ac41, rood, geel, 0x679446, steen][j];
        b.bol(
          c,
          x + ((i % 3) - 1) * 0.168,
          1.134,
          0.41 + (i > 2 ? 0.207 : 0),
          0.087,
          0.091,
          brood ? 0.239 : 0.093,
          5,
          [-0.17, 0, 0]
        );
      }
      for (let h = 0; h < 1 + (j % 2); h++) b.blok(eik, x, 1.14 + h * 0.22, -0.72, 0.533, 0.205, 0.41);
    }
  }
  if (!b.klein) {
    b.deel('prijskaartjes');
    for (const x of [-1.22, 0, 1.22]) {
      b.blok(ijzer, x, 1.072, 0.877, 0.231, 0.14, 0.015);
      b.blok(licht, x, 1.08, 0.887, 0.129, 0.014, 0.009);
    }
  }
}
/** Rek met bloemen voor een winkel. */
function bloemen(b, { soort, kleur }) {
  b.deel('stelling');
  for (const s of Z) {
    b.blok(kleur, s * 0.661, 0.433, -0.37, 0.057, 0.866, 0.06);
    b.blok(kleur, s * 0.661, 0.182, 0.34, 0.057, 0.364, 0.057);
    b.lat(kleur, [s * 0.661, 0.142, 0.42], [s * 0.661, 0.841, -0.36], 0.054);
  }
  for (let i = 0; i < 2; i++) {
    const y = 0.326 + i * 0.466,
      z = 0.247 - i * 0.56;
    b.deel('stelling');
    b.blok(eik, 0, y, z, 1.48, 0.055, 0.492);
    b.deel(i ? 'bovenste_rij' : 'onderste_rij');
    for (let j = -1; j < 2; j++) pot(b, j * 0.477, y + 0.03, z, i ? steen : kleur, 0.274, j === 0 ? 'gras' : soort);
  }
}
/** Tafeltjes en stoelen voor een café. */
function terrasje(b, { kleur, rond, stoelen }) {
  for (let i = 0; i < 2; i++) {
    const x = (i - 0.5) * 1.58;
    b.deel('tafeltjes');
    b.buis(ijzer, [x, 0, 0], [x, 0.716, 0], 0.035);
    b.buis(ijzer, [x, 0.005, 0], [x, 0.045, 0], 0.232, 9);
    if (rond) b.buis(kleur, [x, 0.718, 0], [x, 0.764, 0], 0.305, 12);
    else b.blok(eik, x, 0.738, 0, 0.57, 0.055, 0.57);
    b.deel('zitjes');
    for (const s of Z) {
      const u = x + s * 0.546;
      b.blok(kleur, u, 0.45, 0, 0.37, 0.056, 0.39);
      for (const t of Z) b.lat(ijzer, [u - t * 0.16, 0, 0], [u + t * 0.16, 0.437, 0], 0.035, 0.312);
      if (stoelen) {
        b.lat(ijzer, [u + s * 0.158, 0.41, 0], [u + s * 0.219, 0.849, 0], 0.041);
        b.blok(kleur, u + s * 0.199, 0.763, 0, 0.05, 0.17, 0.399, [0, 0, -s * 0.134]);
      }
      if (!b.klein) {
        b.deel('kopjes');
        b.buis(licht, [x + s * 0.165, 0.768, 0], [x + s * 0.165, 0.843, 0], 0.04, 7, 0.053);
        b.deel('zitjes');
      }
    }
  }
}
/** Dingen in een tuin, zoals een regenton of houtrek. */
function tuin(b, { werk, kleur }) {
  if (werk === 'waterton' || werk === 'houtrek' || werk === 'stalling') {
    b.deel('juk');
    for (const x of Z) for (const z of Z) b.blok(kleur, x * 0.96, 0.822, z * 0.685, 0.083, 1.644, 0.083);
    b.deel('kap');
    b.blok(staal, 0, 1.687, 0, 2.17, 0.102, 1.583, [0.094, 0, 0]);
    for (let i = 0; i < 7; i++) b.blok(kleur, 0, 0.153 + i * 0.217, -0.68, 1.94, 0.163, 0.071);
    b.deel('opslag');
    if (werk === 'houtrek') {
      for (let i = 0; i < (b.klein ? 4 : 6); i++)
        for (let j = 0; j < (b.klein ? 5 : 8); j++) {
          const n = b.klein ? 5 : 8,
            r = 0.88 / n,
            x = (j - (n - 1) * 0.5) * r * 2.02,
            y = r * (1 + i * 2.01);
          b.buis((j + i) % 2 ? hout : eik, [x, y, -0.61], [x, y, 0.45 + 0.042 * ((j + 3 * i) % 4)], r, 6);
          if (!b.klein)
            b.buis(
              kalk,
              [x, y, 0.45 + 0.042 * ((j + 3 * i) % 4)],
              [x, y, 0.46 + 0.042 * ((j + 3 * i) % 4)],
              r * 0.81,
              6
            );
        }
    } else if (werk === 'waterton') {
      b.blok(hout, -0.4, 0.685, 0, 1.025, 1.368, 1.229);
      for (let i = 0; i < 4; i++) b.blok(eik, -0.807 + i * 0.26, 0.665, 0.631, 0.218, 1.286, 0.033);
      b.buis(donker, [0.497, 0.067, 0.248], [0.497, 1.026, 0.248], 0.328, 12, 0.378);
      b.buis(ijzer, [0.497, 1.027, 0.248], [0.497, 1.082, 0.248], 0.399, 12);
      b.lijn(
        zink,
        [
          [0.799, 1.63, 0.69],
          [0.799, 1.21, 0.69],
          [0.594, 1.21, 0.348],
          [0.594, 1.08, 0.348],
        ],
        0.043
      );
      b.buis(geel, [0.497, 0.339, 0.539], [0.497, 0.339, 0.739], 0.029);
    } else {
      for (let i = -1; i <= 1; i++) {
        const x = i * 0.584;
        b.blok(i ? donker : staal, x, 0.483, 0, 0.502, 0.857, 0.613);
        b.blok([blauw, mos, ijzer][i + 1], x, 0.93, 0, 0.556, 0.071, 0.665);
        for (const s of Z) b.buis(ijzer, [x + s * 0.23, 0.094, -0.25], [x + s * 0.28, 0.094, -0.25], 0.094, 8);
      }
    }
  } else {
    b.deel('palen');
    for (const s of Z) b.blok(kleur, 1.13 * s, 0.864, 0, 0.079, 1.73, 0.077);
    b.deel('liggers');
    if (werk === 'wasrek') {
      for (const s of Z) b.blok(kleur, s * 1.13, 1.647, 0, 0.078, 0.068, 1.28);
      for (let j = 0; j < 3; j++) {
        const z = (j - 1) * 0.5;
        b.blok(staal, 0, 1.638, z, 2.27, 0.016, 0.016);
        b.deel('textiel');
        for (let i = -1; i <= 1; i++) {
          const x = i * 0.664,
            h = 0.68 + 0.182 * ((i + j + 3) % 3);
          b.blok(
            [blauw, kalk, licht, steen][(i + j + 1) % 4],
            x,
            1.643 - h * 0.5,
            z - 0.054,
            0.583,
            h,
            0.026,
            [0.113, 0, 0]
          );
          if (!b.klein) for (const s of Z) b.blok(eik, x + s * 0.218, 1.622, z, 0.023, 0.084, 0.042);
        }
        b.deel('liggers');
      }
    } else {
      b.blok(hout, 0, 0.247, 0, 2.32, 0.481, 0.78);
      b.blok(0x48362c, 0, 0.495, 0, 2.245, 0.02, 0.703);
      for (let j = 0; j < 4; j++) b.blok(staal, 0, 0.714 + j * 0.282, 0, 2.28, 0.026, 0.018);
      b.deel('planten');
      for (let i = -2; i <= 2; i++) {
        const x = i * 0.427;
        b.lat(mos, [x, 0.495, 0], [x + 0.094, 1.56, 0], 0.031);
        for (let j = 0; j < 3; j++) {
          const y = 0.684 + j * 0.321;
          b.bol(j % 2 ? mos : blad, x + 0.05, y, 0, 0.174, 0.19, 0.146, 6);
          if (!b.klein) b.bol(werk === 'tomaat' ? rood : 0x594469, x, y - 0.03, 0.149, 0.063, 0.078, 0.065, 5);
        }
      }
    }
  }
}
/** Meldt marktkramen, terrassen en tuinspullen aan bij de catalogus. */
export function buurt(reg) {
  for (const [id, waar, kleur] of [
    ['groentekraam', 'fruit', donker],
    ['kaasstal', 'kaas', geel],
    ['bakkerskraam', 'brood', steen],
    ['plantenkraam', 'plant', blauw],
  ])
    reg('markt', id, { waar, kleur }, stal);
  for (const [id, soort, kleur] of [
    ['bloementrap', 'viool', donker],
    ['plantenrek', 'margriet', staal],
    ['boomkweker', 'bol', hout],
  ])
    reg('winkelstoep', id, { soort, kleur }, bloemen);
  for (const [id, kleur, rond, stoelen] of [
    ['gevelterras', donker, true, true],
    ['krukterras', steen, false, false],
    ['ijssalon', blauw, true, false],
  ])
    reg('terras', id, { kleur, rond, stoelen }, terrasje);
  for (const [id, kleur, soort, hoog] of [
    ['buxus', steen, 'bol', 0.36],
    ['halmgrassen', staal, 'gras', 0.384],
    ['margriet', blauw, 'margriet', 0.395],
    ['viooltjes', kalk, 'viool', 0.346],
  ])
    reg('beplanting', id, { kleur, soort, hoog }, (b, o) => {
      b.deel('pot_en_plant');
      pot(b, 0, 0, 0, o.kleur, o.hoog, o.soort);
    });
  for (const [id, werk, kleur] of [
    ['regenton', 'waterton', hout],
    ['haardhout', 'houtrek', 0x584635],
    ['containerberging', 'stalling', donker],
    ['waslijn', 'wasrek', zink],
    ['tomatenbed', 'tomaat', eik],
    ['druivenrek', 'wijn', hout],
  ])
    reg('achtertuin', id, { werk, kleur }, tuin);
}
