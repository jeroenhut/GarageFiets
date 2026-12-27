// Stilstaande voertuigen: caravans, tractors en aanhangers. Gereedschap: vorm.js. Rijdend verkeer staat in leven.js.
import { staal, ijzer, zink, licht, glas, band, hout, rood, geel, Z, pi } from './vorm.js';
const rubber = 0x1d2123,
  velg = 0xb3b6b2,
  ruit = 0x284458,
  olijf = 0x537a42,
  roest = 0xa8442c;
/** Alle wielen van een voertuig, twee per as. */
function wielen(b, w, r, d, assen, k = velg, groot = false) {
  b.deel(groot ? 'profielband' : 'onderstel');
  for (const z of assen)
    for (const s of Z) {
      const x = s * w * 0.5,
        u = t => [x + t * s, r, z];
      b.buis(rubber, u(-d), u(0), r, b.klein ? 11 : 18);
      b.buis(k, u(-0.009), u(0.015), r * 0.621, 12);
      b.buis(ijzer, u(0.016), u(0.03), r * 0.232, 8);
      if (!b.klein) {
        for (let j = 0; j < (groot ? 12 : 5); j++) {
          const a = (j * pi * 2) / (groot ? 12 : 5),
            p = f => [x + s * 0.017, r + Math.cos(a) * r * f, z + Math.sin(a) * r * f];
          if (groot)
            b.blok(
              band,
              x - s * d * 0.5,
              r + Math.cos(a) * r * 0.973,
              z + Math.sin(a) * r * 0.973,
              d * 1.059,
              0.063,
              r * 0.163,
              [a, 0, 0]
            );
          else b.lat(licht, p(0.2), p(0.572), 0.035, 0.035);
        }
      }
    }
}
/** Carrosserie uit dwarsdoorsneden van achter naar voren. */
function romp(b, k, profiel) {
  // Dwarsdoorsneden van achter naar voren. Een versmalde neus en schouders vangen het licht.
  const lijnen = profiel.map(([z, w, y, h]) => [
    [-w * 0.91, y, z],
    [w * 0.91, y, z],
    [w, y + 0.098, z],
    [w, h - 0.078, z],
    [w * 0.932, h, z],
    [-w * 0.932, h, z],
    [-w, h - 0.078, z],
    [-w, y + 0.098, z],
  ]);
  b.vlak(k, ...lijnen[0].slice().reverse());
  b.vlak(k, ...lijnen.at(-1));
  for (let i = 1; i < lijnen.length; i++)
    for (let j = 0; j < 8; j++) {
      const a = lijnen[i - 1],
        d = lijnen[i],
        q = (j + 1) % 8;
      b.vlak(j === 0 ? ijzer : k, a[j], a[q], d[q], d[j]);
    }
}
/** Cabine met ruiten en stijlen. */
function cabine(b, k, h, w, achter, voor, hoog, helling, staart, pilaren) {
  const l = achter + staart,
    r = voor - helling,
    x = w * 0.87;
  b.deel('ruiten');
  for (const s of Z) {
    const a = [s * w, h, achter],
      d = [s * w, h, voor],
      p = [s * x, hoog, l],
      q = [s * x, hoog, r];
    b.vlak(ruit, ...(s > 0 ? [a, p, q, d] : [a, d, q, p]));
    b.lat(k, a, p, 0.099, 0.098);
    b.lat(k, d, q, 0.066, 0.071);
    for (let j = 1; j <= pilaren; j++) {
      const t = j / (pilaren + 1);
      b.lat(ijzer, [s * w, h, l + (r - l) * t + 0.132], [s * x, hoog, l + (r - l) * t], 0.065, 0.077);
    }
    b.blok(zink, s * w, h + 0.004, (achter + voor) / 2, 0.035, 0.038, voor - achter);
  }
  b.vlak(glas, [-w, h, voor], [w, h, voor], [x, hoog, r], [-x, hoog, r]);
  b.vlak(ruit, [w, h, achter], [-w, h, achter], [-x, hoog, l], [x, hoog, l]);
  b.deel('dak');
  b.blok(k, 0, hoog + 0.02, (l + r) / 2, 2 * x + 0.081, 0.089, r - l + 0.092);
}
/** Caravan, met of zonder luifel. */
function caravan(b, o) {
  const { lengte: L, breedte: B, hoogte: H, streep: k, assen, luifel } = o;
  const w = B * 0.5,
    t = L / 2,
    klein = L < 4;
  b.deel('opbouw');
  romp(b, licht, [
    [-t, w * 0.938, 0.488, H - 0.331],
    [-t + 0.291, w, 0.392, H - 0.01],
    [t - 0.61, w, 0.392, H],
    [t - 0.214, w * 0.982, 0.439, H - 0.281],
    [t, w * 0.962, 0.506, H - 0.781],
  ]);
  b.blok(ijzer, 0, 0.365, 0, B * 0.871, 0.151, L * 0.893);
  b.deel('dissel');
  for (const s of Z) {
    b.lat(zink, [w * 0.72 * s, 0.358, t - 0.23], [s * 0.036, 0.292, t + 1.021], 0.088);
    b.lat(staal, [s * w * 0.84, 0.44, -t + 0.147], [s * w * 0.89, 0.024, -t + 0.057], 0.059);
  }
  b.blok(staal, 0, 0.29, t + 1.082, 0.124, 0.082, 0.226);
  b.buis(zink, [0, 0, t + 0.769], [0, 0.512, t + 0.769], 0.045);
  b.blok(zink, 0, H + 0.056, -0.59, 0.671, 0.123, 0.458);
  b.deel('ramen');
  for (const s of Z) {
    for (const z of klein ? [-0.523] : [-t + 0.852, t - 0.989]) {
      b.blok(ijzer, (w + 0.019) * s, H - 0.64, z, 0.06, 0.612, 0.987);
      b.blok(glas, (w + 0.053) * s, H - 0.64, z, 0.032, 0.529, 0.918);
      b.blok(zink, (w + 0.075) * s, H - 0.412, z, 0.017, 0.041, 0.898);
    }
    b.blok(k, w * s, 0.89, 0, 0.077, 0.15, L - 0.397);
    b.blok(k, w * s, 0.753, 0, 0.082, 0.038, L - 0.396);
  }
  b.blok(ijzer, 0, H - 0.86, -t - 0.013, B * 0.684, 0.626, 0.045);
  b.blok(glas, 0, H - 0.861, -t - 0.044, B * 0.629, 0.546, 0.025);
  const z = klein ? 0.612 : 0;
  b.deel('deur');
  b.blok(zink, w + 0.05, (H - 0.302) / 2 + 0.247, z, 0.056, H - 0.782, 0.752);
  b.blok(licht, w + 0.092, (H - 0.302) / 2 + 0.247, z, 0.036, H - 0.843, 0.682);
  b.blok(glas, w + 0.117, H - 0.761, z, 0.03, 0.409, 0.433);
  b.blok(ijzer, w + 0.128, 1.074, z + 0.244, 0.042, 0.137, 0.049);
  b.blok(staal, w + 0.21, 0.284, z, 0.444, 0.087, 0.764);
  for (const s of Z) b.blok(rood, w * 0.717 * s, 0.626, -t, 0.28, 0.126, 0.041);
  wielen(b, B + 0.136, 0.338, 0.208, assen === 2 ? [-0.488, 0.291] : [-0.242]);
  if (luifel) {
    b.deel('luifel');
    const a = H - 0.15;
    for (const s of Z) b.buis(zink, [w + 1.79, 0, 1.59 * s], [w + 1.79, a - 0.236, 1.59 * s], 0.026);
    for (let i = -4; i <= 4; i++)
      b.blok(i % 2 ? k : licht, w + 0.9, a - 0.116, 0.38 * i, 1.842, 0.041, 0.378, [0, 0, -0.131]);
  }
}
/** Tractor, met of zonder werktuig. */
function tractor(b, { lak: k, gereedschap, klein }) {
  const w = klein ? 0.782 : 0.972,
    r = klein ? 0.66 : 0.855,
    hoog = r + 1.145;
  b.deel('chassis');
  b.blok(staal, 0, 0.706, 0.23, w * 1.24, 0.586, 3.396);
  b.blok(k, 0, 1.194, 0.94, w * 1.144, 0.747, 1.836);
  b.blok(ijzer, 0, 1.233, 1.87, w * 0.934, 0.566, 0.069);
  if (!b.klein) for (let j = 0; j < 6; j++) b.blok(staal, 0, 1.047 + 0.066 * j, 1.912, w * 0.783, 0.028, 0.027);
  b.blok(zink, 0, 0.681, 2.035, w * 0.979, 0.363, 0.321);
  for (const s of Z) {
    b.blok(licht, s * 0.323, 1.452, 1.919, 0.225, 0.113, 0.045);
    b.blok(k, s * w * 0.83, 2 * r + 0.096, -0.976, 0.711, 0.1, 1.717);
    b.blok(rood, s * w * 0.812, 2 * r + 0.11, -1.837, 0.214, 0.123, 0.043);
    for (const i of [0, 1]) b.blok(staal, s * w * 0.785, 0.338 + 0.261 * i, 0.1, 0.414, 0.056, 0.385);
  }
  b.buis(ijzer, [w * 0.508, 1.313, 0.477], [w * 0.508, hoog + 0.681, 0.477], 0.073);
  cabine(b, k, 1.412, w * 0.823, -1.638, 0.197, hoog + 0.611, 0.194, 0.079, 1);
  b.deel('werklampen');
  b.buis(geel, [0.467, hoog + 0.684, -1.21], [0.467, hoog + 0.894, -1.21], 0.081);
  for (const s of Z) b.blok(licht, s * 0.473, hoog + 0.557, 0.06, 0.191, 0.116, 0.097);
  wielen(b, 2 * w + 0.318, r, 0.486, [-0.949], geel, true);
  wielen(b, 2 * w + 0.152, r * 0.647, 0.357, [1.284], geel, true);
  if (gereedschap === 'lader') {
    b.deel('voorlader');
    for (const s of Z) {
      b.lat(k, [s * w * 0.753, 0.87, 0.19], [s * w * 0.753, 1.82, 0.744], 0.131);
      b.lat(k, [s * w * 0.753, 1.82, 0.744], [s * w * 0.753, 0.519, 2.883], 0.139);
      b.buis(staal, [s * w * 0.753, 0.554, 0.611], [s * w * 0.753, 1.13, 1.892], 0.058);
    }
    b.blok(ijzer, 0, 0.418, 2.895, 2.35, 0.688, 0.102, [-0.244, 0, 0]);
    b.blok(staal, 0, 0.1, 3.29, 2.356, 0.095, 0.881);
  } else if (gereedschap === 'maaier') {
    b.deel('maaibalk');
    b.lat(geel, [0, 0.82, 1.95], [0, 0.31, 2.643], 0.219);
    b.blok(geel, 0, 0.298, 2.765, 2.958, 0.393, 1.031);
    b.blok(ijzer, 0, 0.112, 2.753, 3.024, 0.12, 1.073);
    for (const s of Z) b.blok(rood, s * 1.254, 0.623, 2.989, 0.268, 0.297, 0.073);
  } else if (gereedschap === 'ploeg') {
    b.deel('ploeg');
    b.lat(roest, [0, 0.59, -1.409], [0, 0.512, -2.14], 0.114);
    b.lat(roest, [-0.895, 0.58, -2.145], [1.121, 0.58, -3.882], 0.114);
    for (let i = 0; i < 5; i++) {
      const x = -0.895 + i * 0.504,
        z = -2.145 - i * 0.434;
      b.blok(roest, x, 0.38, z, 0.087, 0.471, 0.069);
      b.blok(zink, x, 0.179, z, 0.492, 0.286, 0.07, [0.26, 0.66, 0]);
    }
  }
}
/** Aanhanger achter een tractor. */
function wagen(b, { lak: k, type }) {
  b.deel('dissel');
  b.lat(staal, [0, 0.495, 0], [0, 0.344, 3.279], 0.117);
  b.blok(staal, 0, 0.618, 0, 1.76, 0.255, 4.213);
  b.blok(k, 0, 0.881, 0, 2.337, 0.241, 4.6);
  wielen(b, 2.323, 0.437, 0.327, [-0.757, 0.273], roest);
  b.deel('laadbak');
  if (type === 'tank') {
    b.buis(zink, [0, 1.809, -2.059], [0, 1.809, 2.064], 0.869, 14);
    b.buis(ijzer, [0, 2.61, 0], [0, 2.79, 0], 0.243);
    for (const s of Z) b.ring(staal, [0, 1.809, s * 1.347], 0.874, 0.049, 'z', 14, 4);
    b.lijn(
      staal,
      [
        [0, 1.376, -2.031],
        [0, 1.376, -2.427],
        [0, 0.423, -2.427],
      ],
      0.121
    );
  } else if (type === 'hooi') {
    for (let i = -1; i <= 1; i++) b.buis(0xc49654, [-1.077, 1.697, i * 1.419], [1.077, 1.697, i * 1.419], 0.693, 14);
    for (const s of Z) b.buis(0xd0a76c, [-1.07, 2.915, s * 0.71], [1.07, 2.915, s * 0.71], 0.693, 14);
  } else {
    const h = type === 'mais' ? 2 : 1.04;
    for (const s of Z) {
      b.blok(k, 0, 1 + h / 2, s * 2.248, 2.326, h, 0.099);
      b.blok(k, 1.114 * s, 1 + h / 2, 0, 0.093, h, 4.418);
      for (let j = -2; j <= 2; j++) b.blok(ijzer, s * 1.169, 1 + h / 2, j * 0.929, 0.058, h, 0.074);
      for (let j = 0; j < 4; j++) b.blok(k, s * 1.166, 1.104 + j * h * 0.247, 0, 0.037, 0.054, 4.436);
    }
    if (type === 'mais') b.bol(0xc2ac58, 0, 2.977, 0, 1.026, 0.285, 2.201, 12);
  }
  for (const s of Z) b.blok(rood, s * 0.89, 0.817, -2.329, 0.25, 0.124, 0.065);
}
/** Meldt caravans, tractors en wagens aan bij de catalogus. */
export function voertuigen(reg) {
  for (const [naam, lengte, breedte, hoogte, streep, assen, luifel] of [
    ['weekend', 3.3, 1.922, 2.266, 0xce7d38, 1, false],
    ['toer', 4.283, 2.128, 2.374, 0x366273, 1, false],
    ['seizoensplek', 4.71, 2.16, 2.451, 0x428478, 1, true],
    ['tandemas', 5.38, 2.3, 2.56, 0x813e35, 2, false],
    ['luifel', 5.09, 2.278, 2.489, 0x8e613b, 2, true],
  ])
    reg('caravan', naam, { lengte, breedte, hoogte, streep, assen, luifel }, caravan);
  for (const [naam, lak, klein, gereedschap] of [
    ['fruittrekker', roest, true],
    ['akkerbouwer', olijf, false],
    ['voorlader', 0x305b83, false, 'lader'],
    ['weidemaaier', 0x477b4e, false, 'maaier'],
    ['wentelploeg', 0xa7322c, false, 'ploeg'],
  ])
    reg('trekker', naam, { lak, klein, gereedschap: gereedschap || null }, tractor);
  for (const [type, lak] of [
    ['tank', 0x537435],
    ['hooi', hout],
    ['kipper', roest],
    ['mais', olijf],
  ])
    reg('aanhanger', 'wagen_' + type, { type, lak }, wagen);
}
