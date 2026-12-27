// Kenmerken per gebied (web3d/karakter.json): compleet, met planten, dieren en materialen die bestaan, en met sneeuw en een
// boomgrens die kloppen met de hoogte en het jaargetijde.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { algemeen, floraOp, gebiedBij, groeikracht, karakterVan, sneeuwgrens } from '../web3d/karakter.js';

const lees = p => readFileSync(new URL(p, import.meta.url), 'utf8'),
  data = JSON.parse(lees('../web3d/karakter.json')),
  gebieden = JSON.parse(lees('../app3d/gebieden.json')),
  dieren = lees('../web3d/dieren.js'),
  bomen = lees('../web3d/bomen.js') + lees('../web3d/woodland.js'),
  id = i => data.gebieden.find(g => g.id === i);

// ---- 1. elk trainingsgebied heeft zijn eigen kenmerken, en wordt op zijn eigen plek gevonden
for (const g of gebieden) {
  const k = id(g.id);
  assert.ok(k, g.id + ' heeft geen kenmerken');
  assert.equal(gebiedBij(data, g).id, g.id, `${g.id}: op deze plek vindt de app een ander gebied`);
  assert.ok(k.km >= g.straal, `${g.id}: de kenmerken gelden niet tot de rand`);
  assert.equal(k.sneeuw.length, 4);
  for (const s of [...k.wei, ...(k.hoog || [])])
    assert.match(dieren, new RegExp(`\\n  ${s}: \\{`), `${g.id}: dier ${s}`);
  assert.match(dieren, new RegExp(`\\n  ${k.vogel}: \\{`), `${g.id}: vogel ${k.vogel}`);
  for (const [, naam] of k.flora) {
    const f = data.flora[naam];
    assert.ok(f, `${g.id}: beplanting ${naam}`);
    for (const boom of f.boom) assert.ok(bomen.includes(boom[2]), `${naam}: boom ${boom[2]}`);
  }
  assert.ok(k.flora.at(-1)[0] > 8000, `${g.id}: boven de laatste beplanting groeit ook iets`);
}
// geen twee gebieden zijn hetzelfde
const kaart = data.gebieden.map(g => JSON.stringify([g.flora, g.weg, g.rots, g.aarde, g.wei, g.bouw.muur, g.bouw.dak]));
assert.equal(new Set(kaart).size, kaart.length);

// ---- 2. hoogte en jaargetijde
const op = (i, ele) =>
  karakterVan(data, { origin: { lat: id(i).lat, lon: id(i).lon, ele }, route: { x: [0], z: [0] } });
const stelvio = op('stelvio', 1200);
assert.ok(sneeuwgrens(stelvio, 'winter') < 1300 && sneeuwgrens(stelvio, 'zomer') > 2700);
assert.ok(sneeuwgrens(stelvio, 'lente') < sneeuwgrens(stelvio, 'zomer'));
assert.equal(groeikracht(stelvio, 2700), 0, 'op de Stelvio staan bovenin geen bomen');
assert.equal(groeikracht(stelvio, 1200), 1);
const laag = groeikracht(stelvio, stelvio.boomgrens - 60);
assert.ok(laag > 0 && laag < 0.7, 'vlak onder de boomgrens blijven bomen laag');
for (const i of ['zuid-limburg', 'drenthe-vam', 'mallorca', 'calpe'])
  assert.ok(sneeuwgrens(op(i, 50), 'winter') > 350, `${i}: geen sneeuw in het laagland`);
assert.notDeepEqual(floraOp(op('tenerife', 0), 100), floraOp(op('tenerife', 0), 2000), 'Tenerife: kust en vulkaan');

// ---- 3. buiten de gebieden: hoe noordelijker, hoe lager
assert.ok(algemeen(68).boomgrens < algemeen(47).boomgrens && algemeen(68).sneeuw[3] < algemeen(47).sneeuw[3]);
assert.equal(gebiedBij(data, { lat: 48.85, lon: 2.35 }), null, 'Parijs hoort nergens bij');
assert.equal(gebiedBij(data, { lat: 50.518, lon: 5.24 }).id, 'ardennen', 'Hoei hoort bij de Ardennen');
console.log('Kenmerken per gebied OK');
