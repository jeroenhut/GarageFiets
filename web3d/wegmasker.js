// Masker van de zijwegen: waar ligt asfalt, klinker of karrenspoor uit de tegels? Gras, bloemen en struiken worden live
// geplaatst (undergrowth.js en updateGrass/updateCover in world3d.js) en kenden alleen de route: zij groeiden dwars
// door zijwegen. Dit masker wordt gemaakt uit de getekende driehoeken zelf en werkt dus ook in al gebouwde werelden.
// Opslag: blokken van 16 × 16 m met cellen van 0,5 m, één bit per cel.

import { celSleutel } from './wegindex.js';

const CELL = 0.5,
  N = 32; // cellen per blok (32 bits per rij)
// gazon: gemaaid gras van een voortuin (15.13), daar groeit geen bermgras of wilde bloem
const ROADS = new Set(['roads', 'tracks', 'setts', 'pavement', 'gazon']);
let blocks = new Map();

export const isRoadMesh = name => ROADS.has(name);
export function clearMask() {
  blocks = new Map();
}
function set(c, r) {
  const k = celSleutel(Math.floor(c / N), Math.floor(r / N));
  let b = blocks.get(k);
  if (!b) blocks.set(k, (b = new Uint32Array(N)));
  b[((r % N) + N) % N] |= 1 << (((c % N) + N) % N);
}
/** Driehoeken van een wegmesh (wereldcoördinaten) in het masker zetten. */
export function addRoadMesh(geo) {
  const p = geo.attributes.position,
    idx = geo.index,
    n = idx ? idx.count : p.count,
    at = i => (idx ? idx.getX(i) : i);
  for (let i = 0; i < n; i += 3) {
    const a = at(i),
      b = at(i + 1),
      c = at(i + 2);
    const ax = p.getX(a) / CELL,
      az = p.getZ(a) / CELL,
      bx = p.getX(b) / CELL,
      bz = p.getZ(b) / CELL,
      cx = p.getX(c) / CELL,
      cz = p.getZ(c) / CELL;
    const area = (bx - ax) * (cz - az) - (bz - az) * (cx - ax);
    if (Math.abs(area) < 1e-6) continue;
    const x0 = Math.floor(Math.min(ax, bx, cx)),
      x1 = Math.floor(Math.max(ax, bx, cx)),
      z0 = Math.floor(Math.min(az, bz, cz)),
      z1 = Math.floor(Math.max(az, bz, cz));
    if ((x1 - x0) * (z1 - z0) > 4e5) continue; // kapotte driehoek: niet de hele tegel vullen
    for (let r = z0; r <= z1; r++)
      for (let q = x0; q <= x1; q++) {
        const x = q + 0.5,
          z = r + 0.5; // midden van de cel in de driehoek?
        const u = ((x - ax) * (cz - az) - (z - az) * (cx - ax)) / area,
          v = ((bx - ax) * (z - az) - (bz - az) * (x - ax)) / area;
        if (u >= -0.05 && v >= -0.05 && u + v <= 1.05) set(q, r);
      }
  }
}
function hit(x, z) {
  const c = Math.floor(x / CELL),
    r = Math.floor(z / CELL),
    b = blocks.get(celSleutel(Math.floor(c / N), Math.floor(r / N)));
  return !!b && ((b[((r % N) + N) % N] >>> (((c % N) + N) % N)) & 1) === 1;
}
/** Ligt (x, z) op een zijweg, of binnen `margin` meter ervan? */
export function onSideRoad(x, z, margin = 0.3) {
  if (hit(x, z)) return true;
  if (!margin) return false;
  const m = margin * 0.7;
  return (
    hit(x + margin, z) ||
    hit(x - margin, z) ||
    hit(x, z + margin) ||
    hit(x, z - margin) ||
    hit(x + m, z + m) ||
    hit(x - m, z - m) ||
    hit(x + m, z - m) ||
    hit(x - m, z + m)
  );
}
