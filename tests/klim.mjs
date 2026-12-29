// Klimmen uit het hoogteprofiel halen (web3d/klim.js): begin, eind, naam en geen valse klimmen op vlakke wegen.
import assert from 'node:assert/strict';
import { fijn, vakken, venster, vindKlimmen, hellingKleur, hellingLicht } from '../web3d/klim.js';
import { straks } from '../web3d/hoogtelijnen.js';

const profiel = (stukken, stap = 10) => {
  const dist = [0],
    ele = [20];
  for (const [lengte, helling] of stukken)
    for (let i = 0; i < lengte / stap; i++) {
      dist.push(dist.at(-1) + stap);
      ele.push(ele.at(-1) + stap * helling);
    }
  return { dist, ele };
};
// twee klimmen met een dal ertussen
let k = vindKlimmen(
  profiel([
    [800, 0],
    [600, 0.07],
    [500, -0.06],
    [700, 0.001],
    [1200, 0.05],
    [900, 0],
  ]),
  {
    road: {
      names: [
        [0, 'Dorpsstraat'],
        [780, 'Oude Bergweg'],
        [2000, ''],
      ],
    },
  }
);
assert.equal(k.length, 2);
assert.ok(Math.abs(k[0].van - 800) < 60 && Math.abs(k[0].tot - 1400) < 60, `${k[0].van}-${k[0].tot}`);
assert.ok(Math.abs(k[1].van - 2600) < 80 && Math.abs(k[1].tot - 3800) < 60, `${k[1].van}-${k[1].tot}`);
assert.ok(Math.abs(k[0].hoogte - 42) < 3);
assert.equal(k[0].naam, 'Oude Bergweg');
assert.equal(k[1].naam, null); // zonder straatnaam: 'Klim 2 van 2'
assert.equal(k[0].h.length, k[0].deel.length + 1);
// een klein vals plat halverwege knipt de klim niet doormidden
k = vindKlimmen(profiel([[300, 0], [500, 0.06], [120, -0.02], [500, 0.06], [600, 0]]), {}); // prettier-ignore
assert.equal(k.length, 1);
// vlak en golvend land geeft geen klimmen
assert.equal(vindKlimmen(profiel([[3000, 0]]), {}).length, 0);
assert.equal(vindKlimmen(profiel([[300, 0.02], [300, -0.02], [300, 0.02], [300, -0.02]]), {}).length, 0); // prettier-ignore
// op een trainingsrit gelden de blokken van de training
k = vindKlimmen(profiel([[2000, 0.03]]), {
  rit: { blokken: [{ soort: 'warming', van: 0, tot: 500 }, { soort: 'interval', van: 500, tot: 1500, naam: 'VAM-berg' }] },
}); // prettier-ignore
assert.deepEqual([k.length, k[0].naam, k[0].van, k[0].tot], [1, 'VAM-berg', 500, 1500]);
assert.equal(hellingKleur(0.12), hellingKleur(0.3));
for (const g of [-0.1, 0, 0.03, 0.06, 0.08, 0.2]) assert.match(hellingLicht(g), /^#[0-9a-f]{6}$/);
// het bord is fijn genoeg voor een kort steil stuk: 60 m van 14% midden in een klim van 5% (15.15)
k = vindKlimmen(profiel([[200, 0], [600, 0.05], [60, 0.14], [600, 0.05], [400, 0]]), {})[0]; // prettier-ignore
const G = fijn(k);
assert.ok((k.tot - k.van) / k.deel.length < 13, 'elke 10 m een punt');
assert.ok(Math.max(...G) > 0.12, `steilste stuk ${Math.max(...G)}`);
assert.ok(Math.max(...vakken(k, 250).map(v => v.pct)) < 0.1); // in grote vakken is dat uitgesmeerd
// 15.18: een korte klim in vakken van 50 m, een langere in vakken van 100 m
assert.deepEqual(venster(k, k.van, 24).stap, 100);
assert.deepEqual(venster({ van: 100, tot: 900 }, 100, 19), { van: 100, tot: 900, stap: 50, heel: true });
let V = vakken(k);
assert.ok(V.slice(0, -1).every(v => Math.abs(v.tot - v.van - 100) < 0.01));
assert.ok(V.at(-1).tot === k.tot && V.at(-1).tot - V.at(-1).van < 145);
// een klim van 8 km past niet: het bord schuift per 100 m mee, laat altijd zien waar je bent en eindigt op de top
const lang = { van: 300, tot: 8330 };
let vorige = null;
for (let d = 300; d < 8330; d += 7) {
  const w = venster(lang, d, 19);
  assert.ok(!w.heel && w.stap === 100 && w.van <= d && w.tot > d, `${d}: ${w.van}-${w.tot}`);
  assert.ok(w.van >= lang.van && w.tot <= lang.tot && (w.van - lang.van) % 100 === 0);
  assert.ok(w.tot - w.van > 1700 && w.tot - w.van < 2000);
  if (vorige) assert.ok(w.van - vorige.van === 0 || w.van - vorige.van === 100);
  vorige = w;
}
assert.equal(vorige.tot, lang.tot);
// de hellingmeter waarschuwt voor de eerste steile plek die eraan komt
const steil = profiel([[500, 0.02], [200, 0.1], [300, 0.02], [200, 0.13], [500, 0]]); // prettier-ignore
let s = straks(steil, 300);
assert.ok(Math.abs(s.over - 200) <= 10 && Math.abs(s.pct - 0.1) < 0.005, JSON.stringify(s));
assert.equal(straks(steil, 560), null); // je zit er al op, en het wordt niet steiler
assert.equal(straks(steil, 1690), null); // einde van de route
assert.equal(straks(profiel([[2000, 0.01]]), 100), null);
console.log('klimmen in orde');
