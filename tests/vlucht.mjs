// De openingsvlucht (web3d/vlucht.js): begint hoog, zakt vloeiend en eindigt precies op de plek van de gewone camera.
import assert from 'node:assert/strict';
import { baan } from '../web3d/vlucht.js';
const ik = { x: 10, y: 5, z: -20 },
  want = { x: 9, y: 7.6, z: -11.6 },
  look = { x: 11, y: 6, z: -30 },
  land = { x: 40, y: 8, z: -300 };
const P = Array.from({ length: 301 }, (_, i) => baan(i / 300, ik, want, look, land));
const [a, z] = [P[0], P.at(-1)];
assert.ok(a.y - ik.y > 130 && Math.hypot(a.x - ik.x, a.z - ik.z) > 400);
assert.ok(
  Math.hypot(z.x - want.x, z.y - want.y, z.z - want.z) < 0.01 && Math.hypot(z.kx - look.x, z.kz - look.z) < 0.01
);
for (let i = 1; i < P.length; i++) assert.ok(P[i].y <= P[i - 1].y + 0.05, 'de camera stijgt halverwege');
// geen sprongen: de richting en de snelheid veranderen geleidelijk
const v = P.slice(1).map((p, i) => Math.hypot(p.x - P[i].x, p.y - P[i].y, p.z - P[i].z));
assert.ok(Math.max(...v.slice(1).map((q, i) => Math.abs(q - v[i]))) < 0.35, 'schok in de snelheid');
// boven de huizen tot vlak achter de fietser
for (const p of P) if (Math.hypot(p.x - ik.x, p.z - ik.z) > 32) assert.ok(p.y - ik.y > 11);
console.log('openingsvlucht in orde');
