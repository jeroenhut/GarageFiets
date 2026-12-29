// Nieuw beeld op een laptop (15.19): schaduw en tempo volgen het profiel, de desktop blijft precies zoals hij was, en de
// Controleronde maakt onderscheid tussen wat de computer kan en wat je tijdens een rit ziet.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
const drie = new URL('../web3d/vendor/r187/', import.meta.url).href;
registerHooks({
  resolve(naam, bij, verder) {
    if (naam === 'three') naam = drie + 'build/three.module.js';
    return verder(naam, bij);
  },
});
const T = await import('three'),
  { PROFIELEN, SCHADUW, beginVan, metNieuwBeeld, profielVoor } = await import('../web3d/profiel.js'),
  { kijker, schaduwvak, NABIJ, MIDDEN, VAK } = await import('../web3d/lagen.js'),
  { NabijeBomen } = await import('../web3d/nabijebomen.js'),
  { meetKosten, rustig } = await import('../web3d/kosten.js'),
  { ritme, verdacht, rijTabel, kostenTabel } = await import('../web3d/controle.js');

// ------------------------------------------------------------------ profiel
assert.deepEqual(metNieuwBeeld(profielVoor('desktop')), { naam: 'desktop', licht: false, tempo: null });
for (const naam of ['laptop', 'zuinig']) {
  const p = metNieuwBeeld(profielVoor(naam));
  assert.equal(p.tempo, 30, 'het nieuwe beeld gaat op een laptop voor 30 rustige beelden');
  assert(p.pixels > PROFIELEN[naam].pixels, 'en het venster is scherper');
  assert.equal(p.drawDist, PROFIELEN[naam].drawDist, 'de rest van het profiel blijft gelden');
}
assert.equal(PROFIELEN.laptop.tempo, 60, 'klassiek beeld: ongewijzigd');

// ------------------------------------------------------------------ schaduwvakken
// de getallen van de desktop, zoals ze tot en met 15.18 in beeld.js stonden
assert.deepEqual(
  SCHADUW.vol.map(v => [v.tot, v.maat, v.elke, v.fase, v.ruim, v.draai, v.af, v.zacht]),
  [
    [16, 2048, 1, 0, 0, 0, 0.025, 2.6],
    [52, 2048, 2, 1, 2.5, 0.07, 0.06, 1.7],
    [150, 2048, 4, 2, 8, 0.07, 0.16, 1.3],
    [420, 2048, 8, 4, 22, 0.07, 0.42, 1.1],
  ]
);
const punten = s => s.reduce((q, v) => q + v.maat ** 2, 0);
assert(
  punten(SCHADUW.licht) < 0.25 * punten(SCHADUW.vol),
  'een laptop krijgt minder dan een kwart van de schaduwpunten'
);
for (const s of Object.values(SCHADUW)) {
  assert.equal(s[0].elke, 1, 'de schaduw van de fietser wordt elk beeld bijgewerkt');
  s.forEach((v, i) => assert(!i || v.tot > s[i - 1].tot, 'elk vak begint waar het vorige ophoudt'));
  // nooit twee verre vakken in hetzelfde beeld
  for (let b = 0; b < 48; b++) assert(s.filter((v, i) => i && b % v.elke === v.fase).length <= 1, `beeld ${b}`);
}
assert.deepEqual(beginVan(SCHADUW.vol), [0, 16, 52, 150]);
assert.deepEqual(beginVan(SCHADUW.licht), [0, 18]);

// Wat staat er in welke kaart? Fietser vlakbij, auto's en struiken overal behalve in een vak dat pas ver weg begint.
const lagen = s =>
  beginVan(s).map((begin, i) => {
    const c = new T.Object3D();
    schaduwvak(c, i, begin);
    const heeft = n => c.layers.isEnabled(n);
    assert(heeft(0) && heeft(VAK + i) && !heeft(VAK + i + 1));
    return [heeft(NABIJ), heeft(MIDDEN)];
  });
assert.deepEqual(lagen(SCHADUW.vol), [
  [true, true],
  [true, true],
  [false, true],
  [false, false],
]);
assert.deepEqual(lagen(SCHADUW.licht), [
  [true, true],
  [true, true],
]);
const oog = new T.Object3D();
kijker(oog);
assert(oog.layers.isEnabled(NABIJ) && !oog.layers.isEnabled(VAK));

// Bomen: vlakbij het nette schaduwmodel, daarachter het lichte, en het platte alleen ver weg. Met twee vakken dus nooit plat.
const deel = n => ({ parts: [{ geo: new T.BoxGeometry(2, 6, 2), mat: n }] }),
  soorten = { v: deel('v'), l: deel('l'), s: deel('s'), ver: deel('ver') },
  boom = { ...soorten, m: new T.Matrix4().makeTranslation(0, 3, -10), x: 0, y: 3, z: -10, schaal: 1 };
const model = s => {
  const b = new NabijeBomen(new T.Scene(), beginVan(s));
  b.zet([{ ...boom }]);
  return s.map((_, i) => {
    const licht = new T.DirectionalLight();
    licht.position.set(20, 40, -10);
    licht.target.position.set(0, 0, -10);
    Object.assign(licht.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 200 });
    licht.shadow.camera.updateProjectionMatrix();
    licht.updateMatrixWorld();
    licht.target.updateMatrixWorld();
    b.schaduw(i, licht);
    return [...b.vak[i].pool.keys()].map(v => v.parts[0].mat).join();
  });
};
assert.deepEqual(model(SCHADUW.vol), ['l', 's', 's', 'ver']);
assert.deepEqual(model(SCHADUW.licht), ['l', 's']);
assert.equal(new NabijeBomen(new T.Scene()).vak.length, 0, 'klassiek beeld: één gewone schaduwkaart');

// ------------------------------------------------------------------ wat kost elk onderdeel?
{
  const duur = { basis: 12, schaduw: 9, gras: 6 },
    aan = new Set(['schaduw', 'gras']);
  let beeld = 0;
  const teken = async () => {
    beeld++;
    const ms = duur.basis + [...aan].reduce((q, k) => q + duur[k], 0);
    return beeld % 15 === 9 ? ms + 80 : ms; // af en toe een hapering
  };
  const weg = k => () => (aan.delete(k), () => aan.add(k));
  const k = await meetKosten(
    teken,
    [
      ['gras', weg('gras')],
      ['schaduw', weg('schaduw')],
    ],
    12
  );
  assert.deepEqual([k.alles, k.na], [27, 27]);
  assert.deepEqual(
    k.zonder.map(z => [z.wat, z.scheelt]),
    [
      ['schaduw', 9],
      ['gras', 6],
    ]
  );
  assert.equal(aan.size, 2, 'na de meting staat alles weer aan');
  await assert.rejects(
    meetKosten(async () => (aan.size < 2 ? Promise.reject(new Error('stuk')) : 5), [['gras', weg('gras')]], 2)
  );
  assert.equal(aan.size, 2, 'ook als er iets misgaat');
  assert.equal(rustig([10, 10, 10, 90]), 10);
}

// ------------------------------------------------------------------ rijden met een grens
const gelijk = (ms, n = 240) => Array.from({ length: n }, () => ms);
let r = ritme(gelijk(33.4), 30);
assert.deepEqual([r.doel, r.fps, r.op_tijd, r.haperingen], [30, 29.9, 1, 0], 'rustig 30 is goed, geen hapering');
r = ritme([...gelijk(33.4, 180), ...gelijk(66.8, 60)], 30);
assert(r.op_tijd === 0.6 && r.haperingen === 60 && r.fps < 25, 'elk vierde beeld te laat, dat is 40% van de tijd');
assert(ritme([...gelijk(33.4, 60), 4000], 30).op_tijd < 0.4, 'een lange stilstand telt zwaar mee');
r = ritme([...gelijk(16.7, 230), ...gelijk(52, 10)], 60);
assert.equal(r.haperingen, 10, 'op 60 telt alles boven 50 ms, zoals altijd');
assert.equal(ritme([], 30).fps, 0);

const punt = (fps, ms_p95, doel, rijden) => ({ nr: 1, beeld: { fps, ms_p95 }, doel, rijden, fouten: [], schaal: 1 });
assert.deepEqual(verdacht(punt(41, 26, 30, ritme(gelijk(33.4), 30))), [], 'een laptop die 30 haalt is niet verdacht');
assert.equal(verdacht(punt(41, 26, 60)).length, 1, 'een desktop met 41 beelden wel');
assert.equal(verdacht(punt(41, 26)).length, 1, 'en een oud logboek zonder doel ook');
assert(
  verdacht(punt(28, 40, 30, ritme([...gelijk(33.4, 60), ...gelijk(66.8, 60)], 30))).some(t => /op tempo/.test(t)),
  'haalt de rit het tempo niet, dan staat dat erbij'
);

// ------------------------------------------------------------------ LEESMIJ.md
const P = [
  { nr: 4, rijden: { ...ritme(gelijk(33.4), 30), scherpte: 0.85, processor_ms: 9 }, trager_gezet: ['verte'] },
  {
    nr: 5,
    kosten: {
      alles: 30,
      na: 34,
      zonder: [
        { wat: 'gras en berm', scheelt: 4 },
        { wat: 'schaduwkaarten', scheelt: 8 },
      ],
    },
  },
  { nr: 6, kosten: { fout: 'stuk' } },
];
assert.match(rijTabel(P), /\| 4 \| 29\.9 van 30 \| 100% \| 0 \| 33\.4 ms \| 85% \| 9 ms \| verte \|/);
assert.match(
  kostenTabel(P),
  /gemiddeld 32\.0 ms[^]*schaduwkaarten \| 8\.0 ms \| 25%[^]*gras en berm \| 4\.0 ms \| 13%/
);
assert.equal(kostenTabel([P[0]]), '', 'zonder meting geen lege tabel');
console.log('laptopbeeld ok');

// ------------------------------------------------------------------ 15.20.1: een laptop die warm wordt
// Elk beeld iets trager, en geen enkel onderdeel kost iets. Dan mag er ook niets uitkomen (ChatGPT vond +3,5 tot -3,5 ms).
{
  const namen = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'],
    meet = async om => {
      let n = 0;
      const volgorde = [],
        k = await meetKosten(
          async () => 10 + 0.06 * n++,
          namen.map(w => [w, () => (volgorde.push(w), () => {})]),
          12,
          om
        );
      return { k, volgorde };
    },
    { k, volgorde } = await meet(false);
  assert(k.na - k.alles > 7, 'de proef wordt echt trager');
  for (const z of k.zonder) assert(Math.abs(z.scheelt) <= 0.6, `${z.wat}: ${z.scheelt}`);
  assert.deepEqual(volgorde, namen);
  assert.deepEqual((await meet(true)).volgorde, [...namen].reverse(), 'om en om de andere kant op');
}
console.log('warme laptop ok');
