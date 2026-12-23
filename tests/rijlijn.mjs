// De fietser gaat vloeiend door de bocht (web3d/rijlijn.js): geen sprongen in richting of plek, en hij blijft op de weg.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { maakRijlijn, maakAfstand, veer } from '../web3d/rijlijn.js';

const G = Math.PI / 180;
function meet(R, L, breedte, v = 7) {
  const lijn = maakRijlijn(R, L, breedte);
  let maxStap = 0,
    maxHoek = 0,
    ver = -99,
    vorig = null;
  for (let d = 0; d < L; d += v / 60) {
    const q = lijn(d);
    if (vorig) {
      maxStap = Math.max(maxStap, Math.hypot(q.x - vorig.x, q.z - vorig.z));
      maxHoek = Math.max(maxHoek, Math.abs(q.h - vorig.h) / G);
    }
    vorig = q;
    let naar = 1e9;
    const j = Math.round(d / R.step);
    for (let i = Math.max(0, j - 12); i < Math.min(R.x.length, j + 12); i++)
      naar = Math.min(naar, Math.hypot(R.x[i] - q.x, R.z[i] - q.z));
    ver = Math.max(ver, naar - breedte(d) / 2);
  }
  return { maxStap: +(maxStap / (v / 60)).toFixed(2), maxHoek: +maxHoek.toFixed(2), ver: +ver.toFixed(2) };
}
// een haakse bocht met straal 4 m, eerst links dan rechts
const x = [],
  z = [];
let hx = 0,
  hz = 0,
  h = 0;
for (let s = 0; s < 400; s += 2) {
  x.push(hx);
  z.push(hz);
  if (s >= 100 && s < 106) h -= Math.PI / 2 / 3;
  if (s >= 250 && s < 256) h += Math.PI / 2 / 3;
  hx += Math.sin(h) * 2;
  hz -= Math.cos(h) * 2;
}
const haaks = meet({ x, z, step: 2 }, 398, () => 6, 4.5);
console.log('haakse bocht', haaks);
assert(haaks.maxHoek < 1.6 && haaks.ver < 0, 'hoek per beeld en binnen de weg');
for (const w of ['sierra', 'bergweide', 'marktdorp', 'veldzoom']) {
  const W = JSON.parse(readFileSync(new URL(`../europa/${w}/world/world.json`, import.meta.url))),
    b = d => W.road.width[Math.min(W.road.width.length - 1, Math.floor(d / 20))],
    r = meet(W.route, W.length, b);
  // zo ging het tot en met 15.2: de richting veranderde per punt van 2 m in één keer
  let oud = 0;
  for (let i = 4; i < W.route.x.length - 5; i++) {
    const a = j => Math.atan2(W.route.x[j + 3] - W.route.x[j - 3], -(W.route.z[j + 3] - W.route.z[j - 3]));
    oud = Math.max(oud, Math.abs(Math.sin(a(i + 1) - a(i))) / G);
  }
  console.log(w, r, 'sprong tot 15.2:', oud.toFixed(2), 'graden');
  assert(r.maxHoek < 1 && r.maxStap < 1.35 && r.ver < 0, w);
}
// metingen komen onregelmatig binnen: het beeld loopt toch gelijkmatig
const afst = maakAfstand();
let echt = 0,
  bericht = 0,
  volgende = 0,
  toen = null,
  hoogste = 0,
  laagste = 9;
for (let i = 0; i < 600; i++) {
  const t = i / 60;
  echt = 8 * t;
  if (t >= volgende) {
    bericht = echt - 8 * 0.03 * (i % 7) * 0.3;
    volgende = t + 0.1;
    toen = t;
  }
  const oud = afst.nu ?? 0,
    nu = afst(bericht + 8 * (t - toen), 8, 1 / 60);
  if (i > 120) {
    hoogste = Math.max(hoogste, (nu - oud) * 60);
    laagste = Math.min(laagste, (nu - oud) * 60);
  }
  afst.nu = nu;
}
console.log('snelheid in beeld bij 8 m/s:', laagste.toFixed(2), 'tot', hoogste.toFixed(2));
assert(laagste > 7.4 && hoogste < 8.6);
const s = { p: 0, v: 0 };
let top = 0;
for (let i = 0; i < 240; i++) top = Math.max(top, veer(s, 1, 5, 1 / 60));
assert(top <= 1.0001 && s.p > 0.99, 'veer schiet niet door');
console.log('OK rijlijn');
