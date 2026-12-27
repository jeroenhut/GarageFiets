// De OpenStreetMap-ondergrond (web3d/osmkaart.js): de juiste stukken op de juiste plek, en zonder internet geen lege kaart.
import assert from 'node:assert/strict';
const gevraagd = [];
let lukt = true;
globalThis.document = { createElement: () => ({ getContext: () => ({ drawImage() {} }) }) };
globalThis.Image = class {
  set src(u) {
    gevraagd.push(u);
    lukt ? this.onload() : this.onerror();
  }
};
const { tekenOsm, zonderInternet, nogEens } = await import('../web3d/osmkaart.js');
const B = 1000,
  H = 700,
  mid = { lat: 50.8, lon: 5.9 },
  sc = 0.05, // beeldpunten per meter
  k = 111194.93,
  kx = k * Math.cos((mid.lat * Math.PI) / 180),
  naar = (la, lo) => [B / 2 + (lo - mid.lon) * kx * sc, H / 2 - (la - mid.lat) * k * sc],
  hoeken = {
    n: mid.lat + H / 2 / sc / k,
    z: mid.lat - H / 2 / sc / k,
    w: mid.lon - B / 2 / sc / kx,
    o: mid.lon + B / 2 / sc / kx,
  };
let vakken = [];
const x = { drawImage: (_, ...r) => vakken.push(r.slice(-4)) };
let klaar = 0;
tekenOsm(x, B, H, { naar, hoeken, opnieuw: () => klaar++ });
assert.ok(klaar >= 4 && gevraagd.every(u => /^https:\/\/tile\.openstreetmap\.org\/\d+\/\d+\/\d+\.png$/.test(u)));
vakken = [];
assert.equal(tekenOsm(x, B, H, { naar, hoeken, opnieuw() {} }), true);
// het midden van de kaart (Eys) ligt in het stuk dat OpenStreetMap daar zelf voor heeft
const z = +gevraagd[0].split('/')[3],
  n = 2 ** z,
  tx = Math.floor(((mid.lon + 180) / 360) * n),
  ty = Math.floor((0.5 - Math.asinh(Math.tan((mid.lat * Math.PI) / 180)) / (2 * Math.PI)) * n);
assert.ok(gevraagd.includes(`https://tile.openstreetmap.org/${z}/${tx}/${ty}.png`));
assert.ok(vakken.some(([u, v, b, h]) => u <= B / 2 && u + b >= B / 2 && v <= H / 2 && v + h >= H / 2));
// stukken sluiten aan, zijn ongeveer 256 beeldpunten groot en vullen het hele scherm
assert.ok(
  vakken.every(([, , b, h]) => b > 170 && b < 370 && Math.abs(b - h) < 6),
  JSON.stringify(vakken[0])
);
assert.ok(vakken.reduce((s, q) => s + q[2] * q[3], 0) >= B * H);
assert.ok(!zonderInternet());
console.log('OpenStreetMap-ondergrond OK', vakken.length, 'stukken, zoom', z);
lukt = false;
nogEens();
