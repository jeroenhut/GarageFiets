// Dicht gras rond de fietser (13.0, alleen in het nieuwe beeld): plukken van losse sprieten die aan de voet de kleur
// van de grond hebben, zodat berm en wei in elkaar overlopen in plaats van losse pollen op een vlakke mat.
// De route is verdeeld in stroken van 4 m met een vast aantal plekken. Rijdt de fietser door, dan wordt alleen de
// nieuwe strook berekend; de plukken staan vast (zaad per strook) en verspringen nooit.
// Elke strook is een eigen InstancedMesh: wat achter de camera ligt valt weg, een strook zonder gras (dorp) kost niets, en
// verderop heeft een pluk minder, bredere sprieten.
import * as T from 'three';
import { grassBlades } from './gpu.js';
import { MIDDEN } from './lagen.js';

const STRIP = 4,
  BACK = 3, // stroken achter de fietser
  AHEAD = 27,
  VER = 12, // vanaf zoveel stroken voor de fietser volstaat de lichte pluk
  PER = 900; // plukken per strook (onder de 1000: dan past een strook in één klein geheugenblok op de videokaart)
function random(seed) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
/** Eén pluk gras uit losse sprieten. */
function clump(blades = 17, thick = 1) {
  const pos = [],
    info = [], // x: hoogte langs de spriet (0-1), y: tintverschil per spriet
    idx = [],
    r = random(4711);
  for (let b = 0; b < blades; b++) {
    const a = r() * 6.283,
      rad = Math.sqrt(r()) * 0.33,
      x = Math.cos(a) * rad,
      z = Math.sin(a) * rad,
      f = r() * 6.283,
      lean = 0.1 + r() * 0.3,
      h = 0.62 + r() * 0.5,
      w = (0.011 + r() * 0.008) * thick,
      ux = Math.cos(f) * w,
      uz = Math.sin(f) * w,
      dx = -Math.sin(f) * lean,
      dz = Math.cos(f) * lean,
      t = r(),
      i = pos.length / 3;
    // voet, midden, punt: spriet buigt door
    pos.push(x - ux, -0.06, z - uz, x + ux, -0.06, z + uz);
    pos.push(x + dx * 0.3 - ux * 0.8, h * 0.55, z + dz * 0.3 - uz * 0.8);
    pos.push(x + dx * 0.3 + ux * 0.8, h * 0.55, z + dz * 0.3 + uz * 0.8);
    pos.push(x + dx, h, z + dz);
    info.push(0, t, 0, t, 0.55, t, 0.55, t, 1, t);
    idx.push(i, i + 1, i + 3, i, i + 3, i + 2, i + 2, i + 3, i + 4);
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('blade', new T.Float32BufferAttribute(info, 2));
  g.setAttribute(
    'normal',
    new T.Float32BufferAttribute(
      pos.map((_, i) => (i % 3 === 1 ? 1 : 0)),
      3
    )
  );
  g.setIndex(idx);
  return g;
}
/** Dicht gras rond de fietser. Elke plek heeft een vaste pluk, dus het gras staat stil terwijl jij rijdt. */
export function meadow(scene) {
  const groep = new T.Group(),
    dichtbij = clump(),
    verder = clump(7, 2.1),
    mat = grassBlades(new T.MeshLambertMaterial({ side: T.DoubleSide })),
    n = BACK + AHEAD;
  groep.name = 'Dicht gras';
  const c = new T.Color(1, 1, 1);
  const stroken = Array.from({ length: n }, () => {
    const mesh = new T.InstancedMesh(dichtbij, mat, PER);
    mesh.receiveShadow = true;
    for (let i = 0; i < PER; i++) mesh.setColorAt(i, c);
    mesh.count = 0;
    mesh.visible = false;
    mesh.boundingSphere = new T.Sphere();
    mesh.layers.set(MIDDEN);
    groep.add(mesh);
    return mesh;
  });
  scene.add(groep);
  const slots = new Int32Array(n).fill(-1e9),
    gaten = new Uint8Array(n), // strook met plekken waar nog geen terrein geladen was
    o = new T.Object3D(),
    up = new T.Vector3(0, 1, 0),
    nrm = new T.Vector3(),
    yaw = new T.Quaternion();
  let tilesSeen = -1,
    amountSeen = 1,
    world = null;
  // berekent plukken `from` tot `to` van strook s; elke pluk heeft een eigen zaad, dus in delen rekenen mag
  function fill(slot, s, env, from, to) {
    const { W, posAt, widthAt, heightAt, onRoad, onSideRoad, season, amount } = env,
      mesh = stroken[slot],
      winter = season === 'winter';
    if (from === 0) {
      const p = posAt(Math.max(0, Math.min(W.length, (s + 0.5) * STRIP)));
      mesh.count = 0;
      gaten[slot] = 0;
      mesh.boundingSphere.center.set(p.x, p.y, p.z);
      mesh.boundingSphere.radius = 54;
    }
    for (let i = from; i < to; i++) {
      const rnd = random(Math.imul(s, 73856093) ^ Math.imul(i + 1, 19349663));
      const dd = s * STRIP + rnd() * STRIP,
        side = rnd() < 0.5 ? -1 : 1,
        q = rnd(),
        r1 = rnd(),
        r2 = rnd(),
        r3 = rnd();
      if (dd > W.length + 14 || i / PER > amount) continue;
      // ook voor de start en na de finish: de camera kijkt over de fietser heen
      const p = posAt(dd),
        over = dd < 0 ? dd : Math.max(0, dd - W.length),
        half = widthAt(W, dd) / 2,
        urban = W.road.urban?.[Math.min(W.road.urban.length - 1, Math.floor(dd / 20))] === 1;
      if (urban && i % 4) continue; // in het dorp wordt gemaaid: alleen hier en daar een pluk
      // dichtst bij de weg, naar buiten toe ijler en groter
      const out = 0.03 + Math.pow(q, 1.85) * 40 + (urban ? 1.8 : 0),
        lat = side * (half + out),
        x = p.x + Math.cos(p.h) * lat + Math.sin(p.h) * over,
        z = p.z + Math.sin(p.h) * lat - Math.cos(p.h) * over,
        h = heightAt(x, z);
      if (!h) gaten[slot] = 1;
      // Een pluk is tot 0,7 x zijn breedte uitgewaaierd. Vlak langs het asfalt is hij daarom smal: een paar sprieten mogen
      // over de rand hangen, geen halve meter gras op de weg.
      const wide = Math.min((0.85 + out * 0.055) * (0.85 + r2 * 0.4), Math.max(0.2, (out + 0.09) / 0.7)),
        reik = wide * 0.7 - 0.09;
      if (!h?.green || onRoad(x, z, urban ? 1.9 : Math.min(reik, out - 0.01)) || onSideRoad(x, z, Math.max(0.3, reik)))
        continue;
      const patch = 0.5 + 0.28 * Math.sin(x * 0.42 + z * 0.23) + 0.22 * Math.sin(z * 0.61 - x * 0.37);
      const veld = h.g - h.r > 0.235; // sportveld: te herkennen aan zijn eigen groen (osm3d.LAND['pitch'])
      const mown = urban || veld ? 0.2 : 0.3 + 0.7 * Math.min(1, Math.max(0, (out - 0.35) / 1.3)); // stadsgras en de rand langs de weg blijven kort
      const tall = (0.26 + 0.5 * patch * patch + 0.14 * r1) * (h.wood ? 0.62 : 1) * mown * (winter ? 0.6 : 1);
      // vlak langs het asfalt ligt de grindrand iets hoger dan het terrein
      o.position.set(x, out < 0.8 ? Math.max(h.y, p.y + 0.01) : h.y, z);
      nrm.set(h.nx, 1, h.nz).normalize();
      o.quaternion.setFromUnitVectors(up, nrm).multiply(yaw.setFromAxisAngle(up, r3 * 6.283));
      o.scale.set(wide, tall, wide);
      o.updateMatrix();
      const at = mesh.count++;
      mesh.setMatrixAt(at, o.matrix);
      // grondkleur (lineair) als voetkleur; het verschil naar de top zit in de shader
      const k = 0.86 + 0.3 * patch;
      c.setRGB(Math.pow(h.r, 2.2) * k, Math.pow(h.g, 2.2) * k, Math.pow(h.b, 2.2) * k);
      if (!env.streek && (season === 'herfst' || winter)) c.setRGB(c.r * 1.35, c.g * 0.92, c.b * 0.8);
      mesh.setColorAt(at, c);
    }
  }
  let job = null; // strook die nog niet af is: { slot, s, i }
  return {
    mesh: groep,
    /** De route loopt vanaf d anders: die stroken opnieuw vullen. */
    vergeet(d) {
      for (let i = 0; i < n; i++) if ((slots[i] + 1) * STRIP > d) slots[i] = -1e9;
      job = null;
    },
    update(d, env) {
      const now = Math.floor(d / STRIP);
      if (world !== env.W || amountSeen !== env.amount) {
        slots.fill(-1e9); // andere wereld of andere hoeveelheid: alles opnieuw
        job = null;
        world = env.W;
        amountSeen = env.amount;
      } else if (tilesSeen !== env.tiles) {
        // er is een kaarttegel bijgekomen: alleen stroken nalopen waar het terrein nog ontbrak
        for (let i = 0; i < n; i++) if (gaten[i]) slots[i] = -1e9;
        if (job && gaten[job.slot]) job = null;
      }
      tilesSeen = env.tiles;
      // Per beeld een vast budget: een verre strook mag er een paar beelden over doen (geen hapering), vlak voor de
      // fietser (start, sprong in de demo) moet het meteen goed staan.
      let budget = 300;
      for (let s = now - BACK; s < now + AHEAD; s++) {
        const slot = ((s % n) + n) % n;
        if (slots[slot] === s) continue;
        const near = s < now + 9;
        if (!near && budget <= 0) break;
        if (job?.s !== s) job = { slot, s, i: 0 };
        const to = near ? PER : Math.min(PER, job.i + budget);
        const m = stroken[slot],
          van = job.i ? m.count : 0;
        fill(slot, s, env, job.i, to);
        // alleen het nieuwe stuk versturen (three wist de stukken zelf na het versturen)
        for (const [a, k] of [
          [m.instanceMatrix, 16],
          [m.instanceColor, 3],
        ]) {
          if (m.count > van) a.addUpdateRange(van * k, (m.count - van) * k);
          a.needsUpdate = m.count > van;
        }
        budget -= to - job.i;
        job.i = to;
        if (to < PER) break;
        slots[slot] = s;
        job = null;
      }
      for (let s = now - BACK; s < now + AHEAD; s++) {
        const mesh = stroken[((s % n) + n) % n];
        mesh.geometry = s < now + VER ? dichtbij : verder;
        mesh.visible = mesh.count > 0;
      }
    },
    stand: () => stroken.reduce((q, m) => q + m.count, 0),
  };
}
