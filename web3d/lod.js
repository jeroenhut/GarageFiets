// Detail is partitioned once per tile. The same index buffer is reused in both backends.
// Let op: nergens DynamicDrawUsage. In WebGPU stuurt three.js zo'n buffer bij elke tekengang opnieuw op, ook als er niets
// is veranderd (vijf keer per beeld, met de schaduwvakken mee). needsUpdate is genoeg.
import { BufferAttribute } from 'three';
const limits = { b_trim: 145, b_shutter: 235, b_metal: 170 };
/** Verdeelt kleine onderdelen van een tegel in stukken, zodat alleen de stukken dichtbij getekend worden. */
export function registerDetails(tile, name, mesh) {
  const g = mesh.geometry;
  const limit = limits[name];
  if (!limit) return;
  const p = g.attributes.position,
    n = g.attributes.normal;
  const ix = g.index?.array,
    count = ix?.length ?? p.count;
  if (count < 270) return;
  const Type = p.count > 65535 ? Uint32Array : Uint16Array;
  const clusters = new Map();
  for (let i = 0; i < count; i += 3) {
    const a = ix ? ix[i] : i,
      b = ix ? ix[i + 1] : i + 1,
      c = ix ? ix[i + 2] : i + 2;
    const x = 24 * Math.floor((p.getX(a) + p.getX(b) + p.getX(c)) / 72) + 12;
    const z = 24 * Math.floor((p.getZ(a) + p.getZ(b) + p.getZ(c)) / 72) + 12;
    const id = x + ',' + z;
    if (!clusters.has(id)) clusters.set(id, { x, z, full: [], flat: [] });
    const part = clusters.get(id);
    part.full.push(a, b, c);
    // Keep vertical surfaces at intermediate distance. Never remove structural walls.
    if (!n || Math.abs(n.getY(a)) < 0.55) part.flat.push(a, b, c);
  }
  const parts = [...clusters.values()];
  for (const p of parts) {
    p.full = new Type(p.full);
    p.flat = new Type(p.flat);
  }
  const index = new BufferAttribute(new Type(count), 1);
  g.setIndex(index);
  (tile.details ??= []).push({ parts, limit, g, index, mesh });
}
/**
 * Kiest welke stukken er nu getekend worden: vol, eenvoudig of niet. Doet pas iets als je tien meter verder bent, en stuurt
 * alleen iets naar de videokaart als de keuze voor minstens één stuk anders is (15.18).
 */
export function updateDetails(tile, x, z, quality) {
  if (!tile.details || ((x - tile.dx) ** 2 + (z - tile.dz) ** 2 < 100 && quality === tile.quality)) return;
  tile.dx = x;
  tile.dz = z;
  tile.quality = quality;
  for (const { parts, limit, g, index, mesh } of tile.details) {
    let anders = false;
    for (const part of parts) {
      const dist = (x - part.x) ** 2 + (z - part.z) ** 2,
        nu = dist > (quality * limit + 18) ** 2 ? null : dist < (quality * 52 + 18) ** 2 ? part.full : part.flat;
      if (nu !== part.nu) anders = true;
      part.nu = nu;
    }
    if (!anders) continue;
    let size = 0;
    for (const { nu } of parts) {
      if (!nu) continue;
      index.array.set(nu, size);
      size += nu.length;
    }
    mesh.visible = size > 0;
    g.setDrawRange(0, size);
    index.needsUpdate = true;
  }
}
