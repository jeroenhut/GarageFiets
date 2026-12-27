// Vlaggen (web3d/vlaggen.js): elk land zijn eigen kleuren, en een effen doek als het land onbekend is.
import assert from 'node:assert/strict';
import { VLAGGEN, vlagKleur } from '../web3d/vlaggen.js';

const van = (land, ...uv) => uv.map(([u, v]) => vlagKleur(land, u, v)),
  boven = [0.5, 0.05],
  midden = [0.5, 0.5],
  onder = [0.5, 0.95];
const D = van('DEU', boven, midden, onder);
assert.equal(new Set(D).size, 3);
assert.notDeepEqual(D, van('NLD', boven, midden, onder), 'Duitsland mag geen Nederlandse vlag hebben');
// staande banen: van boven naar beneden dezelfde kleur
for (const land of ['BEL', 'FRA', 'ITA']) {
  assert.equal(new Set(van(land, boven, midden, onder)).size, 1);
  assert.equal(new Set(van(land, [0.1, 0.5], [0.5, 0.5], [0.9, 0.5])).size, 3);
}
assert.equal(vlagKleur('CHE', 0.5, 0.5), VLAGGEN.CHE.kleur);
assert.equal(vlagKleur('CHE', 0.05, 0.5), VLAGGEN.CHE.grond);
for (const land of [...Object.keys(VLAGGEN), null, 'XXX'])
  for (let i = 0; i < 12; i++)
    for (let j = 0; j < 8; j++) assert.match(vlagKleur(land, (i + 0.5) / 12, (j + 0.5) / 8), /^[0-9A-F]{6}$/);
assert.equal(new Set(van(null, boven, midden, onder, [0.02, 0.5])).size, 1);
console.log('vlaggen in orde');
