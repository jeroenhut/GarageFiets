// Hoogteraster (web3d/raster.js): zelfde uitkomst als een simpele tabel, en randen van twee tegels blijven bestaan.
import assert from 'node:assert';
import { Hoogteraster } from '../web3d/raster.js';
const h = new Hoogteraster(),
  uit = new Float64Array(6);
const tegel = (i0, j0, f) => {
  for (let i = i0; i <= i0 + 100; i++) for (let j = j0; j <= j0 + 100; j++) f(i, j);
};
const y = (i, j) => i * 0.25 - j * 0.5;
const zet = (i, j) => h.zet(i, j, y(i, j), (i + j) % 2 === 0, i % 3 === 0, 0.5, 0.25, 0.125);
tegel(-100, -40, zet);
tegel(0, -40, zet); // deelt kolom 0 met de vorige
for (const [i, j] of [
  [-100, -40],
  [-1, 0],
  [0, 7],
  [33, 60],
  [100, 60],
]) {
  assert(h.punt(i, j, uit), `${i},${j}`);
  assert.deepEqual([...uit], [y(i, j), +((i + j) % 2 === 0), +(i % 3 === 0), 0.5, 0.25, 0.125]);
}
assert(!h.punt(101, 0, uit) && !h.punt(0, 61, uit));
tegel(-100, -40, (i, j) => h.weg(i, j));
assert(h.punt(0, 7, uit) && uit[0] === y(0, 7), 'rand van de tegel die blijft');
assert(!h.punt(-1, 0, uit));
tegel(0, -40, (i, j) => h.weg(i, j));
assert.equal(h.blokken.size, 0, 'geheugen vrij na het opruimen');
h.weg(5, 5); // weghalen wat er niet is mag
console.log('OK hoogteraster');
