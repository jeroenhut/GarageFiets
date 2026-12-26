// Bomen en huizen in de verte, met de three.js die de app zelf meebrengt; zonder venster of videokaart.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
const drie = new URL('../web3d/vendor/r187/', import.meta.url).href;
registerHooks({
  resolve(naam, bij, verder) {
    if (naam === 'three') naam = drie + 'build/three.module.js';
    else if (/^three\/(webgpu|tsl)$/.test(naam)) naam = drie + 'build/three.' + naam.slice(6) + '.js';
    else if (naam.startsWith('three/addons/')) naam = drie + 'examples/jsm/' + naam.slice(13);
    return verder(naam, bij);
  },
});
const T = await import('three'),
  { maakVerteland } = await import('../web3d/verteland.js');

// Een route van 40 km met bomen en huizen in elke tegel. Alles moet precies één keer te zien zijn, in weinig opdrachten.
const TEGEL = 250,
  rijen = [];
let zaad = 3;
const toeval = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;
for (let k = 0; k < 160; k++)
  for (let i = 0; i < 24; i++)
    rijen.push([i % 6 ? 10 + (i % 2) : 12, (toeval() - 0.5) * 700, 5, k * TEGEL + toeval() * TEGEL, 10, 8, 6, 0]);
for (let i = 0; i < 4000; i++)
  rijen.push([i % 50 ? i % 2 : 2, 900 + toeval() * 3000, 5, toeval() * 40000, 10, 8, 6, 0]);
rijen.push([3, 1200, 0, 900, 1, 1, 1, 0]);
globalThis.fetch = async () => ({ ok: true, arrayBuffer: async () => new Float32Array(rijen.flat()).buffer });
const soorten = Array.from({ length: 4 }, () => ({ geo: new T.PlaneGeometry(1, 1), mat: new T.MeshBasicMaterial() })),
  maak = ver =>
    maakVerteland({
      url: '',
      boom: (naald, x, z) => soorten[(naald ? 2 : 0) + (Math.abs(Math.floor(x / 90) + Math.floor(z / 90)) % 2)],
      tegel: TEGEL,
      baksteen: true,
      ver,
    });
/** Alle bomen die nu getekend worden, als 'x,z', en het aantal hoekpunten van de huizen. */
function beeld(v) {
  const bomen = [],
    m = new T.Matrix4();
  let huis = 0;
  for (const g of v.groep.children)
    if (g.visible)
      for (const o of g.children)
        if (o.isInstancedMesh)
          for (let i = 0; i < o.count; i++) {
            o.getMatrixAt(i, m);
            bomen.push(`${m.elements[12].toFixed(1)},${m.elements[14].toFixed(1)}`);
          }
        else huis += o.geometry.attributes.position.count;
  return { bomen: bomen.sort(), huis };
}
const v = await maak(1e9);
let alles = null;
for (const z of [0, 5000, 20000, 39000, 5000]) {
  v.kijk(0, z, () => false);
  const b = beeld(v);
  alles ||= b;
  assert.equal(b.bomen.length, rijen.filter(q => q[0] % 10 < 2).length, 'elke boom precies één keer');
  assert.deepEqual(b, alles, 'overal hetzelfde beeld, welke vorm er ook staat');
  // per tegel zouden het er 2559 zijn
  assert(v.stand().opdrachten < 1000, `weinig opdrachten: ${v.stand().opdrachten}`);
}
// een geladen tegel verdwijnt, en alleen die, ook als hij ver weg is blijven staan
for (const id of ['0_20', '0_100']) {
  v.kijk(0, 5000, t => t === id);
  const k = +id.split('_')[1],
    weg = rijen.filter(
      q => q[0] >= 10 && q[0] % 10 < 2 && Math.floor(q[1] / TEGEL) === 0 && Math.floor(q[3] / TEGEL) === k
    );
  assert(weg.length > 2);
  assert.equal(beeld(v).bomen.length, alles.bomen.length - weg.length, id);
}
// laptop: niets voorbij de grens, op de rand van een blok na
const l = await maak(1500);
l.kijk(0, 20000, () => false);
assert(beeld(l).bomen.every(q => Math.hypot(...q.split(',').map((s, i) => +s - (i ? 20000 : 0))) < 1500 + 1500 * 1.42));
v.weg();
console.log('OK verteland');
