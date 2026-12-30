// Testronde langs alle werelden: een korte ronde kiest goed verdeelde plekken, en stilstand wordt gezien (web3d/testronde.js).
import assert from 'node:assert/strict';
globalThis.document = { hidden: false, getElementById: () => null };
const { pickPoints } = await import('../web3d/controle.js');
const { bewaak, duur } = await import('../web3d/testronde.js');

const W = { length: 60000, route: { y: Array.from({ length: 6001 }, (_, i) => Math.sin(i / 300) * 80), step: 10 } };
W.let_op = Array.from({ length: 45 }, (_, i) => ({ d: 700 + i * 1300, wat: 'brug', kant: 0 }));
const ctx = { R: { W }, gradeAt: d => Math.sin(d / 900) / 10, cornerCap: d => 8 + Math.sin(d / 500) * 5, stops: [] };
const lang = pickPoints(ctx, []),
  kort = pickPoints(ctx, [], 20);
assert.ok(lang.length > 45 && kort.length === 20, `${lang.length} en ${kort.length}`);
assert.ok(kort[0].d < 100 && kort.at(-1).d > 59000, 'begin en einde horen erbij');
const gat = Math.max(...kort.slice(1).map((p, i) => p.d - kort[i].d));
assert.ok(gat < 8000 && new Set(kort).size === 20, `grootste gat ${gat} m`);

// alles gaat goed; het staat stil; het venster is uit beeld
const slaap = ms => new Promise(r => setTimeout(r, ms));
assert.equal(
  await bewaak(
    slaap(30).then(() => 'af'),
    1,
    undefined,
    10
  ),
  'af'
);
await assert.rejects(bewaak(slaap(500), 0.05, undefined, 10), /niets meer/);
let t = 0;
const tik = setInterval(() => t++, 8);
assert.equal(
  await bewaak(
    slaap(200).then(() => 'loopt'),
    0.05,
    () => t,
    10
  ),
  'loopt'
);
clearInterval(tik);
document.hidden = true;
assert.equal(
  await bewaak(
    slaap(200).then(() => 'verborgen'),
    0.05,
    undefined,
    10
  ),
  'verborgen'
);
await assert.rejects(bewaak(Promise.reject(new Error('stuk')), 1), /stuk/);

assert.equal(duur(5, true), '15 minuten');
assert.equal(duur(35, false), '4 uur');
assert.equal(duur(35, true), '2 uur');
console.log('OK testronde');
