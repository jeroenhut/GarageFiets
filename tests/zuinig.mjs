// Tijdens het rijden gaat alleen naar de videokaart wat echt verandert (15.18): bomen per model, gebouwdetails per stuk.
// Elke stap wordt vergeleken met alles opnieuw opbouwen: het beeld moet precies gelijk blijven.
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
  { Groep } = await import('../web3d/nabijebomen.js'),
  { registerDetails, updateDetails } = await import('../web3d/lod.js');

let zaad = 7;
const kans = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;

// ---- bomen: drie modellen van twee onderdelen, en een blik die over een rij van 400 bomen schuift
const model = () => ({ parts: [0, 1].map(() => ({ geo: new T.BufferGeometry(), mat: null })) }),
  modellen = [model(), model(), model()],
  bomen = Array.from({ length: 400 }, (_, i) => ({
    x: i * 3,
    v: modellen[kans() < 0.7 ? 0 : kans() < 0.7 ? 1 : 2],
    m: new T.Matrix4().makeTranslation(i * 3, 0, kans() * 20),
  })),
  scene = new T.Scene(),
  groep = new Groep(scene, 0, true);
let geschreven = 0,
  alles = 0;
for (let stap = 0; stap < 300; stap++) {
  // heen, stilstaan, en weer terug: bomen verdwijnen en komen terug in beeld
  const nul = stap < 140 ? stap * 5 : stap < 160 ? 700 : 700 - (stap - 160) * 4,
    zicht = bomen.filter(b => b.x > nul && b.x < nul + 180);
  const voor = [...groep.pool.values()].flat().reduce((s, im) => s + im.instanceMatrix.version, 0);
  groep.vul(zicht, b => b.v);
  geschreven += [...groep.pool.values()].flat().reduce((s, im) => s + im.instanceMatrix.version, 0) - voor;
  for (const v of modellen) {
    const hoort = zicht.filter(b => b.v === v),
      ims = groep.pool.get(v);
    alles += hoort.length ? 2 : 0;
    if (!hoort.length) {
      assert.ok(!ims || ims.every(im => !im.visible));
      continue;
    }
    for (const im of ims) {
      assert.ok(im.visible && im.count === hoort.length);
      const m = new T.Matrix4();
      hoort.forEach((b, k) => (im.getMatrixAt(k, m), assert.deepEqual(m.elements, b.m.elements.map(Math.fround))));
    }
  }
}
assert.ok(geschreven < 0.75 * alles, `${geschreven} van ${alles}`);
// andere bomen op dezelfde plek in de rij: wel bijwerken
const versie = groep.pool.get(modellen[0])[0].instanceMatrix.version;
groep.vul([{ v: modellen[0], m: new T.Matrix4().makeTranslation(9, 9, 9) }], b => b.v);
assert.ok(groep.pool.get(modellen[0])[0].instanceMatrix.version > versie);

// ---- gebouwdetails: 400 kleine driehoeken verspreid over 500 meter
const plek = [];
for (let i = 0; i < 400; i++) {
  const x = kans() * 500,
    z = kans() * 60,
    plat = i % 3 === 0;
  plek.push(x, 1, z, x + 1, 1, z, x, plat ? 1 : 2, z + (plat ? 1 : 0));
}
const g = new T.BufferGeometry();
g.setAttribute('position', new T.BufferAttribute(new Float32Array(plek), 3));
g.computeVertexNormals();
const tegel = {},
  mesh = new T.Mesh(g);
registerDetails(tegel, 'b_trim', mesh);
const { parts, index } = tegel.details[0];
let keren = 0,
  gestuurd = 0;
for (let x = -200; x < 700; x += 7) {
  const voor = index.version,
    was = [tegel.dx, tegel.dz];
  updateDetails(tegel, x, 30, 1);
  if (tegel.dx !== was[0]) keren++;
  gestuurd += index.version - voor;
  const hoort = [];
  for (const p of parts) {
    const d = (tegel.dx - p.x) ** 2 + (tegel.dz - p.z) ** 2;
    if (d <= 163 ** 2) hoort.push(...(d < 70 ** 2 ? p.full : p.flat));
  }
  assert.equal(g.drawRange.count, hoort.length);
  assert.equal(mesh.visible, hoort.length > 0);
  assert.deepEqual([...index.array.slice(0, hoort.length)], hoort);
}
assert.ok(gestuurd < keren && gestuurd > 10, `${gestuurd} van ${keren}`);
console.log(`zuinig bijwerken in orde: bomen ${geschreven} van ${alles}, details ${gestuurd} van ${keren}`);
