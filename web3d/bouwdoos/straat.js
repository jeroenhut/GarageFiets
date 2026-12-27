// Modellen voor op straat: lantaarns, verkeersborden, banken en voorzieningen. Gereedschap: vorm.js.
import { staal, ijzer, zink, licht, band, hout, eik, rood, geel, blad, Z, pi } from './vorm.js';
const blauw = 0x1856a3,
  wit = 0xfff9ed,
  signaal = 0xcf2e27,
  groen = 0x235449,
  steen = 0xa79c87,
  geelkoper = 0xc9974e;
function mast(b, k, h, d = 0.076) {
  b.deel('voet');
  b.buis(k, [0, -0.12, 0], [0, 0.49, 0], d * 1.65, 8, d * 1.31);
  b.deel('mast');
  b.buis(k, [0, 0.49, 0], [0, h, 0], d, 8, d * 0.65);
  if (!b.klein) b.blok(staal, 0, 0.91, d * 0.86, d, 0.37, 0.022);
}
/** Lantaarnpaal met arm en kap. */
function lamp(b, { k, h, arm, kap }) {
  mast(b, k, h, kap === 'gas' ? 0.094 : 0.079);
  const kroon = kap === 'gas' || kap === 'melk';
  b.deel('uithouder');
  if (kroon) {
    b.buis(k, [0, h - 0.19, 0], [0, h + 0.075, 0], 0.09, 8, 0.254);
    b.ring(geelkoper, [0, h - 0.25, 0], 0.114, 0.029, 'y', 10, 4);
    if (kap === 'gas') b.buis(geelkoper, [-0.39, h - 0.54, 0], [0.39, h - 0.54, 0], 0.037);
  }
  for (const s of arm === 'dubbel' ? Z : [1]) {
    let z = 0;
    if (!kroon && arm !== 'top') {
      if (arm === 'boog' || arm === 'dubbel') {
        b.lijn(
          k,
          [
            [0, h - 0.04, 0],
            [0, h + 0.32, s * 0.14],
            [0, h + 0.57, s * 0.47],
            [0, h + 0.68, s * 1.04],
            [0, h + 0.68, s * 1.47],
          ],
          0.048
        );
        z = 1.53 * s;
      } else {
        b.buis(k, [0, h - 0.12, 0], [0, h + 0.68, 1.93], 0.05);
        if (arm === 'schoor') b.buis(k, [0, h - 0.68, 0], [0, h + 0.42, 1.28], 0.036);
        z = 2.03;
      }
    }
    const y = h + (z ? 0.68 : 0.12);
    b.deel('armatuur');
    if (kap === 'gas') {
      b.buis(0xffe6ae, [0, y, 0], [0, y + 0.54, 0], 0.219, 6, 0.304);
      for (let j = 0; j < 6; j++) {
        const a = (j * pi) / 3;
        b.lat(
          k,
          [Math.sin(a) * 0.222, y, Math.cos(a) * 0.222],
          [Math.sin(a) * 0.31, y + 0.54, Math.cos(a) * 0.31],
          0.025
        );
      }
      b.buis(k, [0, y + 0.54, 0], [0, y + 0.79, 0], 0.396, 6, 0.067);
      b.bol(geelkoper, 0, y + 0.823, 0, 0.066, 0.094, 0.066);
    } else if (kap === 'melk') {
      b.bol(0xfff1cf, 0, y + 0.18, 0, 0.332, 0.35, 0.332, 10);
      b.buis(k, [0, y + 0.42, 0], [0, y + 0.57, 0], 0.29, 10, 0.08);
    } else if (kap === 'schotel') {
      b.buis(licht, [0, h - 0.1, 0], [0, y + 0.16, 0], 0.106, 10, 0.354);
      b.buis(k, [0, y + 0.16, 0], [0, y + 0.269, 0], 0.462, 10, 0.035);
    } else if (kap === 'natrium') {
      b.bol(k, 0, y, z, 0.23, 0.112, 0.518);
      b.bol(0xffd69a, 0, y - 0.078, z, 0.188, 0.139, 0.435);
    } else {
      b.blok(k, 0, y, z, 0.363, 0.096, 0.859);
      b.blok(wit, 0, y - 0.057, z + s * 0.11, 0.287, 0.037, 0.538);
      if (!b.klein) for (let j = -2; j <= 2; j++) b.blok(staal, 0, y + 0.061, z + j * 0.083, 0.294, 0.035, 0.025);
    }
  }
}
/** Verkeersbord: de vorm van de plaat met het teken erop. */
function bord(b, { vorm, teken }) {
  mast(b, zink, 2.4, 0.039);
  const y = 2.31;
  b.deel('paneel');
  function plaat(c, d, z) {
    if (vorm === 'vierkant' || vorm === 'ruit')
      b.blok(c, 0, y, z, 0.689 * d, 0.689 * d, 0.019, [0, 0, vorm === 'ruit' ? pi / 4 : 0]);
    else if (vorm === 'driehoek' || vorm === 'omgekeerd') {
      const s = vorm === 'omgekeerd' ? -1 : 1;
      const a = [0, y + s * 0.475 * d, z],
        m = [-s * 0.41 * d, y - s * 0.235 * d, z],
        p = [s * 0.41 * d, y - s * 0.235 * d, z];

      b.vlak(c, a, m, p);
      b.vlak(c, p, m, a);
    } else b.buis(c, [0, y, z - 0.017], [0, y, z], 0.359 * d, vorm === 'stop' ? 8 : 28);
  }
  // De montagebeugels en de grijze achterzijde blijven ook van achteren zichtbaar.
  for (const s of Z) b.blok(staal, 0, y + s * 0.131, 0.037, 0.32, 0.052, 0.061);
  plaat(zink, 1.03, 0.076);
  const waarschuw = ['driehoek', 'omgekeerd'].includes(vorm),
    verbod = teken === 'verbod' || teken === 'inrit';
  plaat(waarschuw || verbod || vorm === 'stop' ? signaal : vorm === 'ruit' ? band : blauw, 1, 0.101);
  if (waarschuw) plaat(wit, 0.724, 0.129);
  if (vorm === 'ruit') {
    plaat(wit, 0.961, 0.127);
    plaat(0xffc333, 0.782, 0.15);
  }
  if (verbod && teken === 'verbod') plaat(wit, 0.731, 0.128);
  if (vorm === 'stop') {
    plaat(wit, 0.937, 0.127);
    plaat(signaal, 0.861, 0.153);
  }
  b.deel('symbool');
  const streep = (x, u, a, d, k = wit, w = 0.034) => b.lat(k, [x, y + u, 0.174], [a, y + d, 0.174], w, 0.015);
  if (teken === 'inrit') streep(-0.238, 0, 0.238, 0, wit, 0.092);
  if (teken === 'letop') {
    streep(0, 0.204, 0, -0.018, ijzer, 0.059);
    b.bol(ijzer, 0, y - 0.094, 0.174, 0.034, 0.034, 0.013);
  }
  if (teken === 'kruising') {
    for (const s of Z) streep(0.093 * s, 0.109, -0.093 * s, -0.106, ijzer, 0.042);
  }
  if (teken === 'bocht')
    b.lijn(
      ijzer,
      [
        [-0.085, y - 0.144, 0.174],
        [-0.085, y + 0.024, 0.174],
        [0.06, y + 0.104, 0.174],
        [0.069, y + 0.163, 0.174],
      ],
      0.023
    );
  if (teken === 'parkeren') {
    streep(-0.106, -0.209, -0.106, 0.215, wit, 0.071);
    b.lijn(
      wit,
      [
        [-0.105, y + 0.18, 0.174],
        [0.064, y + 0.18, 0.174],
        [0.135, y + 0.122, 0.174],
        [0.135, y + 0.04, 0.174],
        [0.066, y - 0.022, 0.174],
        [-0.102, y - 0.022, 0.174],
      ],
      0.035
    );
  }
  if (teken === 'doodlopend') {
    streep(0, -0.225, 0, 0.135, wit, 0.083);
    streep(-0.183, 0.154, 0.183, 0.154, signaal, 0.111);
  }
  if (teken === 'fiets') {
    for (const s of Z) b.ring(wit, [s * 0.157, y - 0.075, 0.174], 0.089, 0.013, 'z', 13, 4);
    b.lijn(
      wit,
      [
        [-0.157, y - 0.075, 0.174],
        [-0.049, y + 0.066, 0.174],
        [0.097, y + 0.066, 0.174],
        [-0.01, y - 0.075, 0.174],
        [-0.157, y - 0.075, 0.174],
      ],
      0.012
    );
    streep(-0.01, -0.075, -0.071, 0.127, wit, 0.022);
    streep(-0.104, 0.118, -0.039, 0.118, wit, 0.023);
    streep(0.157, -0.075, 0.079, 0.151, wit, 0.021);
    streep(0.073, 0.151, 0.14, 0.151, wit, 0.02);
  }
  if (teken === 'stop') {
    const letters = [
      [
        [1, 1],
        [0, 1],
        [0, 0.5],
        [1, 0.5],
        [1, 0],
        [0, 0],
      ],
      [
        [0, 1],
        [1, 1],
      ],
      [
        [0, 1],
        [0, 0],
        [1, 0],
        [1, 1],
        [0, 1],
      ],
      [
        [0, 0],
        [0, 1],
        [1, 1],
        [1, 0.5],
        [0, 0.5],
      ],
    ];
    letters.forEach((ls, i) =>
      b.lijn(
        wit,
        ls.map(([x, v]) => [(i - 1.5) * 0.117 + (x - 0.5) * 0.075, y + (v - 0.5) * 0.154, 0.187]),
        0.012,
        5
      )
    );
    streep(-0.058, 0.078, -0.058, -0.088, wit, 0.023);
  }
}
/** Straatbank. */
function bank(b, { k, rug, frame, lang }) {
  const w = lang ? 2.36 : 1.75;
  b.deel('poten');
  for (const s of Z) {
    const x = s * w * 0.372;
    if (frame === 'steen') b.blok(steen, x, 0.207, 0, 0.245, 0.47, 0.52);
    else {
      for (const a of Z) b.lat(ijzer, [x, 0, 0.235 * a], [x, 0.44, 0.155 * a], 0.056);
      b.blok(ijzer, x, 0.407, 0, 0.07, 0.07, 0.57);
    }
    if (rug) b.lat(ijzer, [x, 0.4, -0.199], [x, 0.98, -0.326], 0.058);
    if (frame === 'arm') {
      b.lijn(
        ijzer,
        [
          [x, 0.44, 0.186],
          [x, 0.693, 0.186],
          [x, 0.695, -0.255],
        ],
        0.034
      );
    }
  }
  b.deel('zitting');
  for (let i = 0; i < 4; i++) b.blok(k, 0, 0.473, i * 0.131 - 0.196, w, 0.068, 0.117);
  if (rug)
    for (let i = 0; i < 3; i++) b.blok(k, 0, 0.643 + i * 0.128, -0.223 - i * 0.028, w, 0.109, 0.057, [-0.216, 0, 0]);
}
/** Afvalbak, glasbak, wegkast en andere voorzieningen. */
function service(b, { type, k }) {
  b.deel('kast');
  if (type === 'afval' || type === 'glasbak') {
    const groot = type === 'glasbak';
    if (groot) {
      b.buis(groen, [0, 0, 0], [0, 0.63, 0], 0.788, 12, 0.76);
      b.bol(k, 0, 0.59, 0, 0.777, 0.793, 0.777, 12);
      for (const s of Z) b.buis(ijzer, [0, 0.947, s * 0.622], [0, 0.964, s * 0.694], 0.149, 10);
      b.ring(staal, [0, 1.42, 0], 0.074, 0.022, 'z', 8, 4);
    } else {
      b.buis(k, [0, 0, 0], [0, 0.898, 0], 0.224, 10, 0.278);
      b.ring(staal, [0, 0.843, 0], 0.266, 0.031, 'y', 10, 4);
      b.buis(ijzer, [0, 0.894, 0], [0, 0.904, 0], 0.211, 10);
      for (const s of Z) b.blok(k, s * 0.222, 0.973, 0, 0.045, 0.244, 0.09);
      b.bol(k, 0, 1.113, 0, 0.308, 0.085, 0.303);
    }
  } else if (type === 'dorpstap') {
    b.buis(steen, [0, 0, 0], [0, 0.16, 0], 0.47, 10);
    b.buis(k, [0, 0.14, 0], [0, 1.18, 0], 0.114, 9, 0.086);
    b.bol(k, 0, 1.18, 0, 0.115, 0.141, 0.115);
    b.lijn(
      geelkoper,
      [
        [0, 0.99, 0],
        [0, 0.99, 0.263],
        [0, 0.908, 0.263],
      ],
      0.029
    );
    b.bol(geelkoper, 0, 1.02, 0.083, 0.051, 0.041, 0.046);
    b.blok(ijzer, 0, 0.168, 0.256, 0.312, 0.025, 0.224);
    for (let j = -2; j <= 2; j++) b.blok(zink, j * 0.055, 0.184, 0.256, 0.018, 0.009, 0.223);
  } else if (type === 'paal' || type === 'afzetter') {
    b.buis(k, [0, -0.074, 0], [0, 0.86, 0], 0.092, 8, 0.068);
    b.buis(licht, [0, 0.632, 0], [0, 0.76, 0], 0.083, 8);
    b.bol(k, 0, 0.861, 0, 0.079, 0.054, 0.079);
  } else if (type === 'beugels') {
    for (let j = -2; j <= 2; j++)
      b.lijn(
        k,
        [
          [j * 0.54, -0.068, -0.42],
          [j * 0.54, 0.737, -0.42],
          [j * 0.54, 0.815, -0.347],
          [j * 0.54, 0.815, 0.347],
          [j * 0.54, 0.737, 0.42],
          [j * 0.54, -0.068, 0.42],
        ],
        0.033,
        7
      );
  } else if (type === 'wegkast' || type === 'stroom') {
    b.blok(k, 0, 0.662, 0, 0.94, 1.37, 0.46);
    b.blok(ijzer, 0, 0.067, 0, 0.97, 0.175, 0.48);
    b.blok(staal, 0, 1.36, 0, 1.02, 0.051, 0.5);
    for (const s of Z) {
      b.blok(k, s * 0.229, 0.716, 0.239, 0.445, 1.087, 0.025);
      b.blok(ijzer, s * 0.063, 0.667, 0.27, 0.03, 0.106, 0.039);
      for (let j = 0; j < 4; j++) b.blok(staal, s * 0.235, 1.024 + j * 0.054, 0.259, 0.26, 0.018, 0.015);
    }
  } else if (type === 'pomp' || type === 'sleutel') {
    b.blok(staal, 0, 0.035, 0, 0.542, 0.086, 0.371);
    b.blok(k, 0, 0.632, 0, 0.181, 1.19, 0.166);
    b.buis(ijzer, [-0.3, 1.24, 0], [0.3, 1.24, 0], 0.034);
    b.lijn(
      band,
      [
        [0, 1.095, 0],
        [0.29, 0.975, 0],
        [0.337, 0.302, 0],
        [0.268, 0.189, 0.121],
        [0.134, 0.264, 0.14],
        [0.1, 0.607, 0.123],
      ],
      0.019
    );
    if (type === 'sleutel') {
      for (const s of Z) b.buis(staal, [s * 0.105, 1.166, 0], [s * 0.105, 1.166, 0.416], 0.034);
      for (let i = 0; i < 4; i++) {
        const x = -0.23 + i * 0.1;
        b.buis(ijzer, [x, 1.24, 0], [x, 0.73 - 0.09 * (i % 3), 0], 0.011, 4);
        b.buis(zink, [x, 0.73 - 0.09 * (i % 3), 0], [x, 0.63 - 0.09 * (i % 3), 0], 0.021, 5);
      }
    } else {
      b.buis(licht, [0, 1.064, 0.082], [0, 1.064, 0.105], 0.081, 10);
      b.lat(ijzer, [0, 1.064, 0.115], [0.042, 1.098, 0.115], 0.009);
    }
  } else {
    const automaat = type === 'parkermeter',
      h = automaat ? 1.64 : 1.31;
    b.blok(k, 0, h * 0.5, 0, 0.391, h, 0.287);
    b.blok(ijzer, 0, h - 0.285, 0.156, 0.32, 0.426, 0.04);
    b.blok(0x9cad9d, 0, h - 0.217, 0.184, 0.21, 0.128, 0.021);
    b.blok(automaat ? geel : blad, 0, h - 0.379, 0.184, 0.16, 0.038, 0.019);
    for (const s of Z) {
      if (!automaat) {
        b.buis(ijzer, [s * 0.194, 0.705, 0], [s * 0.251, 0.705, 0], 0.089, 7);
        b.lijn(
          band,
          [
            [s * 0.239, 0.7, 0],
            [s * 0.323, 0.34, 0],
            [s * 0.412, 0.22, 0],
            [s * 0.488, 0.32, 0],
            [s * 0.408, 0.76, 0],
            [s * 0.246, 0.968, 0],
          ],
          0.023
        );
        b.blok(ijzer, s * 0.245, 0.999, 0, 0.11, 0.154, 0.112);
      }
    }
    b.blok(staal, 0, h + 0.023, 0, 0.438, 0.073, 0.316);
  }
}
/** Meldt lantaarns, borden, banken en voorzieningen aan bij de catalogus. */
export function straat(reg) {
  for (const [naam, k, h, arm, kap] of [
    ['gracht', groen, 3.54, 'top', 'gas'],
    ['parklicht', ijzer, 3.31, 'top', 'melk'],
    ['kegel', staal, 3.86, 'top', 'schotel'],
    ['wijklicht', zink, 5.04, 'boog', 'led'],
    ['dubbellamp', staal, 7.24, 'dubbel', 'led'],
    ['dijklicht', zink, 5.87, 'recht', 'natrium'],
    ['havenlicht', groen, 6.12, 'schoor', 'led'],
    ['tuindorp', ijzer, 4.05, 'boog', 'natrium'],
  ])
    reg('lantaarn', naam, { k, h, arm, kap }, lamp);
  for (const [vorm, teken] of [
    ['rond', 'inrit'],
    ['rond', 'verbod'],
    ['rond', 'fiets'],
    ['driehoek', 'letop'],
    ['driehoek', 'bocht'],
    ['driehoek', 'kruising'],
    ['vierkant', 'parkeren'],
    ['vierkant', 'doodlopend'],
    ['ruit', 'voorrang'],
    ['stop', 'stop'],
    ['omgekeerd', 'geef_voor'],
  ])
    reg('verkeersbord', 'bord_' + teken, { vorm, teken }, bord);
  for (const [naam, k, rug, frame, lang] of [
    ['parkbank', eik, true, 'arm', false],
    ['kadebank', hout, false, 'steen', true],
    ['stadsbank', groen, true, 'staal', true],
    ['zitblok', eik, false, 'steen', false],
    ['bosbank', hout, true, 'staal', false],
  ])
    reg('zitplek', naam, { k, rug, frame, lang }, bank);
  for (const [type, k] of Object.entries({
    afval: groen,
    glasbak: 0x43825e,
    dorpstap: groen,
    paal: ijzer,
    afzetter: rood,
    beugels: zink,
    wegkast: 0x768077,
    stroom: 0x65706b,
    sleutel: rood,
    pomp: blauw,
    laadpunt: licht,
    parkermeter: blauw,
  }))
    reg('voorziening', type, { type, k }, service);
}
