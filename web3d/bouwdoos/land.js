// Modellen voor akker en boerenerf. Gereedschap: vorm.js.
import { staal, ijzer, zink, hout, eik, rood, geel, blad, mos, Z, pi } from './vorm.js';
/** Rijen gewas op ruggen. */
function rijen(b, { groen, aantal, lengte }) {
  // Eén strook met een grondanker midden onder het bed. Niet boven water of op de rijbaan.
  b.deel('ruggen');
  for (let i = 0; i < aantal; i++) {
    const z = (i + 0.5 - aantal * 0.5) * 0.695;
    for (const s of Z) {
      const a = [-lengte / 2, 0.132, z],
        c = [lengte / 2, 0.132, z],
        d = [lengte / 2, -0.08, z + s * 0.343],
        e = [-lengte / 2, -0.08, z + s * 0.343];
      b.vlak(i % 2 ? 0x936940 : 0x9b7049, ...(s === 1 ? [a, e, d, c] : [a, c, d, e]));
    }
    if (groen) {
      b.deel('loof');
      // Bladpluimen met twee of vier vlakken. Ook een lang veld blijft betaalbaar.
      for (let j = 0; j < 7; j++) {
        const x = ((j - 3) * lengte) / 7,
          k = (i + j) % 2 ? blad : mos,
          h = [x, 0.344 + 0.048 * Math.sin(j + i * 1.6), z];
        for (const s of Z) {
          const links = [x - 0.348, 0.078, z],
            rechts = [x + 0.348, 0.078, z];
          const rand = [x, 0.143, z + s * 0.243];
          if (b.klein) b.vlak(k, ...(s === 1 ? [links, rand, h] : [rechts, rand, h]));
          else b.vlak(k, ...(s === 1 ? [h, links, rand, rechts] : [h, rechts, rand, links]));
        }
      }
      b.deel('ruggen');
    }
  }
}
/** Dingen op een boerenerf, zoals een mestplaat of kuil. */
function erf(b, { werk }) {
  if (werk === 'mestplaat' || werk === 'kuil') {
    b.deel('beton');
    b.blok(0x92908a, 0, 0.048, 0, 4.07, 0.145, 5.51);
    for (const s of Z) b.blok(0xaaa79c, s * 1.93, 0.693, 0, 0.168, 1.392, 5.54);
    b.blok(0x99978c, 0, 0.696, -2.698, 3.8, 1.39, 0.14);
    b.deel('opslag');
    b.blok(werk === 'kuil' ? ijzer : 0x654534, 0, 0.503, -0.27, 3.73, 0.808, 4.79);
    b.bol(werk === 'kuil' ? 0x39463d : 0x6a4833, 0, 0.901, -0.31, 1.88, 0.749, 2.38, 11);
    if (werk === 'kuil')
      for (let j = -2; j <= 2; j++)
        for (const s of Z)
          b.ring(ijzer, [s * 0.686, 1.568 - 0.06 * j * j, -0.31 + j * 0.808], 0.288, 0.081, 'y', 10, 4);
  } else if (werk === 'houtwal') {
    b.deel('stapel');
    for (let i = 0; i < 4; i++)
      for (let j = 0; j < 6 - i; j++) {
        const x = (j - (5 - i) / 2) * 0.395,
          y = 0.19 + 0.337 * i,
          z = 0.063 * Math.cos(i * j);
        b.buis(0x654335, [x, y, z - 0.87], [x, y, z + 0.87], 0.196, 8);
        for (const s of Z) b.buis(eik, [x, y, z + 0.869 * s], [x, y, z + 0.878 * s], 0.16, 8);
      }
  } else if (werk === 'zonneveld') {
    for (let j = 0; j < 4; j++) {
      const x = (j - 1.5) * 1.107;
      b.deel('tafel');
      b.blok(zink, x, 0.583, 0, 0.062, 1.166, 0.084);
      b.blok(zink, x, 1.18, 0, 1.097, 0.094, 2.186, [0.413, 0, 0]);
      b.deel('cellen');
      for (const s of Z) b.blok(0x223751, x, 1.237 - s * 0.218, 0.019 + s * 0.497, 1.054, 0.031, 1.064, [0.413, 0, 0]);
    }
  } else if (werk === 'fruitkisten') {
    for (let j = 0; j < 3; j++) {
      const x = (j - 1) * 1.1;
      b.deel('kist');
      b.blok(hout, x, 0.275, 0, 1.043, 0.568, 1.15);
      for (const s of Z) for (let k = 0; k < 4; k++) b.blok(eik, x, 0.11 + k * 0.126, s * 0.585, 1.056, 0.091, 0.053);
      b.deel('oogst');
      b.bol(j % 2 ? 0xc56336 : 0x96a242, x, 0.548, 0, 0.485, 0.208, 0.541, 7);
      if (!b.klein)
        for (let k = 0; k < 17; k++)
          b.bol(
            k % 2 ? rood : geel,
            x + 0.357 * Math.cos(k * 2.39),
            0.692 + 0.027 * Math.sin(k),
            0.363 * Math.sin(k * 2.39),
            0.076,
            0.071,
            0.074,
            5
          );
    }
  } else if (werk === 'druiven') {
    b.deel('staanders');
    for (const s of Z) b.lat(eik, [s * 1.26, -0.1, 0], [s * 1.376, 1.654, 0], 0.081);
    for (const y of [0.68, 1.136, 1.546]) b.blok(staal, 0, y, 0, 2.671, 0.015, 0.013);
    b.deel('ranken');
    for (let i = -2; i <= 2; i++) {
      const x = i * 0.5;
      b.buis(hout, [x, 0, 0], [x - 0.054, 1.07, 0], 0.052, 5, 0.029);
      b.bol(i % 2 ? blad : mos, x, 1.213, 0, 0.37, 0.571, 0.264, 7);
      b.bol(0x563656, x, 0.887, 0.214, 0.08, 0.137, 0.075, 6);
    }
  } else {
    b.deel('afsluiter');
    b.blok(staal, 0, 0.046, 0, 1.318, 0.134, 1.183);
    b.buis(zink, [-0.54, 0.133, 0], [-0.54, 1.201, 0], 0.131);
    b.buis(zink, [-0.667, 1.201, 0], [0.642, 1.201, 0], 0.152);
    b.buis(staal, [0.581, 1.201, 0], [0.581, 0.589, 0], 0.117);
    b.buis(ijzer, [0.124, 1.272, 0], [0.124, 1.62, 0], 0.045);
    b.ring(rood, [0.124, 1.631, 0], 0.221, 0.023, 'y', 12, 4);
    for (const j of [0, pi / 2]) b.blok(rood, 0.124, 1.63, 0, 0.431, 0.027, 0.026, [0, j, 0]);
  }
}
export function land(reg) {
  for (const naam of ['mestplaat', 'kuil', 'houtwal', 'zonneveld', 'fruitkisten', 'druiven', 'gemaal'])
    reg('landschap', naam, { werk: naam }, erf);
  for (const groen of [false, true])
    reg('akker', groen ? 'aardappels' : 'voren', { groen, aantal: 7, lengte: 4.92 }, rijen);
}
