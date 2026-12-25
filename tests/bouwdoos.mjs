// De bouwdoos zonder venster of videokaart, met de three.js die de app zelf meebrengt.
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
  { catalogus, maak, tenue } = await import('../web3d/bouwdoos/catalogus.js'),
  { plaats, rijders } = await import('../web3d/bouwdoos/plaatsen.js'),
  { Soort } = await import('../web3d/leven.js'),
  { Bundel } = await import('../web3d/bundel.js');
function net(g) {
  const { position, normal, color } = g.attributes;
  for (const a of [position, normal, color]) {
    assert(a.count > 0 && a.count === position.count);
    assert(a.array.every(Number.isFinite));
  }
  assert(g.index.count % 3 === 0 && g.index.array.every(i => i < position.count));
  g.computeBoundingSphere();
  assert(g.boundingSphere.radius > 0);
  return g.index.count / 3;
}
const ids = new Set(),
  m = new T.Matrix4();
let fietsers = 0,
  totaal = 0,
  licht = 0;
for (const r of catalogus) {
  assert(!ids.has(r.id) && r.gebruik.length > 12);
  ids.add(r.id);
  for (const klein of [false, true]) {
    const a = maak(r.id, {}, klein);
    if (klein)
      licht += Object.values(a.delen || a)
        .map(net)
        .reduce((a, b) => a + b, 0);
    else
      totaal += Object.values(a.delen || a)
        .map(net)
        .reduce((a, b) => a + b, 0);
    if (r.groep === 'fietser') {
      if (!klein) fietsers++;
      assert.deepEqual(Object.keys(a.delen).sort(), ['crank', 'dij', 'lijf', 'scheen', 'wiel']);
      const bundel = new Bundel(new T.Group()),
        s = new Soort(r.id, a, 1, bundel);
      bundel.maak();
      const punten = [];
      for (let j = 0; j < 24; j++) {
        s.zet(0, new T.Matrix4().makeScale(a.schaal, a.schaal, a.schaal), (Math.PI * j) / 12);
        for (const { im, deel, per } of s.mesh) {
          for (let k = 0; k < per; k++) {
            im.mesh.getMatrixAt(im.id[k], m);
            assert(m.elements.every(Number.isFinite) && m.determinant() > 0, r.id);
            if (deel === 'scheen' && k === 0) punten.push(m.elements[13]);
          }
        }
      }
      assert(Math.max(...punten) - Math.min(...punten) > 0.08, r.id);
    }
  }
}
assert(licht < totaal);
for (const r of catalogus.filter(r => r.groep === 'boom')) {
  const winter = maak(r.id, { seizoen: 'winter' }, false, true);
  assert(winter.stam && winter.tak_0 && !winter.blad_0);
  const zomer = maak(r.id, { seizoen: 'zomer', zaad: 2 }, false, true);
  assert(zomer.blad_0 && zomer.tak_0);
}
assert.equal(tenue('dijk', 'herfst').seizoen, 'herfst');
assert.notDeepEqual(maak('rijder_dijk_lang').plek, maak('rijder_dijk_lang', { fiets: 'stad' }).plek);
assert.throws(() => maak('bestaat_niet'));
const wereld = { europa: {}, land: 'nl', length: 1042 },
  mensen = () =>
    Array.from({ length: 48 }, (_, i) => ({
      rol: i < 24 ? 'fietser' : 'auto',
      naam: i < 24 ? (i % 4 ? 'fiets_man' : 'racer_wit') : 'suv',
    }));
for (const fietsland of [true, false]) {
  // in Nederland alleen de renners vervangen, elders alle fietsers; auto's nooit
  const M = {},
    plan = mensen();
  rijders(M, plan, { fietsland, seizoen: 'winter' }, wereld);
  const nieuw = plan.filter(p => p.naam.startsWith('rijder_'));
  assert.equal(nieuw.length, fietsland ? 6 : 24);
  assert(nieuw.every(p => p.naam.endsWith('_lang') && M[p.naam].v > 4));
  assert.equal(plan.filter(p => p.naam === 'suv').length, 24);
}
const g = new T.Group(),
  rest = {
    bd_sleutel: [
      [20, 0, 9, 1, 1],
      [21, 0, 9, 1, 1],
    ],
    lamp: [[8, 0, 12, 1]],
    fence: [[0, 2, 0, 2.15, 0, 0, 0.4, 1]],
    wall: [[3, 0, 7, 2, 1.3, 1]],
    bd_aardappels: [[5, 1, 3, 1, 0, 0.15, 0.37]],
    eu_onbekend: [[1, 2, 3, 1, 0]],
  };
plaats(g, rest, wereld, false, 'winter');
assert.deepEqual(Object.keys(rest), ['wall', 'eu_onbekend']);
assert.equal(g.children.length, 4);
assert.equal(g.userData.europe.length, 4);
assert(g.getObjectByName('bouwdoos_voren'));
const schutting = g.getObjectByName('bouwdoos_schutting');
schutting.getMatrixAt(0, m);
assert(Math.abs(new T.Vector3(1, 0, 0).applyMatrix4(m).y - 2.2) < 1e-5);
assert(Math.abs(new T.Vector3(-1, 0, 0).applyMatrix4(m).y - 1.8) < 1e-5);
assert.equal(g.getObjectByName('bouwdoos_sleutel').count, 2);
const g2 = new T.Group(),
  oud = { bd_sleutel: [[3, 0, 1, 1, 0]] };
plaats(g2, oud, { ...wereld, lario: true });
assert(!g2.children.length && oud.bd_sleutel);
plaats(g2, oud, wereld);
assert.equal(g2.children[0].geometry, g.getObjectByName('bouwdoos_sleutel').geometry);
console.log(
  'OK',
  ids.size,
  'recepten,',
  fietsers,
  'fietsers in 24 standen, beide detailniveaus, hellingen, seizoen en hergebruik'
);

// Een volledige terrasrij, inclusief de oorspronkelijke smalle strook en het model met gasten.
const basis = new T.Box3(new T.Vector3(-1.82, 0, -0.34), new T.Vector3(1.82, 0.87, 0.34));
const rijen = Array.from({ length: 75 }, (_, n) => [n * 4, 1, 7, 1, 0]);
const inrit = { eu_terras: [...rijen], eu_terras_bezet: [...rijen], eu_bloemenstal: [[0, 1, 4, 1, 0, 0.15, 0]] };
const terras = new T.Group();
plaats(terras, inrit, wereld, false, 'zomer', () => basis);
assert(inrit.eu_terras.length > 0 && inrit.eu_terras.length < rijen.length);
assert.equal(inrit.eu_terras_bezet.length, rijen.length);
assert.equal(inrit.eu_bloemenstal.length, 1);
assert.equal(terras.children.reduce((n, g) => n + g.count, 0) + inrit.eu_terras.length, rijen.length);
for (const child of terras.children) {
  assert(basis.min.z <= child.geometry.boundingBox.min.z && basis.max.z >= child.geometry.boundingBox.max.z);
}
const nauw = { eu_terras: [...rijen] };
plaats(
  new T.Group(),
  nauw,
  wereld,
  false,
  'zomer',
  () => new T.Box3(new T.Vector3(-1, 0, -0.08), new T.Vector3(1, 1, 0.08))
);
assert.equal(nauw.eu_terras.length, rijen.length);
const hoger = { wall: [[7, 0, 7, 2, 0, 1.7, 0.32, 10]] };
plaats(new T.Group(), hoger, wereld);
assert(hoger.wall);
console.log('OK maatcontrole en behoud van bezette terrassen, hellingen en keermuren');

// Gebruik de echte GLB-maten uit het huidige Europa-pakket. Ook gedraaide en geschaalde
// varianten moeten binnen de vier lokale randen blijven.
for (const naam of [
  'laadpaal',
  'trekker',
  'tuinset',
  'terras',
  'marktkraam',
  'bloemenstal',
  'terras_parasol',
  'pot',
  'bloembak',
  'straatbank',
  'beekbank',
]) {
  const bestand = new URL('../web3d/packs/europa/models/' + naam + '.glb', import.meta.url);
  const b = readFileSync(bestand);
  const d = JSON.parse(b.toString('utf8', 20, 20 + b.readUInt32LE(12)));
  const a = d.accessors[d.meshes[0].primitives[0].attributes.POSITION];
  const bron = new T.Box3(new T.Vector3(...a.min), new T.Vector3(...a.max));
  for (const klein of [false, true]) {
    const hoek = 0.712,
      factor = 1.04,
      groep = new T.Group();
    const sleutel = 'eu_' + naam;
    const inst = { [sleutel]: Array.from({ length: 64 }, (_, i) => [i * 6, 1, 1, factor, hoek]) };
    plaats(groep, inst, wereld, klein, 'zomer', n => (n === naam ? bron : null));
    let aantal = 0;
    for (const veld of groep.children) {
      aantal += veld.count;
      for (let i = 0; i < veld.count; i++) {
        veld.getMatrixAt(i, m);
        const oorsprong = Math.round(m.elements[12] / 6) * 6;
        const terug = new T.Matrix4()
          .makeRotationY(hoek)
          .scale(new T.Vector3(factor, factor, factor))
          .setPosition(oorsprong, 1, 1)
          .invert();
        const regio = veld.geometry.boundingBox.clone().applyMatrix4(terug.multiply(m));
        for (const as of ['x', 'z']) {
          assert(regio.min[as] >= bron.min[as] - 0.0001 && regio.max[as] <= bron.max[as] + 0.0001, veld.name);
        }
      }
    }
    assert.equal(aantal + inst[sleutel].length, 64);
    assert(aantal > 0 && aantal < 64, naam);
  }
}
console.log('OK plaatsing bij 11 bestaande modellen');
