// Automatische kwaliteit (web3d/regelaar.js): op geen enkele computer mag er iets blijven knipperen.
import assert from 'node:assert';
import { Regelaar } from '../web3d/regelaar.js';

// nagebootste computer: vast + schaal² · pixels (milliseconden), scherm van hz beelden per seconde
function rit({
  vast,
  pixels,
  hz = 60,
  minuten = 20,
  max = 1,
  druk = () => 1,
  ruis = 0.08,
  min = 0.65,
  doel = 60,
  wacht = false,
}) {
  const log = [],
    stand = { schaduw: true, gras: 1 };
  let zaad = 7;
  const toeval = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;
  const r = new Regelaar({
    doel,
    schaal: { min, max, nu: max },
    trappen: [
      { naam: 'gras', doe: () => (stand.gras = 0.6) },
      { naam: 'zicht', doe: () => (stand.zicht = 800) },
    ],
  });
  for (let t = 0; t < minuten * 60;) {
    const ms =
      (vast * (stand.gras < 1 ? 0.85 : 1) + pixels * r.schaal.nu ** 2) * druk(t) * (1 + ruis * (toeval() - 0.5));
    // 'wacht': het scherm toont een beeld pas bij de volgende verversing
    let dt = (wacht ? Math.ceil(ms / (1000 / hz) - 1e-6) * (1000 / hz) : Math.max(1000 / hz, ms)) / 1000;
    if (toeval() < 0.002) dt += 0.15; // af en toe een hapering
    if (r.tik(dt)) log.push([Math.round(t), r.schaal.nu]);
    t += dt;
  }
  return { log, stand, schaal: r.schaal.nu, fps: r.fps, gedaan: r.gedaan };
}
// snelle pc: er verandert niets
let q = rit({ vast: 3, pixels: 6 });
assert.equal(q.log.length, 0, 'snelle pc blijft met rust');
// scherm van 144 Hz, 75 Hz: ook met rust
for (const hz of [75, 144]) assert.equal(rit({ vast: 5, pixels: 7, hz }).log.length, 0);
// precies op het randje: hier knipperde de oude regeling
q = rit({ vast: 7, pixels: 13 });
assert(q.log.length <= 9, `op het randje: ${q.log.length} wissels in 20 minuten`);
assert.equal(q.gedaan.length, 0, 'alleen de scherpte verandert');
assert(q.fps > 50, `fps ${q.fps}`);
// trage laptop: schaal naar beneden, daarna eenmalig minder gras en zicht, en dan rust
q = rit({ vast: 24, pixels: 20 });
assert.deepEqual(q.gedaan, ['gras', 'zicht']);
assert(q.log.filter(([t]) => t > 120).length <= 4, 'na twee minuten is het rustig');
// processor is de rem: minder scherpte helpt niet, dus het beeld blijft scherp en er gaat iets anders omlaag
q = rit({ vast: 24, pixels: 1.5 });
assert(q.schaal >= 0.99, `processor als rem: schaal ${q.schaal}`);
assert.deepEqual(q.gedaan, ['gras', 'zicht']);
assert(q.log.length <= 16, `processor als rem: ${q.log.length} wissels`);
// wisselend zwaar (dorp en veld om de minuut): geen heen en weer per minuut
q = rit({ vast: 6, pixels: 9, druk: t => (Math.floor(t / 60) % 2 ? 1.25 : 0.8) });
assert(q.log.length <= 14, `dorp en veld: ${q.log.length} wissels`);
// scherm dat op verversing wacht, net te zwaar voor 60: zonder ingrijpen springt het tussen 60 en 30
q = rit({ vast: 5, pixels: 12.5, wacht: true });
assert(q.schaal < 1 && q.fps > 52, `wachten op verversing: schaal ${q.schaal}, fps ${q.fps}`);
assert(q.log.length <= 11, `wachten: ${JSON.stringify(q.log)}`);
// televisie van 50 Hz: meer dan 50 kan niet, dus niets terugschroeven
assert.equal(rit({ vast: 4, pixels: 6, hz: 50, doel: 50, wacht: true }).log.length, 0);
console.log('OK regelaar');

// ------------------------------------------------------------------ 15.20.1, gevonden door ChatGPT
// de laptopstand van het nieuwe beeld: 0,72 x 0,8 = 0,576 werd afgerond 0,58, en dat bleef 'nog lager' kunnen
{
  const gedaan = [],
    stap = (naam, doe = () => {}, zichtbaar = false) => ({ naam, zichtbaar, doe: () => (gedaan.push(naam), doe()) }),
    r = new Regelaar({
      doel: 30,
      schaal: { min: 0.72, max: 1, nu: 0.85 },
      trappen: [
        stap('verte'),
        stap('scherpte', () => (r.schaal.min *= 0.8)),
        stap('gras', undefined, true),
        stap('bomen', undefined, true),
      ],
    }),
    tijd = {};
  let vorig = null,
    dubbel = 0;
  for (let t = 0; t < 120;) {
    const s = r.schaal.nu,
      dt = 1 / (s > 0.73 ? 15 : s > 0.59 ? 19 : 24);
    t += dt;
    if (r.tik(dt)) {
      const nu = `${r.schaal.nu} ${gedaan}`;
      if (nu === vorig) dubbel++;
      vorig = nu;
    }
    for (const g of gedaan) tijd[g] ??= t;
  }
  assert.equal(dubbel, 0, 'elke stap verandert iets');
  assert.deepEqual(gedaan, ['verte', 'scherpte', 'gras', 'bomen'], 'hij loopt niet vast op 58%');
  assert.equal(r.schaal.nu, 0.58);
  assert(
    tijd.gras - tijd.scherpte > 10 && tijd.bomen - tijd.gras > 10,
    'wat je ziet gaat pas weg als het traag blijft'
  );
}
// een druk kruispunt van 15 seconden kost geen gras of bomen
{
  const gedaan = [],
    r = new Regelaar({
      doel: 30,
      schaal: { min: 0.72, max: 1, nu: 0.85 },
      trappen: ['verte', 'zicht', 'gras', 'bomen'].map((naam, i) => ({
        naam,
        zichtbaar: i > 1,
        doe: () => gedaan.push(naam),
      })),
    });
  for (let t = 0; t < 120;) {
    const dt = 1 / (t > 40 && t < 55 ? 22 : 30);
    r.tik(dt);
    t += dt;
  }
  assert(!gedaan.includes('gras'), gedaan.join());
}
console.log('OK regelaar op een laptop');
