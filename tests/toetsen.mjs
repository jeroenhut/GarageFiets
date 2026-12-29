// Staat elke sneltoets van het rijscherm in de lijst (web3d/toetsen.js), en doet elke toets in de lijst ook iets?
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { TOETSEN } from '../web3d/toetsen.js';

const code = readFileSync(new URL('../web3d/app3d.js', import.meta.url), 'utf8'),
  klein = k => (k.length === 1 ? k.toLowerCase() : k),
  doet = new Set([...code.matchAll(/(?:\bk|e\.key|k\.toLowerCase\(\)) === '([^']+)'/g)].map(m => klein(m[1]))),
  kijk = readFileSync(new URL('../web3d/kijken.js', import.meta.url), 'utf8').match(/KANT = \{([^}]*)\}/)[1],
  lijst = new Set(TOETSEN.flatMap(([, rijen]) => rijen.flatMap(r => r[2])));
for (const m of kijk.matchAll(/(\w): /g)) doet.add(m[1]);
assert(doet.size > 25, 'de toetsen zijn in app3d.js te vinden');
assert.deepEqual(
  [...doet].filter(k => !lijst.has(k)),
  [],
  'ontbreekt in de lijst'
);
assert.deepEqual(
  [...lijst].filter(k => !doet.has(k)),
  [],
  'staat in de lijst maar doet niets'
);
console.log('toetsen ok');
