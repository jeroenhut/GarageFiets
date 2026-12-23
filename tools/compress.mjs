// Meshopt compression for Garagefiets GLBs with one tightly packed accessor per view.
// Example: node tools/compress.mjs europa/sierra/world europa/bergweide/world
import fs from 'node:fs';
import path from 'node:path';
import { MeshoptEncoder as encoder } from './meshopt_encoder.mjs';
import { MeshoptDecoder as decoder } from './meshopt_decoder.mjs';
const ext = 'EXT_meshopt_compression';
await Promise.all([encoder.ready, decoder.ready]);
function pack(file, target) {
  const input = fs.readFileSync(file),
    l = input.readUInt32LE(12);
  const g = JSON.parse(input.subarray(20, 20 + l)),
    raw = input.subarray(28 + l);
  if (g.buffers.length !== 1 || g.buffers[0].uri || g.extensionsUsed?.includes(ext)) throw Error(file);
  const used = new Map();
  for (const a of g.accessors) {
    if (used.has(a.bufferView) || a.byteOffset || a.sparse) throw Error('Geen losse accessor');
    used.set(a.bufferView, a);
  }
  let end = 0,
    virtual = 0;
  const blocks = [];
  function append(block) {
    const len = block.byteLength,
      pad = -len & 3,
      start = end;
    blocks.push(block, Buffer.alloc(pad));
    end += len + pad;
    return start;
  }
  for (const [i, v] of g.bufferViews.entries()) {
    if (v.byteStride) throw Error('Interleaved mesh');
    const start = v.byteOffset || 0,
      a = used.get(i),
      data = raw.subarray(start, start + v.byteLength);
    if (!a) {
      v.byteOffset = append(data);
      continue;
    }
    const mode = v.target === 34963 ? 'TRIANGLES' : 'ATTRIBUTES',
      stride = data.byteLength / a.count;
    const encoded = encoder.encodeGltfBuffer(data, a.count, stride, mode);
    const decoded = Buffer.alloc(data.length);
    decoder.decodeGltfBuffer(decoded, a.count, stride, encoded, mode, 'NONE');
    // Triangle index encoding permits a cyclic permutation within each triangle.
    if (!decoded.equals(data)) {
      if (mode !== 'TRIANGLES') throw Error('Afwijkende attribuutdata');
      const Type = stride === 2 ? Uint16Array : Uint32Array;
      const before = new Type(data.buffer, data.byteOffset, a.count),
        after = new Type(decoded.buffer, decoded.byteOffset, a.count);
      for (let j = 0; j < a.count; j += 3) {
        if (![0, 1, 2].some(r => [0, 1, 2].every(k => before[j + ((r + k) % 3)] === after[j + k])))
          throw Error('Afwijkende driehoek');
      }
    }
    v.extensions = {
      [ext]: {
        buffer: 0,
        byteOffset: append(encoded),
        byteLength: encoded.byteLength,
        byteStride: stride,
        count: a.count,
        mode,
        filter: 'NONE',
      },
    };
    v.buffer = 1;
    v.byteOffset = virtual;
    virtual += data.length + (-data.length & 3);
  }
  g.buffers = [{ byteLength: end }, { byteLength: virtual, extensions: { [ext]: { fallback: true } } }];
  for (const k of ['extensionsUsed', 'extensionsRequired']) (g[k] ??= []).push(ext);
  const json = Buffer.from(JSON.stringify(g)),
    pad = Buffer.alloc(-json.length & 3, 32);
  const header = n => {
    const h = Buffer.alloc(4 * n.length);
    n.forEach((v, i) => h.writeUInt32LE(v, 4 * i));
    return h;
  };
  const j = json.length + pad.length;
  const glb = Buffer.concat([
    header([0x46546c67, 2, 28 + j + end, j, 0x4e4f534a]),
    json,
    pad,
    header([end, 0x004e4942]),
    ...blocks,
  ]);
  fs.writeFileSync(target, glb);
  return [input.length, glb.length];
}
for (const p of process.argv.slice(2)) {
  if (p.endsWith('.glb')) console.log(p, ...pack(p, p.slice(0, -4) + '.meshopt.glb'));
  else {
    const manifest = path.join(p, 'world.json'),
      w = JSON.parse(fs.readFileSync(manifest));
    let before = 0,
      after = 0;
    for (const t of w.tiles.filter(t => t.glb)) {
      const base = path.join(p, 'tiles', t.id);
      const [a, b] = pack(base + '.glb', base + '.meshopt.glb');
      before += a;
      after += b;
      t.meshopt = true;
    }
    fs.writeFileSync(manifest + '.new', JSON.stringify(w));
    fs.renameSync(manifest + '.new', manifest);
    console.log(p, before, after);
  }
}
