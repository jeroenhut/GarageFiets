import { regionFor, mixFor } from '../web3d/biome.js';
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
console.log('Regional vegetation and altitudes OK');
