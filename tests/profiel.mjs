// Laptopstand, tempo, wegindex en tegelplan (15.10). Alles zonder videokaart.
import assert from 'node:assert';
import {
  PROFIELEN,
  Tempo,
  deelVoor,
  grasDeel,
  herken,
  kiesProfiel,
  korteNaam,
  pixelGrens,
  profielVoor,
} from '../web3d/profiel.js';
import { Regelaar } from '../web3d/regelaar.js';
import { celSleutel, maakWegindex } from '../web3d/wegindex.js';
import { addRoadMesh, clearMask, onSideRoad } from '../web3d/wegmasker.js';
import { tegelplan, voortgang, wachttijd } from '../web3d/tegelplan.js';

// ------------------------------------------------------------------ videokaart herkennen
const angle = (merk, naam, nr) => `ANGLE (${merk}, ${naam} (0x0000${nr}) Direct3D11 vs_5_0 ps_5_0, D3D11)`;
for (const [soort, vendor, arch, naam] of [
  ['desktop', 'nvidia', 'blackwell', angle('NVIDIA', 'NVIDIA GeForce RTX 5060', '2D05')], // de pc van de eigenaar
  ['desktop', 'nvidia', 'blackwell', angle('Intel', 'Intel(R) UHD Graphics 770', '4680')], // WebGL op de andere chip
  ['desktop', 'nvidia', 'blackwell', ''],
  ['laptop', 'nvidia', 'pascal', angle('NVIDIA', 'NVIDIA GeForce MX250', '1D13')],
  ['laptop', 'intel', 'gen-12lp', angle('Intel', 'Intel(R) Iris(R) Xe Graphics', '46A6')],
  ['laptop', 'intel', 'gen-12lp', ''],
  ['laptop', 'intel', 'xe-lpg', angle('Intel', 'Intel(R) Arc(TM) Graphics', '7D55')], // Core Ultra 1
  ['laptop', 'intel', 'xe-2lpg', angle('Intel', 'Intel(R) Arc(TM) 140V GPU (16GB)', '64A0')], // Core Ultra 2
  ['laptop', 'intel', 'xe-3lpg', angle('Intel', 'Intel(R) Arc(TM) B390 GPU', 'B080')], // Core Ultra 3: ingebouwd
  ['laptop', '', '', 'ANGLE (Intel, Intel(R) HD Graphics Direct3D11 vs_5_0 ps_5_0), or similar'], // Firefox
  ['desktop', 'intel', 'gen-12hp', angle('Intel', 'Intel(R) Arc(TM) A770 Graphics', '56A0')],
  ['desktop', 'intel', 'xe-2hpg', angle('Intel', 'Intel(R) Arc(TM) B580 Graphics', 'E20B')],
  ['desktop', 'intel', 'xe-2hpg', ''],
  // AMD: WebGPU zegt voor deze twee precies hetzelfde
  ['laptop', 'amd', 'rdna-3', angle('AMD', 'AMD Radeon(TM) 780M Graphics', '15BF')],
  ['desktop', 'amd', 'rdna-3', angle('AMD', 'AMD Radeon RX 7600', '7480')],
  ['onbekend', 'amd', 'rdna-3', ''],
  ['laptop', 'amd', 'rdna-3', angle('AMD', 'AMD Radeon(TM) 890M Graphics', '150E')],
  ['laptop', 'amd', 'rdna-2', angle('AMD', 'AMD Radeon(TM) Graphics', '1681')],
  ['laptop', 'amd', 'gcn-5', 'ANGLE (AMD, AMD Radeon(TM) RX Vega 10 Graphics Direct3D11 vs_5_0 ps_5_0)'],
  ['desktop', '', '', 'AMD Radeon RX 6700 XT'],
  ['laptop', 'qualcomm', 'adreno-7xx', ''],
  ['software', 'google', 'swiftshader', ''],
  ['onbekend', '', '', ''],
])
  assert.equal(herken({ vendor, arch, naam }), soort, `${vendor} ${arch} ${naam}`);
assert.equal(korteNaam(angle('AMD', 'AMD Radeon(TM) 780M Graphics', '15BF')), 'AMD Radeon 780M Graphics');
assert.equal(korteNaam('AMD Radeon RX 6700 XT'), 'AMD Radeon RX 6700 XT');

// ------------------------------------------------------------------ de desktop blijft zoals hij was
assert.deepEqual(PROFIELEN.desktop, { licht: false, tempo: null }, 'de desktop heeft geen enkele grens');
for (const s of ['desktop', 'onbekend', 'software']) assert.equal(kiesProfiel(null, s), 'desktop');
assert.equal(kiesProfiel('auto', 'laptop'), 'laptop');
assert.equal(kiesProfiel('desktop', 'laptop'), 'desktop', 'zelf kiezen gaat voor');
assert.equal(kiesProfiel('zuinig', 'desktop'), 'zuinig');
assert.equal(kiesProfiel('toString', 'laptop'), 'laptop', 'onzin in de opslag telt niet');
assert.equal(pixelGrens(2560, 1440, PROFIELEN.desktop.pixels, 1.5), 1.5);
const p = profielVoor('laptop');
p.grass = 0.1;
assert.equal(PROFIELEN.laptop.grass, 0.7, 'een rit verandert de tabel niet');

// ------------------------------------------------------------------ beeldpunten en gras
assert.equal(pixelGrens(1536, 864, 1.5e6, 1), 1, 'gewone laptop: even scherp als eerst');
assert(Math.abs(2560 * 1600 * pixelGrens(2560, 1600, 1.5e6, 1) ** 2 - 1.5e6) < 1);
assert.equal(pixelGrens(0, 0, 1.5e6, 1), 1, 'onzichtbaar venster: niets veranderen');
for (const g of [0.7, 0.45]) {
  const stroken = [-2, -1, 0, 1, 2, 3, 4, 5].map(s => grasDeel(g, s));
  assert(stroken[2] > g && stroken[7] < g, 'dichtbij voller dan ver');
  assert(Math.abs(stroken.reduce((a, b) => a + b) / 8 - g) < 0.02, 'samen niet duurder');
}

// ------------------------------------------------------------------ tempo
for (const [hz, doel, fps] of [
  [50, 30, 25],
  [59.94, 30, 29.97],
  [60, 30, 30],
  [75, 30, 37.5],
  [90, 60, 90],
  [120, 30, 30],
  [120, 60, 60],
  [144, 30, 28.8],
  [144, 60, 72],
  [165, 60, 55],
  [60, 60, 60],
  [50, 60, 50],
  [144, null, 144],
]) {
  assert(Math.abs(hz / deelVoor(hz, doel) - fps) < 0.01, `${doel} op ${hz} Hz`);
  const t = new Tempo(),
    beelden = [];
  let zaad = 5;
  const ruis = () => ((zaad = (zaad * 16807) % 2147483647) / 2147483647 - 0.5) * 2.4; // de klok van de browser rilt
  for (let i = 0; i < hz * 20; i++) if (t.mag((i * 1000) / hz + ruis(), hz, doel)) beelden.push(i);
  assert(Math.abs(beelden.length / 20 - fps) < 0.2, `${doel} op ${hz} Hz: ${beelden.length / 20}`);
  const stap = new Set(beelden.slice(1).map((b, i) => b - beelden[i]));
  assert.equal(stap.size, 1, `gelijkmatig: ${doel} op ${hz} Hz gaf stappen van ${[...stap]}`);
}
{
  // een trage computer wordt niet nog eens afgeremd, en na een pauze gaat het meteen door
  const t = new Tempo();
  assert([0, 41, 83, 125].every(nu => t.mag(nu, 60, 30)));
  assert(t.mag(90000, 60, 30) && !t.mag(90016, 60, 30) && t.mag(90033, 60, 30));
  assert(t.mag(5, 60, 30), 'klok terug na herladen');
}

// ------------------------------------------------------------------ regelaar met de trappen van de laptop
function laptop(ms, hz = 60) {
  const stand = { tempo: 60 },
    klok = new Tempo(),
    r = new Regelaar({
      doel: 60,
      schaal: { min: 0.85, max: 1, nu: 1 },
      trappen: [
        { naam: 'verte', doe: () => (stand.verte = 1) },
        { naam: 'zicht', doe: () => (stand.zicht = 1) },
        { naam: '30 beelden', doe: () => ((stand.tempo = 30), (r.doel = 30), (r.processor = 0)) },
        { naam: 'gras', doe: () => (stand.gras = 1) },
      ],
    });
  const v = 1000 / hz;
  let vorig = 0;
  for (let nu = 0; nu < 300000;) {
    if (klok.mag(nu, hz, stand.tempo)) {
      if (nu) r.tik((nu - vorig) / 1000);
      vorig = nu;
      nu += Math.max(v, Math.ceil(ms(r.schaal.nu, stand) / v - 1e-6) * v);
    } else nu += v;
  }
  return { stand, r };
}
let q = laptop(s => 4 + 8 * s * s);
assert.deepEqual([q.r.gedaan, q.r.schaal.nu], [[], 1], 'snelle laptop: 60 en niets eenvoudiger');
q = laptop(s => 8 + 14 * s * s);
assert.deepEqual(q.r.gedaan, ['verte', 'zicht', '30 beelden'], 'eerst de verte, dan het tempo, dichtbij niets');
assert.equal(q.r.schaal.nu, 1, 'op 30 beelden weer helemaal scherp');
assert(Math.abs(q.r.fps - 30) < 0.5);

// ------------------------------------------------------------------ wegindex: zelfde antwoord als de oude met tekst
function oud(route, breed, omit) {
  const cells = new Map();
  route.x.forEach((_, i) => {
    if (omit?.[i]) return;
    const k = Math.floor(route.x[i] / 10) + ',' + Math.floor(route.z[i] / 10);
    (cells.get(k) || cells.set(k, []).get(k)).push(i);
  });
  return (x, z, marge, d = null) => {
    for (let a = -2; a <= 2; a++)
      for (let b = -2; b <= 2; b++)
        for (const i of cells.get(Math.floor(x / 10) + a + ',' + (Math.floor(z / 10) + b)) || []) {
          if (d !== null && Math.abs(i * route.step - d) < 40) continue;
          const w = breed(i * route.step) / 2 + marge;
          if ((x - route.x[i]) ** 2 + (z - route.z[i]) ** 2 < w * w) return true;
        }
    return false;
  };
}
{
  // haarspelden door alle vier de kwadranten, met een stuk heen en terug
  const route = { step: 2, x: [], z: [] },
    omit = [];
  for (let i = 0; i < 1500; i++) {
    const rij = Math.floor(i / 100),
      f = (i % 100) / 100;
    route.x.push((rij % 2 ? 1 - f : f) * 200 - 100);
    route.z.push(rij * 14 - 100 + (f > 0.95 ? (f - 0.95) * 280 : 0));
    omit.push(i > 700 && i < 760);
  }
  const breed = d => 4 + 3 * Math.sin(d / 90),
    A = oud(route, breed, omit),
    B = maakWegindex(route, breed, omit);
  let raak = 0,
    zaad = 11;
  const toeval = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;
  for (let n = 0; n < 30000; n++) {
    const x = n % 7 ? toeval() * 260 - 130 : Math.round(toeval() * 26 - 13) * 10, // ook precies op een celrand
      z = toeval() * 260 - 130,
      m = toeval() * 3 - 0.4,
      d = n % 2 ? toeval() * 3000 : null;
    const a = A(x, z, m, d);
    assert.equal(B(x, z, m, d), a, `${x}, ${z}, ${m}, ${d}`);
    raak += a;
  }
  assert(raak > 5000 && raak < 25000, `zinnige proef: ${raak}`);
  const gezien = new Set();
  for (let i = -300; i < 300; i++) for (let j = -300; j < 300; j++) gezien.add(celSleutel(i, j));
  for (const e of [-524288, 524287]) for (const i of [-1, 0, 1]) gezien.add(celSleutel(i, e));
  assert.equal(gezien.size, 600 * 600 + 6);
}
{
  // zijwegmasker over de nul heen, en ver van huis
  for (const o of [0, -70000]) {
    clearMask();
    const xyz = [-9, 0, -2, 9, 0, -2, 9, 0, 2, -9, 0, -2, 9, 0, 2, -9, 0, 2].map((v, i) => (i % 3 === 1 ? 0 : v + o));
    const position = {
      count: 6,
      getX: i => xyz[i * 3],
      getZ: i => xyz[i * 3 + 2],
    };
    addRoadMesh({ attributes: { position }, index: null });
    assert(onSideRoad(o - 8, o, 0) && onSideRoad(o + 8, o + 1.4, 0) && onSideRoad(o, o - 1.9, 0));
    assert(!onSideRoad(o, o + 3, 0) && onSideRoad(o, o + 2.3, 0.5) && !onSideRoad(o + 12, o, 0.5));
  }
}

// ------------------------------------------------------------------ tegelplan: laden en balk zijn het eens
for (const maat of [250, 500]) {
  const tegels = [];
  for (let i = -8; i < 8; i++) for (let j = -8; j < 8; j++) tegels.push({ id: `${i}_${j}`, x: i * maat, z: j * maat });
  const plan = (hoek, x = 60, z = 30) => {
    const r = [Math.sin(hoek), -Math.cos(hoek)];
    return tegelplan({
      tegels,
      maat,
      hier: { x, z },
      rij: r,
      kijk: r,
      voor: [0.3, 0.55, 0.8].map(f => ({ x: x + r[0] * f * 580, z: z + r[1] * f * 580 })),
    });
  };
  for (const hoek of [0, 1, 2.5, 4]) {
    const geladen = new Map(),
      zicht = 580;
    // laden zoals streamTiles: drie tegelijk, dichtstbij eerst
    for (let ronde = 0; ronde < 40; ronde++) {
      let bezig = 0;
      for (const { t, d } of plan(hoek)) if (d < zicht && !geladen.has(t.id) && bezig++ < 3) geladen.set(t.id, 'ready');
      if (!bezig) break;
    }
    let v = voortgang(plan(hoek), zicht, id => geladen.get(id));
    assert(
      v.nodig > (maat < 500 ? 6 : 2) && v.klaar === v.nodig && v.mislukt === 0,
      `richting ${hoek}: ${v.klaar} van ${v.nodig}`
    );
    geladen.set(plan(hoek)[2].t.id, 'error');
    v = voortgang(plan(hoek), zicht, id => geladen.get(id));
    assert(v.klaar === v.nodig && v.mislukt === 1, 'een mislukt stuk houdt de balk niet tegen');
  }
  const nu = plan(0);
  assert(nu.every((q, i) => !i || nu[i - 1].d <= q.d));
  assert(nu[0].t.id === '0_0' || nu[0].t.id === '0_-1', 'waar je staat eerst');
}
assert.deepEqual([1, 2, 3, 5, 9, 40].map(wachttijd), [3000, 6000, 12000, 48000, 60000, 60000]);
console.log('OK profiel, tempo, wegindex en tegelplan');
