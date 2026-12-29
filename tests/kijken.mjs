// Opzij en achterom kijken (web3d/kijken.js): vasthouden, tikken, en altijd weer precies rechtuit.
import assert from 'node:assert/strict';
import { Kijken, KANT } from '../web3d/kijken.js';

let nu = 0,
  hoek = 0;
const k = new Kijken(
    h => (hoek = h),
    () => nu
  ),
  loop = ms => {
    for (let t = 0; t < ms; t += 33) ((nu += 33), k.tik(0.033));
  };
assert(k.neer('x') && !k.neer('q'));
loop(5000);
assert.equal(hoek, KANT.x, 'vasthouden: blijft achterom kijken');
k.op('a');
loop(500);
assert.equal(hoek, KANT.x, 'een andere toets loslaten doet niets');
k.op('x');
loop(1500);
assert.equal(hoek, 0, 'loslaten: weer rechtuit');
k.neer('a');
nu += 60;
k.op('a');
loop(1500);
assert.equal(hoek, KANT.a, 'een tik kijkt twee seconden');
loop(2500);
assert.equal(hoek, 0);
k.neer('d');
loop(600);
k.los();
loop(1500);
assert.equal(hoek, 0, 'venster kwijt: niet blijven hangen');
console.log('kijken ok');
