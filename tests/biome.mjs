import { regionFor, mixFor, streekOp, strekenVan, bermVlekken, grasTint } from '../web3d/biome.js';
import { STREKEN } from '../web3d/streken.js';
import assert from 'node:assert/strict';
for (const [style, lat, ele, expected] of [
  ['Alpen en hoogland', 42.45, 1480, 'alpine'],
  ['Middellandse Zee', 43.77, 50, 'south'],
  ['Adriatische en Egeïsche kust', 44.1, 50, 'south'],
  ['Iberisch schiereiland', 38, 375, 'south'],
  ['Lage Landen', 53, 5, 'central'],
  ['Scandinavië', 61, 91, 'north'],
  ['Noordzeekust', 52, 8, 'coast'],
]) {
  const w = { europa: { styles: [style] }, origin: { lat, ele } };
  assert.equal(regionFor(w), expected);
  assert.equal(regionFor(w, 1500), 'alpine');
  assert(!mixFor(w, 1500).flat().includes('olive'));
}
// Streekgegevens: de juiste streek langs de route, en overal kloppende bloemenvlekken
const rit = { europa: { styles: ['Lage Landen', 'Midden-Europa'], traject: [[0, 'Lage Landen'], [0.5, 'Midden-Europa']] }, origin: { ele: 20 } }; // prettier-ignore
assert.equal(streekOp(rit, 0.2), STREKEN['Lage Landen']);
assert.equal(streekOp(rit, 0.7), STREKEN['Midden-Europa']);
assert.equal(streekOp(rit, 0.7, 1200), STREKEN['Alpen en hoogland']);
assert.equal(streekOp({ europa: { styles: ['Lage Landen', 'Midden-Europa'] } }), null); // oude wereld door twee streken
assert.equal(streekOp({ lario: true, europa: { styles: ['Alpen en hoogland'] } }), null);
assert(strekenVan(rit).length >= 2 && !strekenVan({ origin: {} }).length);
for (const [naam, s] of Object.entries(STREKEN))
  for (const seizoen of ['lente', 'zomer', 'herfst', 'winter']) {
    const v = bermVlekken(s, seizoen),
      gras = s.berm.find(p => p[2] === 'pluim')[0],
      som = v.reduce((a, r) => a + r[0], 0);
    assert(Math.abs(som - 1) < 1e-6, naam + seizoen + som);
    assert(v.at(-1)[0] >= 0.29 && v.at(-1)[2][gras] > 0, naam);
    assert(
      grasTint(s, seizoen).every(k => k > 0.5 && k < 2),
      naam
    );
  }
assert(grasTint(STREKEN['Lage Landen'], 'zomer').every(k => k === 1));
console.log('Regional vegetation and altitudes OK');
