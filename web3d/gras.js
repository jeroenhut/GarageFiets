// Dicht gras rond de fietser (13.0, alleen in het nieuwe beeld): plukken van losse sprieten die aan de voet de kleur
// van de grond hebben, zodat berm en wei in elkaar overlopen in plaats van losse pollen op een vlakke mat.
// De route is verdeeld in stroken van 4 m met een vast aantal plekken. Rijdt de fietser door, dan wordt alleen de
// nieuwe strook berekend; de plukken staan vast (zaad per strook) en verspringen nooit.
import * as T from 'three';
import { grassBlades } from './gpu.js';

const STRIP = 4,
  BACK = 3, // stroken achter de fietser
  AHEAD = 27,
  PER = 900; // plukken per strook
function random(seed) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function clump() {
  const pos = [],
    info = [], // x: hoogte langs de spriet (0-1), y: tintverschil per spriet
    idx = [],
    r = random(4711);
  for (let b = 0; b < 17; b++) {
    const a = r() * 6.283,
      rad = Math.sqrt(r()) * 0.33,
      x = Math.cos(a) * rad,
      z = Math.sin(a) * rad,
      f = r() * 6.283,
      lean = 0.1 + r() * 0.3,
      h = 0.62 + r() * 0.5,
      w = 0.011 + r() * 0.008,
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
export function meadow(scene) {
  const total = (BACK + AHEAD) * PER;
  const mesh = new T.InstancedMesh(clump(), grassBlades(new T.MeshLambertMaterial({ side: T.DoubleSide })), total);
  mesh.name = 'Dicht gras';
  mesh.frustumCulled = false;
  mesh.receiveShadow = true;
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  const c = new T.Color(1, 1, 1);
  for (let i = 0; i < total; i++) mesh.setColorAt(i, c);
  scene.add(mesh);
  const slots = new Int32Array(BACK + AHEAD).fill(-1e9),
    zero = new T.Matrix4().makeScale(0, 0, 0),
    o = new T.Object3D(),
    up = new T.Vector3(0, 1, 0),
    nrm = new T.Vector3(),
    yaw = new T.Quaternion();
  let tilesSeen = -1,
    world = null;
  function fill(slot, s, env) {
    const { W, posAt, widthAt, heightAt, onRoad, onSideRoad, season, amount } = env,
      rnd = random(Math.imul(s, 73856093) ^ 0x5bd1),
      base = slot * PER,
      winter = season === 'winter';
    for (let i = 0; i < PER; i++) {
      const at = base + i,
        dd = s * STRIP + rnd() * STRIP,
        side = rnd() < 0.5 ? -1 : 1,
        q = rnd(),
        r1 = rnd(),
        r2 = rnd(),
        r3 = rnd();
      mesh.setMatrixAt(at, zero);
      if (dd < 0 || dd > W.length || i / PER > amount) continue;
      const p = posAt(dd),
        half = widthAt(W, dd) / 2,
        urban = W.road.urban?.[Math.min(W.road.urban.length - 1, Math.floor(dd / 20))] === 1;
      // dichtst bij de weg, naar buiten toe ijler en groter
      const out = 0.12 + Math.pow(q, 1.6) * 21 + (urban ? 1.8 : 0),
        lat = side * (half + out),
        x = p.x + Math.cos(p.h) * lat,
        z = p.z + Math.sin(p.h) * lat,
        h = heightAt(x, z);
      if (!h?.green || onRoad(x, z, urban ? 1.9 : 0.1) || onSideRoad(x, z, 0.32)) continue;
      const patch = 0.5 + 0.28 * Math.sin(x * 0.42 + z * 0.23) + 0.22 * Math.sin(z * 0.61 - x * 0.37);
      const mown = urban ? 0.2 : 0.3 + 0.7 * Math.min(1, Math.max(0, (out - 0.35) / 1.3)); // stadsgras en de rand langs de weg blijven kort
      const tall = (0.24 + 0.36 * patch * patch + 0.12 * r1) * (h.wood ? 0.62 : 1) * mown * (winter ? 0.6 : 1);
      const wide = (0.85 + out * 0.055) * (0.85 + r2 * 0.4);
      // vlak langs het asfalt ligt de grindrand iets hoger dan het terrein
      o.position.set(x, out < 0.8 ? Math.max(h.y, p.y + 0.01) : h.y, z);
      nrm.set(h.nx, 1, h.nz).normalize();
      o.quaternion.setFromUnitVectors(up, nrm).multiply(yaw.setFromAxisAngle(up, r3 * 6.283));
      o.scale.set(wide, tall, wide);
      o.updateMatrix();
      mesh.setMatrixAt(at, o.matrix);
      // grondkleur (lineair) als voetkleur; het verschil naar de top zit in de shader
      const k = 0.86 + 0.3 * patch;
      c.setRGB(Math.pow(h.r, 2.2) * k, Math.pow(h.g, 2.2) * k, Math.pow(h.b, 2.2) * k);
      if (season === 'herfst' || winter) c.setRGB(c.r * 1.35, c.g * 0.92, c.b * 0.8);
      mesh.setColorAt(at, c);
    }
  }
  return {
    mesh,
    update(d, env) {
      const now = Math.floor(d / STRIP);
      if (world !== env.W || Math.abs(tilesSeen - env.tiles) > 0) {
        // andere wereld, of er is een tegel bijgekomen: stroken zonder terrein opnieuw proberen
        slots.fill(-1e9);
        world = env.W;
        tilesSeen = env.tiles;
      }
      let changed = 0;
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceColor.clearUpdateRanges();
      for (let s = now - BACK; s < now + AHEAD; s++) {
        const slot = ((s % slots.length) + slots.length) % slots.length;
        if (slots[slot] === s) continue;
        slots[slot] = s;
        fill(slot, s, env);
        mesh.instanceMatrix.addUpdateRange(slot * PER * 16, PER * 16);
        mesh.instanceColor.addUpdateRange(slot * PER * 3, PER * 3);
        if (++changed >= 6 && s > now + 4) break; // hooguit zes stroken per beeld: geen hapering bij een sprong
      }
      if (changed) {
        mesh.instanceMatrix.needsUpdate = true;
        mesh.instanceColor.needsUpdate = true;
      }
    },
  };
}
