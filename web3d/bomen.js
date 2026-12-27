// Bomen voor het nieuwe beeld (13.0), volledig in de speler gemaakt: geen modelbestanden, alles eigen werk.
// Per soort groeien drie varianten: stam, takken, bladtrossen op de kroonvorm, en per tros kaartjes met een twijg vol
// blaadjes. Drie detailniveaus uit dezelfde trossen, zodat ze in elkaar overgaan:
//   hi   dichtbij (±6000 driehoeken)   mid   tot ±200 m (±900)   ver   kruisvlak met een foto van de boom zelf
// De blaadjes worden hier getekend, per seizoen. De WebGL-weergave en de laptopstand houden packs/woodland.
import * as T from 'three';
import { crown, crownFar, bark as barkMaterial } from './gpu.js';

// w/h: breedte en hoogte in meters (gelijk aan packs/woodland, zodat plekken en schalen blijven kloppen)
// clear: deel van de hoogte zonder blad; shape(t): breedte van de kroon op relatieve hoogte t (0 = onderkant)
const round = t => Math.sqrt(Math.max(0, 1 - Math.pow(2 * t - 0.92, 2) / 1.18)),
  egg = t => Math.pow(Math.sin(Math.PI * Math.pow(t * 0.94 + 0.05, 0.72)), 0.72),
  column = t => Math.pow(Math.sin(Math.PI * Math.pow(t * 0.96 + 0.03, 0.62)), 0.55),
  spire = t => Math.pow(1 - t, 0.82) * (t < 0.06 ? 0.72 + t * 4.6 : 1),
  umbrella = t => Math.sqrt(Math.max(0, 1 - Math.pow((t - 0.34) / 0.68, 2)));
export const SPECIES = {
  oak: {
    h: 12.1,
    w: 13.4,
    clear: 0.25,
    shape: round,
    n: 104,
    leaf: 'lobe',
    size: 1.2,
    bark: 0x6b5d4c,
    green: [88, 0.39, 0.3],
  },
  beech: {
    h: 13.9,
    w: 12.4,
    clear: 0.24,
    shape: egg,
    n: 108,
    leaf: 'oval',
    size: 1.15,
    bark: 0x8c8a82,
    green: [92, 0.42, 0.33],
  },
  poplar: {
    h: 15.8,
    w: 6.6,
    clear: 0.12,
    shape: column,
    n: 96,
    leaf: 'heart',
    size: 1,
    bark: 0x77705f,
    green: [86, 0.34, 0.36],
    rise: 1.1,
  },
  birch: {
    h: 10.2,
    w: 7.4,
    clear: 0.28,
    shape: egg,
    n: 74,
    leaf: 'small',
    size: 0.95,
    bark: 0xd9d6cb,
    green: [91, 0.37, 0.34],
    droop: 0.5,
  },
  apple: {
    h: 4.9,
    w: 6.6,
    clear: 0.24,
    shape: round,
    n: 58,
    leaf: 'oval',
    size: 0.72,
    bark: 0x6c5b4a,
    green: [90, 0.36, 0.33],
    bloei: ['#fffaf2', '#fbe6e4'],
  },
  plane: {
    h: 11.1,
    w: 12.6,
    clear: 0.31,
    shape: round,
    n: 96,
    leaf: 'maple',
    size: 1.25,
    bark: 0xa09a83,
    green: [85, 0.36, 0.35],
  },
  meidoorn: {
    h: 5.6,
    w: 6.2,
    clear: 0.2,
    shape: round,
    n: 62,
    leaf: 'oval',
    size: 0.7,
    bark: 0x5c4b3f,
    green: [84, 0.36, 0.34],
    bloei: ['#fff6ec', '#fde3e2', '#f7c9d0'],
  },
  hazel: {
    h: 1.78,
    w: 2.5,
    clear: 0.02,
    shape: round,
    n: 34,
    leaf: 'oval',
    size: 0.42,
    bark: 0x6f5c45,
    green: [90, 0.4, 0.31],
    stems: 5,
  },
  olive: {
    h: 5.7,
    w: 7.6,
    clear: 0.22,
    shape: round,
    n: 62,
    leaf: 'slim',
    size: 0.78,
    bark: 0x746c5c,
    green: [78, 0.17, 0.44],
    ever: true,
  },
  // knot: dikte van de stam, die ophoudt waar de takken beginnen; plat: diepte van een geleide kroon
  knotwilg: {
    h: 5.4,
    w: 4.6,
    clear: 0.38,
    shape: round,
    n: 58,
    leaf: 'slim',
    size: 0.8,
    bark: 0x6b5b4b,
    green: [80, 0.26, 0.4],
    knot: 0.31,
  },
  leilinde: {
    h: 4.7,
    w: 4.4,
    clear: 0.46,
    shape: () => 1,
    n: 52,
    leaf: 'heart',
    size: 0.6,
    bark: 0x6f6252,
    green: [82, 0.42, 0.36],
    plat: 0.16,
  },
  treurwilg: {
    h: 10.4,
    w: 11.2,
    clear: 0.12,
    shape: egg,
    n: 104,
    leaf: 'slim',
    size: 1.15,
    bark: 0x6f6350,
    green: [76, 0.36, 0.42],
    droop: 0.85,
  },
  spruce: {
    h: 14.5,
    w: 7.2,
    clear: 0.05,
    shape: spire,
    n: 118,
    leaf: 'needle',
    size: 1.25,
    bark: 0x5d4634,
    green: [118, 0.3, 0.24],
    ever: true,
    whorl: true,
    droop: 0.34,
  },
  fir: {
    h: 17.1,
    w: 7.2,
    clear: 0.07,
    shape: spire,
    n: 126,
    leaf: 'needle',
    size: 1.25,
    bark: 0x6a5a4c,
    green: [128, 0.27, 0.25],
    ever: true,
    whorl: true,
    droop: 0.12,
  },
  pine: {
    h: 12.9,
    w: 10.6,
    clear: 0.5,
    shape: umbrella,
    n: 66,
    leaf: 'tuft',
    size: 1.15,
    bark: 0x84654f, // was 0x9a5f3c: in de schaduw werden de stammen donkerrood
    green: [100, 0.28, 0.3],
    ever: true,
  },
  cypress: {
    h: 10.2,
    w: 3.3,
    clear: 0.03,
    shape: column,
    n: 84,
    leaf: 'scale',
    size: 0.8,
    bark: 0x6d5a48,
    green: [104, 0.32, 0.22],
    ever: true,
    rise: 1.4,
  },
  // --- 15.14: bomen die een gebied zijn eigen gezicht geven (karakter.json)
  lork: {
    h: 14.6,
    w: 7.4,
    clear: 0.12,
    shape: spire,
    n: 92,
    leaf: 'needle',
    size: 1.2,
    bark: 0x7a5a45,
    green: [84, 0.42, 0.36],
    whorl: true,
    droop: 0.22,
  },
  steeneik: {
    h: 8.6,
    w: 9.4,
    clear: 0.2,
    shape: round,
    n: 96,
    leaf: 'small',
    size: 0.95,
    bark: 0x57503f,
    green: [92, 0.24, 0.23],
    ever: true,
  },
  parasolden: {
    h: 13.6,
    w: 12.6,
    clear: 0.68,
    shape: t => Math.sqrt(Math.max(0, 1 - Math.pow((t - 0.12) / 0.9, 2))),
    n: 72,
    leaf: 'tuft',
    size: 1.1,
    bark: 0x8b6547,
    green: [98, 0.34, 0.28],
    ever: true,
  },
  canarischeden: {
    h: 17.5,
    w: 7.8,
    clear: 0.34,
    shape: egg,
    n: 78,
    leaf: 'tuft',
    size: 1.35,
    bark: 0x7c4f38,
    green: [96, 0.3, 0.33],
    ever: true,
    droop: 0.25,
  },
  citrus: {
    h: 3.7,
    w: 3.9,
    clear: 0.2,
    shape: round,
    n: 54,
    leaf: 'oval',
    size: 0.62,
    bark: 0x6b5f4e,
    green: [104, 0.46, 0.25],
    ever: true,
    vrucht: ['#f08a1e', '#f39a2c', '#e87a14'],
  },
  amandel: {
    h: 4.6,
    w: 5.2,
    clear: 0.26,
    shape: round,
    n: 46,
    leaf: 'slim',
    size: 0.7,
    bark: 0x4d4038,
    green: [84, 0.3, 0.36],
    bloei: ['#fffdfa', '#fdf3ec'],
  },
  palm: {
    h: 9.4,
    w: 7.6,
    clear: 0.8,
    leaf: 'veer',
    size: 3.5,
    bark: 0x7d6a52,
    green: [92, 0.34, 0.31],
    ever: true,
    palm: true,
  },
};
const AUTUMN = {
  oak: [34, 0.62, 0.36],
  beech: [24, 0.72, 0.38],
  poplar: [48, 0.8, 0.46],
  birch: [46, 0.82, 0.48],
  lork: [42, 0.84, 0.47],
  amandel: [46, 0.6, 0.42],
  plane: [36, 0.6, 0.42],
};

function random(seed) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ------------------------------------------------------------------ blad
const CELL = 512; // 2 × 2 twijgen op één plaatje van 1024 px
function outline(c, kind, L) {
  // blaadje van (0,0) naar (0,-L)
  c.beginPath();
  c.moveTo(0, 0);
  if (kind === 'lobe') {
    for (const s of [1, -1]) {
      const pts = [
        [0.1, 0.12],
        [0.2, 0.2],
        [0.13, 0.3],
        [0.29, 0.42],
        [0.18, 0.53],
        [0.33, 0.68],
        [0.2, 0.78],
        [0.17, 0.92],
        [0, 1],
      ];
      if (s < 0) (pts.pop(), pts.reverse(), pts.push([0, 0]));
      let prev = null;
      for (const [x, y] of pts) {
        if (prev)
          c.quadraticCurveTo(s * prev[0] * L, -prev[1] * L, (s * (prev[0] + x) * L) / 2, (-(prev[1] + y) * L) / 2);
        prev = [x, y];
      }
      c.lineTo(s * prev[0] * L, -prev[1] * L);
    }
  } else if (kind === 'maple') {
    const p = [
      [0.12, 0.1],
      [0.42, 0.05],
      [0.33, 0.26],
      [0.56, 0.42],
      [0.36, 0.5],
      [0.34, 0.74],
      [0.17, 0.68],
      [0, 1],
    ];
    for (const [x, y] of p) c.lineTo(x * L, -y * L);
    for (const [x, y] of p.slice(0, -1).reverse()) c.lineTo(-x * L, -y * L);
  } else {
    const w = { oval: 0.34, heart: 0.5, small: 0.36, slim: 0.12 }[kind] * L,
      low = kind === 'heart' ? 0.02 : 0.16;
    c.bezierCurveTo(w * 1.25, -L * low, w * 0.95, -L * 0.72, 0, -L);
    c.bezierCurveTo(-w * 0.95, -L * 0.72, -w * 1.25, -L * low, 0, 0);
  }
  c.closePath();
}
const IJL = 3; // het ijle vak van de vier twijgen op de plaat
/** Palmblad: een nerf met aan weerskanten smalle slippen, vier net iets andere op de plaat. */
function drawVeren(spec, tone, seed) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = CELL * 2;
  const c = cv.getContext('2d', { willReadFrequently: true }),
    r = random(seed),
    [H, S, L] = tone;
  for (let cell = 0; cell < 4; cell++) {
    c.save();
    c.translate(((cell % 2) + 0.5) * CELL, (Math.floor(cell / 2) + 1) * CELL - 6);
    for (let i = 0; i < 74; i++) {
      const f = i / 74,
        y = -f * CELL * 0.95,
        lang = CELL * 0.4 * Math.pow(Math.sin(Math.PI * Math.min(1, 0.1 + f * 0.93)), 0.6) * (0.85 + r() * 0.2);
      for (const s of [-1, 1]) {
        const a = 0.62 + 0.55 * f + r() * 0.12;
        c.strokeStyle = `hsl(${H + r() * 12 - 6},${S * 100}%,${(L + r() * 0.16 - 0.08) * 100}%)`;
        c.lineWidth = 7 * (1 - 0.4 * f);
        c.lineCap = 'round';
        c.beginPath();
        c.moveTo(0, y);
        c.quadraticCurveTo(s * lang * 0.55, y - lang * 0.42 * a, s * lang * 0.93, y - lang * (0.32 * a - 0.1));
        c.stroke();
      }
    }
    c.strokeStyle = `hsl(${H - 24},${S * 90}%,${(L + 0.12) * 100}%)`;
    c.lineWidth = 8;
    c.beginPath();
    c.moveTo(0, 0);
    c.lineTo(0, -CELL * 0.94);
    c.stroke();
    c.restore();
  }
  return leafTexture(c.getImageData(0, 0, CELL * 2, CELL * 2), new T.Color().setHSL(H / 360, S, L * 0.8));
}
/**
 * Tekent de takjes met blad van een boomsoort op een plaat van twee bij twee vakken. De boom bestaat uit honderden
 * kaartjes met zo'n vak erop.
 */
function drawTwigs(spec, tone, bare, seed, bloei) {
  if (spec.palm) return drawVeren(spec, tone, seed);
  const cv = document.createElement('canvas');
  cv.width = cv.height = CELL * 2;
  const c = cv.getContext('2d', { willReadFrequently: true }),
    r = random(seed),
    [H, S, L] = tone,
    needles = /needle|tuft|scale/.test(spec.leaf);
  const col = (dl, dh = 0, ds = 0) =>
    `hsl(${H + dh},${Math.max(0, S + ds) * 100}%,${Math.min(0.9, Math.max(0.03, L + dl)) * 100}%)`;
  const wood = '#' + new T.Color(spec.bark).multiplyScalar(0.62).getHexString();
  for (let cell = 0; cell < 4; cell++) {
    c.save();
    c.beginPath();
    c.rect((cell % 2) * CELL + 3, Math.floor(cell / 2) * CELL + 3, CELL - 6, CELL - 6);
    c.clip();
    c.translate(((cell % 2) + 0.5) * CELL, (Math.floor(cell / 2) + 1) * CELL - 8);
    // twijg met zijtakjes; elk punt draagt blad
    const tips = [];
    const diep = needles ? 2 : 3,
      branch = (x, y, a, len, w, depth) => {
        const n = needles ? 7 : depth > 1 ? 5 : 8;
        let px = x,
          py = y;
        for (let i = 1; i <= n; i++) {
          a += (r() - 0.5) * 0.16;
          const nx = px + (Math.sin(a) * len) / n,
            ny = py - (Math.cos(a) * len) / n;
          c.strokeStyle = wood;
          c.lineWidth = w * (1 - (0.7 * i) / n);
          c.lineCap = 'round';
          c.beginPath();
          c.moveTo(px, py);
          c.lineTo(nx, ny);
          c.stroke();
          tips.push([nx, ny, a, depth, i / n]);
          if (depth < diep && i > 0 && i < n && (depth === 0 || i % 2)) {
            const s = (i + cell) % 2 ? 1 : -1;
            branch(
              nx,
              ny,
              a + s * (0.62 + r() * 0.3),
              len * (depth ? 0.42 : 0.58) * (1.08 - (0.5 * i) / n),
              w * 0.55,
              depth + 1
            );
          }
          px = nx;
          py = ny;
        }
      };
    // tot en met 15.12 liep een loofblad over de bovenrand heen: een kaarsrechte rand aan elke twijg
    branch(0, 0, (r() - 0.5) * 0.12, CELL * (needles ? 0.86 : 0.77), spec.leaf === 'needle' ? 9 : 7, 0);
    if (!bare) {
      if (needles) {
        const long = { needle: 25, tuft: 58, scale: 15 }[spec.leaf],
          per = { needle: 30, tuft: 22, scale: 17 }[spec.leaf];
        for (const pass of [0, 1])
          for (const [x, y, a, depth, f] of tips) {
            if (spec.leaf === 'tuft' && f < 0.45) continue;
            for (let k = 0; k < per; k++) {
              const s = k % 2 ? 1 : -1,
                b = a + s * (spec.leaf === 'tuft' ? r() * 1.5 : 0.45 + r() * 0.75),
                q = long * (0.65 + r() * 0.5) * (depth ? 1 : 1.1),
                ox = (r() - 0.5) * 7 - Math.sin(a) * r() * 28 * (depth ? 0.7 : 1),
                oy = (r() - 0.5) * 7 + Math.cos(a) * r() * 28 * (depth ? 0.7 : 1);
              c.strokeStyle = col(pass ? -0.02 + r() * 0.16 : -0.15 + r() * 0.07, r() * 12 - 6);
              c.lineWidth = spec.leaf === 'scale' ? 5.5 : 3;
              c.beginPath();
              c.moveTo(x + ox, y + oy);
              c.lineTo(x + ox + Math.sin(b) * q, y + oy - Math.cos(b) * q);
              c.stroke();
            }
          }
      } else {
        // blaadjes op ware grootte (15.5): een eikenblad is 10 cm, tot en met 15.4 waren het er van 25
        const len = { lobe: 50, oval: 43, heart: 42, small: 29, maple: 60, slim: 44 }[spec.leaf],
          per = { small: 5, slim: 5, maple: 3 }[spec.leaf] || 4;
        // eerst de achterste (donkere) laag, dan de voorste
        for (const pass of [0, 1])
          for (const [x, y, a, depth, f] of tips) {
            if (depth === 0 && f < 0.3) continue;
            for (let k = 0; k < per; k++) {
              // naar de punt van de twijg losser: een ijle rand in plaats van een dichte plaat
              // vak 3 is de buitenste twijg: weinig blad, zodat je er de lucht doorheen ziet
              if (r() < (cell === IJL ? 0.86 : 0.26) + (cell === IJL ? 0.04 : 0.3) * f * (depth ? 1 : 0.4)) continue;
              const q = len * (0.66 + r() * 0.5),
                dl = pass ? -0.04 + r() * 0.13 : -0.17 + r() * 0.08,
                dh = r() * 18 - 9;
              c.save();
              c.translate(x + (r() - 0.5) * 20, y + (r() - 0.5) * 20);
              c.rotate(a + (k % 2 ? 1 : -1) * (0.3 + r() * 1.25));
              c.scale(0.55 + r() * 0.45, 1); // blaadjes staan schuin op het beeld
              if (pass) {
                // slagschaduw op het blad eronder
                c.save();
                c.translate(1.5, 3.5);
                c.fillStyle = 'rgba(8,14,4,.3)';
                outline(c, spec.leaf, q * 1.04);
                c.fill();
                c.restore();
              }
              outline(c, spec.leaf, q);
              c.fillStyle = col(dl - 0.03, dh);
              c.fill();
              // de helft aan de lichtkant van de nerf
              c.clip();
              c.fillStyle = col(dl + 0.045, dh - 3);
              c.fillRect(0, -q * 1.1, q, q * 1.2);
              c.strokeStyle = col(dl + 0.1, dh - 4, -0.05);
              c.lineWidth = 1.1;
              c.beginPath();
              c.moveTo(0, 0);
              c.lineTo(0, -q * 0.94);
              c.stroke();
              c.restore();
            }
          }
        // bloesem: trosjes van vijf blaadjes langs de twijg
        if (bloei)
          for (const [x, y, , depth, f] of tips) {
            if (depth === 0 && f < 0.3) continue;
            for (let k = 0; k < 2; k++) {
              if (r() < (spec.maanden ? 0.84 : 0.55)) continue; // een struik in de berm blijft vooral groen
              const bx = x + (r() - 0.5) * 40,
                by = y + (r() - 0.5) * 46,
                s = 6 + r() * 5;
              c.fillStyle = bloei[Math.floor(r() * bloei.length)];
              for (let j = 0; j < 5; j++) {
                const a = (j * 6.283) / 5 + k;
                c.beginPath();
                c.arc(bx + Math.cos(a) * s * 0.72, by + Math.sin(a) * s * 0.72, s * 0.62, 0, 7);
                c.fill();
              }
              c.fillStyle = '#e5b45a';
              c.beginPath();
              c.arc(bx, by, s * 0.28, 0, 7);
              c.fill();
            }
          }
        // vruchten: sinaasappels tussen het blad
        if (spec.vrucht && cell < 2)
          for (const [x, y, , depth, f] of tips) {
            if (depth === 0 || f < 0.5 || r() < 0.93) continue;
            c.fillStyle = spec.vrucht[Math.floor(r() * spec.vrucht.length)];
            c.beginPath();
            c.arc(x, y + 12, 21 + r() * 6, 0, 7);
            c.fill();
            c.fillStyle = 'rgba(255,236,190,.5)';
            c.beginPath();
            c.arc(x - 7, y + 4, 7, 0, 7);
            c.fill();
          }
      }
    }
    c.restore();
  }
  return leafTexture(
    c.getImageData(0, 0, CELL * 2, CELL * 2),
    bare ? new T.Color(wood) : new T.Color().setHSL(H / 360, S, L * 0.8)
  );
}
// Kleur doorlopend achter het blad (geen zwarte randjes) en per verkleining evenveel dekking (bomen worden in de verte
// anders kaal: gemiddelde doorzichtigheid zakt onder de snijgrens).
const CUT = 0.42;
/**
 * Maakt van die plaat een textuur met verkleiningen waarin het blad even dicht blijft. Anders worden bomen in de
 * verte doorzichtig.
 */
function leafTexture(img, back) {
  const n = img.width,
    d = img.data,
    bg = [back.r, back.g, back.b].map(v => 255 * Math.pow(v, 1 / 2.2));
  // dekking per vak: samen genomen zou de ijle twijg in de verte net zo dicht worden als de andere drie
  const vak = (x, y, m) => (y >= m / 2 ? 2 : 0) + (x >= m / 2 ? 1 : 0),
    cover = [0, 0, 0, 0];
  for (let i = 0; i < d.length; i += 4) {
    const a = d[i + 3] / 255;
    for (let k = 0; k < 3; k++) d[i + k] = d[i + k] * a + bg[k] * (1 - a);
    if (a > CUT) cover[vak((i / 4) % n, Math.floor(i / 4 / n), n)] += 4 / (n * n);
  }
  const mips = [{ data: new Uint8Array(d.buffer), width: n, height: n }];
  let prev = new Float32Array(d);
  for (let s = n >> 1; s >= 1; s >>= 1) {
    const cur = new Float32Array(s * s * 4),
      p = s * 2;
    for (let y = 0; y < s; y++)
      for (let x = 0; x < s; x++)
        for (let k = 0; k < 4; k++)
          cur[(y * s + x) * 4 + k] =
            (prev[(y * 2 * p + x * 2) * 4 + k] +
              prev[(y * 2 * p + x * 2 + 1) * 4 + k] +
              prev[((y * 2 + 1) * p + x * 2) * 4 + k] +
              prev[((y * 2 + 1) * p + x * 2 + 1) * 4 + k]) /
            4;
    // versterking zoeken waarbij evenveel punten boven de snijgrens blijven
    const op = [0, 1, 2, 3].map(v => {
      const a = [];
      for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) if (vak(x, y, s) === v) a.push(cur[(y * s + x) * 4 + 3]);
      let lo = 0.6,
        hi = 6;
      for (let it = 0; it < 9; it++) {
        const m = (lo + hi) / 2;
        if (a.filter(q => q * m > CUT * 255).length < cover[v] * a.length) lo = m;
        else hi = m;
      }
      return hi;
    });
    const out = new Uint8Array(cur.length);
    for (let y = 0; y < s; y++)
      for (let x = 0; x < s; x++)
        for (let k = 0, i = (y * s + x) * 4; k < 4; k++)
          out[i + k] = Math.min(255, k === 3 ? cur[i + k] * op[vak(x, y, s)] : cur[i + k]);
    mips.push({ data: out, width: s, height: s });
    prev = cur;
  }
  const t = new T.DataTexture(mips[0].data, n, n, T.RGBAFormat);
  t.mipmaps = mips;
  t.generateMipmaps = false;
  t.colorSpace = T.SRGBColorSpace;
  t.magFilter = T.LinearFilter;
  t.minFilter = T.LinearMipmapLinearFilter;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}
let barkMap = null;
/** Textuur van boomschors, één voor alle soorten; de kleur komt van de stam. */
function barkTexture() {
  if (barkMap) return barkMap;
  const n = 256,
    cv = document.createElement('canvas');
  cv.width = cv.height = n;
  const c = cv.getContext('2d'),
    r = random(99);
  c.fillStyle = '#b9b2a6';
  c.fillRect(0, 0, n, n);
  for (let i = 0; i < 900; i++) {
    const x = r() * n,
      y = r() * n,
      l = 14 + r() * 46,
      v = Math.round(60 + r() * 170);
    c.strokeStyle = `rgba(${v},${v * 0.96},${v * 0.9},${0.16 + r() * 0.3})`;
    c.lineWidth = 1 + r() * 4;
    for (const [ox, oy] of [
      [0, 0],
      [n, 0],
      [0, -n],
    ]) {
      c.beginPath();
      c.moveTo(x - ox, y + oy);
      c.quadraticCurveTo(x - ox + r() * 10 - 5, y + oy + l / 2, x - ox + r() * 6 - 3, y + oy + l);
      c.stroke();
    }
  }
  barkMap = new T.CanvasTexture(cv);
  barkMap.wrapS = barkMap.wrapT = T.RepeatWrapping;
  barkMap.colorSpace = T.SRGBColorSpace;
  barkMap.anisotropy = 4;
  return barkMap;
}

// ------------------------------------------------------------------ groei
const VLAK = [
    [-0.5, 0],
    [0.5, 0],
    [0.5, 1],
    [-0.5, 1],
  ],
  KNIK = [
    [-0.5, 0],
    [0, 0],
    [0.5, 0],
    [0.5, 1],
    [0, 1],
    [-0.5, 1],
  ];
/** Verzamelt punten en driehoeken en maakt er aan het eind één model van. */
class Mesh {
  constructor() {
    this.p = [];
    this.n = [];
    this.u = [];
    this.c = [];
    this.i = [];
  }
  vert(p, n, u, v, r, g, b) {
    this.p.push(p.x, p.y, p.z);
    this.n.push(n.x, n.y, n.z);
    this.u.push(u, v);
    this.c.push(r, g, b);
    return this.p.length / 3 - 1;
  }
  // buis langs punten (Vector3 met straal in rad[])
  tube(pts, rad, sides, v0 = 0) {
    const t = new T.Vector3(),
      a = new T.Vector3(),
      b = new T.Vector3(),
      q = new T.Vector3(),
      n = new T.Vector3();
    let len = v0;
    const base = this.p.length / 3;
    pts.forEach((p, k) => {
      t.subVectors(pts[Math.min(pts.length - 1, k + 1)], pts[Math.max(0, k - 1)]).normalize();
      a.set(1, 0, 0.3).cross(t).normalize();
      b.crossVectors(t, a);
      if (k) len += p.distanceTo(pts[k - 1]);
      for (let s = 0; s <= sides; s++) {
        const f = (s / sides) * Math.PI * 2;
        n.copy(a).multiplyScalar(Math.cos(f)).addScaledVector(b, Math.sin(f));
        q.copy(p).addScaledVector(n, rad[k]);
        const shade = 0.62 + 0.38 * Math.min(1, p.y / 0.8);
        this.vert(q, n, (s / sides) * Math.max(1, Math.round(rad[0] * 5)), len * 0.7, shade, shade, shade);
      }
    });
    for (let k = 0; k < pts.length - 1; k++)
      for (let s = 0; s < sides; s++) {
        const o = base + k * (sides + 1) + s,
          w = sides + 1;
        this.i.push(o, o + 1, o + w + 1, o, o + w + 1, o + w);
      }
  }
  /** Het model voor three.js, met kleine getallen (bytes in plaats van floats) om geheugen te sparen. */
  geometry() {
    const g = new T.BufferGeometry(),
      norm = new Int8Array((this.n.length / 3) * 4),
      col = new Uint8Array((this.c.length / 3) * 4);
    for (let i = 0; i < this.n.length / 3; i++)
      for (let k = 0; k < 3; k++) {
        norm[i * 4 + k] = Math.round(Math.max(-1, Math.min(1, this.n[i * 3 + k])) * 127);
        col[i * 4 + k] = Math.round(Math.max(0, Math.min(1, this.c[i * 3 + k])) * 255);
      }
    for (let i = 3; i < col.length; i += 4) col[i] = 255;
    g.setAttribute('position', new T.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new T.BufferAttribute(norm, 4, true));
    g.setAttribute('uv', new T.Float32BufferAttribute(this.u, 2));
    g.setAttribute('color', new T.BufferAttribute(col, 4, true));
    g.setIndex(this.i);
    g.computeBoundingSphere();
    return g;
  }
}
const curve = (a, b, c, n) =>
  Array.from({ length: n + 1 }, (_, i) => {
    const t = i / n,
      s = 1 - t;
    return new T.Vector3(
      s * s * a.x + 2 * s * t * b.x + t * t * c.x,
      s * s * a.y + 2 * s * t * b.y + t * t * c.y,
      s * s * a.z + 2 * s * t * b.z + t * t * c.z
    );
  });
/** Een palm: één slanke, iets gebogen stam met een krans van veren. */
function palm(spec, seed) {
  const r = random(seed),
    { h, size } = spec,
    top = h * 0.84,
    bocht = (r() - 0.5) * 0.9,
    stam = t => new T.Vector3(bocht * t * t, t * top, Math.sin(t * 2.4) * 0.18 * bocht),
    hout = n => {
      const m = new Mesh();
      m.tube(
        Array.from({ length: n + 1 }, (_, i) => stam(i / n - (i ? 0 : 0.01))),
        Array.from({ length: n + 1 }, (_, i) => 0.17 * (i === 0 ? 1.7 : i === n ? 1.5 : 1.05 - (0.2 * i) / n)),
        n > 4 ? 9 : 5
      );
      return m.geometry();
    },
    kruin = stam(1),
    blad = (aantal, stukken) => {
      const g = new Mesh(),
        q = random(seed + 5),
        v = new T.Vector3(),
        n = new T.Vector3();
      for (let i = 0; i < aantal; i++) {
        const a = i * 2.399 + q() * 0.3,
          rij = i / aantal, // de jongste veren staan omhoog, de oudste hangen
          op = 1.25 - rij * 1.75 + q() * 0.16,
          L = size * (0.86 + q() * 0.22),
          b = L * 0.36,
          cel = Math.floor(q() * 4),
          ux = (cel % 2) * 0.5,
          uy = Math.floor(cel / 2) * 0.5,
          licht = 0.72 + 0.28 * (1 - rij) + q() * 0.06;
        let hoek = op,
          s = 0,
          y = kruin.y + 0.1,
          vorige = null;
        for (let k = 0; k <= stukken; k++) {
          const f = k / stukken;
          if (k) {
            s += (Math.cos(hoek) * L) / stukken;
            y += (Math.sin(hoek) * L) / stukken;
            hoek -= 1.75 / stukken; // de veer buigt door
          }
          const ids = [];
          for (const [kant, u] of [
            [-1, 0],
            [0, 0.25],
            [1, 0.5],
          ]) {
            v.set(
              kruin.x + Math.cos(a) * s - Math.sin(a) * kant * b,
              y - Math.abs(kant) * b * 0.34,
              kruin.z + Math.sin(a) * s + Math.cos(a) * kant * b
            );
            n.set(
              Math.cos(a) * 0.35 - Math.sin(a) * kant * 0.35,
              0.86,
              Math.sin(a) * 0.35 + Math.cos(a) * kant * 0.35
            ).normalize();
            ids.push(g.vert(v, n, ux + u, uy + (1 - f) * 0.5, licht, licht, licht * 0.96));
          }
          if (vorige)
            for (const j of [0, 1]) g.i.push(vorige[j], vorige[j + 1], ids[j + 1], vorige[j], ids[j + 1], ids[j]);
          vorige = ids;
        }
      }
      return g.geometry();
    };
  return {
    hi: { leaf: blad(34, 6), wood: hout(9) },
    mid: { leaf: blad(26, 3), wood: hout(4) },
    laag: { leaf: blad(14, 2), wood: hout(3) },
  };
}
/**
 * Laat een boom groeien: eerst trossen blad in de vorm van de kroon, dan takken ernaartoe. Hetzelfde `seed` geeft
 * altijd dezelfde boom.
 */
function grow(spec, seed, bare) {
  if (spec.palm) return palm(spec, seed);
  const r = random(seed),
    { h, w, clear } = spec,
    y0 = h * clear,
    ch = h - y0,
    R = w / 2;
  // --- trossen op en in de kroonvorm, met onderlinge afstand en wat bulten in de omtrek
  const lump = [r() * 6, r() * 6, r() * 6],
    bulge = (a, t) =>
      1 +
      0.1 * Math.sin(a * 3 + lump[0] + t * 5) +
      0.07 * Math.sin(a * 5 + lump[1]) +
      0.06 * Math.sin(t * 11 + lump[2]);
  const at = [],
    // minder en grotere trossen: de kroon leest als een stapel bollen met lucht ertussen, niet als één ruige bal
    trossen = spec.whorl || spec.rise ? spec.n : Math.round(spec.n * 0.7);
  let gap = Math.cbrt((ch * w * w) / trossen) * 0.62;
  for (let tries = 0; at.length < trossen && tries < 9000; tries++) {
    if (tries % 900 === 899) gap *= 0.86;
    let t = r(),
      a = r() * 6.283;
    if (spec.whorl) t = (Math.floor(t * 13) + 0.3 + r() * 0.3) / 13;
    const edge = R * spec.shape(t) * bulge(a, t);
    if (r() > 0.25 + 0.75 * (edge / R)) continue;
    const k = r() < 0.72 ? 0.8 + r() * 0.2 : Math.sqrt(r()) * 0.8,
      p = new T.Vector3(Math.cos(a) * edge * k * 0.9, y0 + t * ch * 0.94 + 0.02 * ch, Math.sin(a) * edge * k * 0.9);
    if (spec.whorl) p.y -= Math.hypot(p.x, p.z) * spec.droop;
    if (spec.plat) p.z *= spec.plat;
    if (at.some(o => o.distanceTo(p) < gap)) continue;
    p.edge = k;
    at.push(p);
  }
  // --- hout
  const wood = new Mesh(),
    woodMid = new Mesh(),
    thick = spec.knot || (spec.stems ? h * 0.012 : 0.017 * h + 0.008 * w + 0.04),
    lean = new T.Vector3((r() - 0.5) * 0.06 * h, 0, (r() - 0.5) * 0.06 * h),
    top = spec.knot ? clear + 0.03 : spec.whorl || spec.rise ? 0.97 : 0.78,
    stem = t =>
      new T.Vector3(
        lean.x * t * t + Math.sin(t * 5 + lump[0]) * 0.012 * h * t,
        t * h * top,
        lean.z * t * t + Math.cos(t * 4 + lump[1]) * 0.012 * h * t
      ),
    girth = t =>
      thick *
      (t < 0.03 ? 1.55 : t < 0.08 ? 1.18 : 1) *
      (spec.knot ? (t > 0.95 ? 0.7 : 0.86 + 0.42 * t * t) : Math.pow(1 - t * 0.93, 0.85));
  const levels = [-0.012, 0.03, 0.08, 0.18, 0.32, 0.48, 0.64, 0.82, 1];
  for (let s = 0; s < (spec.stems || 1); s++) {
    const a = (s / (spec.stems || 1)) * 6.28,
      off = t =>
        spec.stems ? new T.Vector3(Math.cos(a) * t * R * 0.6, 0, Math.sin(a) * t * R * 0.6) : new T.Vector3();
    wood.tube(
      levels.map(t => stem(t).add(off(t))),
      levels.map(girth),
      9
    );
    woodMid.tube(
      [-0.012, 0.06, 0.4, 1].map(t => stem(t).add(off(t))),
      [-0.012, 0.06, 0.4, 1].map(girth),
      5
    );
  }
  if (!spec.stems)
    for (const p of at) {
      const out = Math.hypot(p.x, p.z),
        from = spec.knot
          ? 0.97
          : Math.max(
              clear * 0.75,
              Math.min(0.96, (p.y - out * (spec.whorl ? -spec.droop * 0.6 : spec.rise || 0.72)) / (h * top))
            ),
        a = stem(from),
        m = new T.Vector3().lerpVectors(a, p, 0.5);
      m.y += spec.whorl ? out * 0.05 : out * 0.1;
      const rad = Math.min(girth(from) * (spec.knot ? 0.3 : 0.62), 0.018 + 0.011 * a.distanceTo(p));
      wood.tube(
        curve(a, m, p, 4),
        [1, 0.8, 0.6, 0.4, 0.18].map(k => k * rad),
        4
      );
      if (r() < (bare ? 1 : 0.3)) woodMid.tube(curve(a, m, p, 2), [rad, rad * 0.6, rad * 0.2], 3);
    }
  // --- blad: kaartjes rond elke tros
  const centre = new T.Vector3(0, y0 + ch * 0.45, 0),
    make = (cards, scale, salt, knik = 0) => {
      const g = new Mesh(),
        q = random(seed + salt),
        d = new T.Vector3(),
        u = new T.Vector3(),
        v = new T.Vector3(),
        nn = new T.Vector3(),
        o = new T.Vector3(),
        c0 = new T.Vector3(),
        bn = new T.Vector3(),
        spread = gapSpread;
      for (const p of at) {
        const tint = 0.9 + q() * 0.2,
          warm = 0.96 + q() * 0.08;
        // Losse twijgen die buiten de kroon steken (15.12.1): tot dan eindigde een boom tegen de lucht als een gladde bol.
        const los =
          spec.whorl || spec.plat || p.y < y0 + ch * 0.16 ? 0 : Math.round(cards * 0.34 * (p.edge > 0.78 ? 1 : 0.3));
        for (let k = 0; k < cards + los; k++) {
          const buiten = k >= cards;
          // richting waarin de twijg groeit: vanaf de tros naar buiten, iets naar het licht
          d.set(q() - 0.5, q() - 0.42, q() - 0.5).normalize();
          o.subVectors(p, centre).normalize();
          if (spec.whorl) {
            o.set(p.x, 0, p.z).normalize();
            d.multiplyScalar(0.55).addScaledVector(o, 0.9);
            d.y = -spec.droop * 0.5 + (q() - 0.5) * 0.35;
          } else {
            d.addScaledVector(o, 0.55);
            if (spec.rise) d.y += spec.rise * 0.7;
            if (spec.droop) d.y -= spec.droop;
          }
          d.normalize();
          const s = spec.size * scale * (0.78 + q() * 0.44) * (buiten ? 0.92 : 1);
          if (buiten) d.multiplyScalar(0.75).addScaledVector(o, 0.55).normalize();
          if (buiten && d.y < -0.35) d.setY(-0.35).normalize(); // geen losse twijg onder de boom
          c0.copy(p).addScaledVector(d, buiten ? spread * 0.3 + s * (0.05 + q() * 0.3) : -s * 0.25);
          c0.x += (q() - 0.5) * spread;
          c0.y += (q() - 0.5) * spread * 0.85;
          c0.z += (q() - 0.5) * spread * (spec.plat ? 0.5 : 1);
          u.set(q() - 0.5, spec.whorl ? 0.12 * (q() - 0.5) : q() - 0.5, q() - 0.5)
            .cross(d)
            .normalize();
          if (spec.whorl) u.set(-d.z, (q() - 0.5) * 0.5, d.x).normalize();
          const cell = buiten ? IJL : Math.floor(q() * 4),
            ux = (cell % 2) * 0.5,
            uy = Math.floor(cell / 2) * 0.5,
            ids = [];
          // Een twijg is geen plat vel: met knik buigt het kaartje als een dakje door, en hangt de punt iets (15.9).
          bn.crossVectors(u, d);
          const buig = knik * (0.75 + q() * 0.6) * (q() < 0.5 ? -1 : 1);
          for (const [a, b] of knik ? KNIK : VLAK) {
            v.copy(c0)
              .addScaledVector(u, a * s)
              .addScaledVector(d, b * s)
              .addScaledVector(bn, buig * s * (0.5 - Math.abs(a)) * (0.4 + b));
            if (knik) v.y -= b * b * s * 0.12;
            // belichting: vooral de bol van de hele kroon, en een beetje die van de tros. Tot en met 15.8 woog de tros het
            // zwaarst: dan is elke tros een losse bal met een gele en een zwarte kant.
            nn.subVectors(v, centre)
              .divideScalar(R)
              .multiplyScalar(spec.whorl ? 0.9 : 1.05)
              .add(o.subVectors(v, p).divideScalar((spread + s) * 1.7))
              .normalize();
            const depth = Math.min(1, Math.hypot(v.x / R, (v.y - centre.y) / (ch * 0.55), v.z / R)),
              under = 0.5 + 0.5 * Math.max(-1, Math.min(1, (v.y - p.y) / (spread * 0.9))),
              ao = (0.5 + 0.5 * Math.pow(depth, 1.3)) * (0.78 + 0.22 * under) * tint;
            ids.push(g.vert(v, nn, ux + (a + 0.5) * 0.5, uy + (1 - b) * 0.5, ao * warm, ao, ao * 0.96));
          }
          if (knik)
            g.i.push(ids[0], ids[1], ids[4], ids[0], ids[4], ids[5], ids[1], ids[2], ids[3], ids[1], ids[3], ids[4]);
          else g.i.push(ids[0], ids[1], ids[2], ids[0], ids[2], ids[3]);
        }
      }
      return g.geometry();
    };
  const gapSpread = Math.max(0.3 * spec.size, gap * 0.95);
  return {
    hi: { leaf: make(spec.whorl ? 16 : spec.plat ? 30 : 26, 0.96, 7, 0.34), wood: wood.geometry() },
    // tot en met 15.8 vijf kaartjes van ruim 2 m per tros: van opzij zag je grote platen
    mid: { leaf: make(spec.whorl ? 6 : spec.plat ? 12 : 11, 1.4, 13), wood: woodMid.geometry() },
    laag: { leaf: make(spec.whorl ? 3 : 5, 2.1, 13), wood: woodMid.geometry() }, // alleen voor de schaduw
  };
}

// ------------------------------------------------------------------ verre bomen: foto van de eigen boom
// uitsnede van de foto: bladkaartjes steken buiten de kroonmaat uit; te krap geeft platte toppen
const kader = s => ({ w: s.w * 0.5 + s.size * 1.2, lo: -0.05 * s.h, hi: s.h + s.size * 1.25 });
/** Fotografeert een boom van opzij. Die foto is de boom in de verte. */
function portrait(renderer, geos, leafMat, spec) {
  const px = 384,
    rt = new T.RenderTarget(px, px, {
      type: T.HalfFloatType,
      generateMipmaps: true,
      minFilter: T.LinearMipmapLinearFilter,
    });
  const s = new T.Scene(),
    leaf = new T.MeshBasicMaterial({
      map: leafMat.map,
      vertexColors: true,
      alphaTest: CUT,
      side: T.DoubleSide,
      color: leafMat.color,
    }),
    wood = new T.MeshBasicMaterial({ color: spec.bark, vertexColors: true });
  s.add(new T.Mesh(geos.leaf, leaf), new T.Mesh(geos.wood, wood));
  const cam = new T.OrthographicCamera(-kader(spec).w, kader(spec).w, kader(spec).hi, kader(spec).lo, 0.1, 80);
  cam.position.set(0, 0, 40);
  const old = renderer.getRenderTarget(),
    clear = renderer.getClearColor(new T.Color()),
    alpha = renderer.getClearAlpha(),
    tm = renderer.toneMapping;
  renderer.toneMapping = T.NoToneMapping;
  renderer.setClearColor(0x000000, 0);
  renderer.setRenderTarget(rt);
  renderer.render(s, cam);
  renderer.setRenderTarget(old);
  renderer.setClearColor(clear, alpha);
  renderer.toneMapping = tm;
  leaf.dispose();
  wood.dispose();
  return rt.texture;
}
/** Twee gekruiste vlakken voor de foto van de boom. */
function cross(spec) {
  const g = new Mesh(),
    p = new T.Vector3(),
    n = new T.Vector3(),
    { w, lo, hi } = kader(spec);
  for (const a of spec.plat ? [0, Math.PI / 2] : [0.2, 0.2 + Math.PI / 2]) {
    const id = [],
      smal = spec.plat && a ? 0.3 : 1;
    for (const [x, y] of [
      [-1, 0],
      [1, 0],
      [1, 1],
      [-1, 1],
    ]) {
      p.set(Math.cos(a) * x * w * smal, lo + y * (hi - lo), Math.sin(a) * x * w * smal);
      n.set(p.x / w, y ? 0.9 : -0.1, p.z / w).normalize();
      id.push(g.vert(p, n, (x + 1) / 2, 1 - y, 1, 1, 1));
    }
    g.i.push(id[0], id[1], id[2], id[0], id[2], id[3]);
  }
  return g.geometry();
}

const made = new Map();
/**
 * Een boomsoort in een seizoen, in verschillende vormen en met drie niveaus van detail. Wordt één keer gemaakt en
 * daarna hergebruikt.
 */
export function tree(name, season, renderer) {
  const spec = SPECIES[name];
  if (!spec) return null;
  const kind = spec.ever ? 'zomer' : season,
    key = name + kind;
  if (made.has(key)) return made.get(key);
  const seed = [...name].reduce((a, ch) => (Math.imul(a, 31) + ch.charCodeAt(0)) | 0, 7),
    bare = kind === 'winter';
  let tone = spec.green;
  if (kind === 'lente') tone = [tone[0] - 10, Math.min(0.62, tone[1] + 0.06), tone[2] + 0.08];
  if (kind === 'herfst') tone = AUTUMN[name] || [40, 0.6, 0.4];
  // een struik uit streken.js heeft eigen bloeimaanden (woodland.js)
  const inBloei = spec.maanden ? spec.bloeit : kind === 'lente' || (kind === 'zomer' && name === 'meidoorn'),
    bloei = spec.bloei && inBloei ? spec.bloei : null;
  const map = drawTwigs(spec, tone, bare, seed, bloei);
  const leafMat = crown(
      new T.MeshLambertMaterial({ map, vertexColors: true, side: T.DoubleSide, alphaTest: CUT }),
      spec.h,
      bare
    ),
    woodMat = barkMaterial(
      new T.MeshLambertMaterial({ map: barkTexture(), color: spec.bark, vertexColors: true }),
      spec.h
    );
  const variants = [],
    mids = [],
    laag = [];
  let first;
  for (let i = 0; i < 3; i++) {
    const g = grow(spec, seed + i * 101, bare);
    first ||= g;
    variants.push({
      parts: [
        { geo: g.hi.leaf, mat: leafMat },
        { geo: g.hi.wood, mat: woodMat },
      ],
    });
    mids.push({
      parts: [
        { geo: g.mid.leaf, mat: leafMat },
        { geo: g.mid.wood, mat: woodMat },
      ],
    });
    laag.push({
      parts: [
        { geo: g.laag.leaf, mat: leafMat },
        { geo: g.laag.wood, mat: woodMat },
      ],
    });
  }
  const photo = portrait(renderer, first.hi, leafMat, spec),
    far = crownFar(new T.MeshLambertMaterial({ side: T.DoubleSide, alphaTest: 0.3 }), photo);
  const entry = { variants, mids, laag, mat: far, geo: cross(spec), small: spec.h < 3 };
  made.set(key, entry);
  return entry;
}
