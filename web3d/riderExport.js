// Portable glTF animation. Keep the original frame and moving bicycle parts.
// Sample the cycling surfaces into morph targets for viewers without our IK.
import * as T from 'three';
import { buildRider, removeRider, updateLegs } from './rider.js';

/** Maakt een GLB van de renner met de trapbeweging erin, om in Blender of een andere app te openen. */
export async function exportRide(type, gear = {}) {
  const url = window.bikes?.['Cube_Ride.glb'] || new URL('./packs/rider/Cube_Ride.glb', import.meta.url);
  const buf = await (await fetch(url)).arrayBuffer(),
    header = new DataView(buf);
  const n = header.getUint32(12, true),
    j = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, n)));
  const binary = [new Uint8Array(buf, 28 + n)],
    frames = 16;
  let cursor = binary[0].length;
  const put = (list, obj) => list.push(obj) - 1;
  function view(arr) {
    const block = { buffer: 0, byteOffset: cursor, byteLength: arr.byteLength };
    binary.push(arr);
    cursor += arr.byteLength;
    if (cursor % 4) {
      const pad = 4 - (cursor % 4);
      binary.push(new Uint8Array(pad));
      cursor += pad;
    }
    return put(j.bufferViews, block);
  }
  function accessor(arr, size, bounds = false) {
    const a = {
      bufferView: view(arr),
      componentType: arr instanceof Float32Array ? 5126 : arr instanceof Uint32Array ? 5125 : 5123,
      type: ['', 'SCALAR', 'VEC2', 'VEC3', 'VEC4'][size],
      count: arr.length / size,
    };
    if (bounds) {
      a.max = Array(size).fill(-Infinity);
      a.min = Array(size).fill(Infinity);
      for (let i = 0; i < arr.length; i++) {
        const c = i % size;
        a.max[c] = Math.max(a.max[c], arr[i]);
        a.min[c] = Math.min(a.min[c], arr[i]);
      }
    }
    return put(j.accessors, a);
  }
  const maps = new Map();
  function material(mat, useUV) {
    const p = {
      baseColorFactor: [...mat.color.toArray(), 1],
      roughnessFactor: mat.roughness ?? 0.8,
      metallicFactor: mat.metalness ?? 0,
    };
    if (mat.map && useUV) {
      if (!maps.has(mat.map)) {
        const im = mat.map.image,
          canvas = document.createElement('canvas');
        canvas.width = im.width;
        canvas.height = im.height;
        const x = canvas.getContext('2d');
        if (mat.map.flipY) {
          x.translate(0, canvas.height);
          x.scale(1, -1);
        }
        x.drawImage(im, 0, 0);
        const raw = atob(canvas.toDataURL('image/jpeg', 0.965).split(',')[1]);
        const id = put(j.images, {
          mimeType: 'image/jpeg',
          bufferView: view(Uint8Array.from(raw, c => c.charCodeAt(0))),
        });
        maps.set(mat.map, put(j.textures, { source: id }));
      }
      p.baseColorTexture = { index: maps.get(mat.map) };
    }
    return put(j.materials, { name: mat.name || 'Lario', doubleSided: true, pbrMetallicRoughness: p });
  }
  const u = buildRider({ rider: type, ...gear });
  try {
    await u.userData.ready;
    const rider = u.userData.model.root,
      all = [];
    const anim = { name: 'Cadence 75 rpm', channels: [], samplers: [] };
    const times = accessor(
      Float32Array.from({ length: frames + 1 }, (_, i) => (0.8 * i) / frames),
      1,
      true
    );
    function channel(node, path, output) {
      const sampler = put(anim.samplers, { input: times, output, interpolation: 'LINEAR' });
      anim.channels.push({ sampler, target: { node, path } });
    }
    const weights = new Float32Array((frames + 1) * (frames - 1));
    for (let i = 1; i < frames; i++) weights[i * (frames - 1) + i - 1] = 1;
    const track = accessor(weights, 1);
    const scene = j.scenes[j.scene || 0];
    const base = j.nodes[scene.nodes[0]];
    base.rotation = u.userData.frame.quaternion.toArray();
    base.translation = u.userData.frame.position.toArray();
    const rotors = ['Wheel_Rear', 'Wheel_Front', 'Crankset', 'Pedal_L', 'Pedal_R'].map(name => ({
      obj: u.getObjectByName(name),
      node: j.nodes.findIndex(n => n.name === name),
      samples: [],
    }));
    const parent = { name: type === 'vrouw' ? 'Renster' : 'Renner', children: [] };
    scene.nodes.push(put(j.nodes, parent));
    scene.name = 'CUBE Attain';
    rider.traverse(o => {
      if (!o.isMesh) return;
      const { uv, color, position } = o.geometry.attributes;
      const attr = {},
        pr = { attributes: attr, material: material(o.material, uv), targets: [] };
      if (o.geometry.index) pr.indices = accessor(o.geometry.index.array, 1);
      for (const [a, tag, size] of [
        [uv, 'TEXCOORD_0', 2],
        [color, 'COLOR_0', 3],
      ])
        if (a) {
          const ar = new Float32Array(a.count * size);
          for (let i = 0; i < a.count; i++) for (let k = 0; k < size; k++) ar[i * size + k] = a.getComponent(i, k);
          attr[tag] = accessor(ar, size);
        }
      const name = o.name || 'Detail_' + all.length;
      const mesh = put(j.meshes, { name, primitives: [pr], weights: Array(frames - 1).fill(0) });
      const node = put(j.nodes, { name, mesh });
      parent.children.push(node);
      channel(node, 'weights', track);
      all.push({ o, pr, count: position.count, tmp: new T.BufferGeometry().setIndex(o.geometry.index) });
    });
    const point = new T.Vector3();
    for (let f = 0; f <= frames; f++) {
      const angle = (f * 2 * Math.PI) / frames;
      updateLegs(u, angle, angle * 3);
      u.updateMatrixWorld(true);
      for (const { obj, samples } of rotors) samples.push(...obj.quaternion.toArray());
      if (f === frames) break;
      for (const item of all) {
        const { count, o, pr, tmp } = item;
        const pos = new Float32Array(count * 3);
        for (let i = 0; i < count; i++)
          o.getVertexPosition(i, point)
            .applyMatrix4(o.matrixWorld)
            .toArray(pos, 3 * i);
        tmp.setAttribute('position', new T.BufferAttribute(pos, 3));
        tmp.computeVertexNormals();
        const normal = tmp.attributes.normal.array.slice();
        if (f === 0) {
          item.orig = pos;
          item.norm = normal;
          pr.attributes.POSITION = accessor(pos, 3, true);
          pr.attributes.NORMAL = accessor(normal, 3);
        } else {
          for (let k = 0; k < pos.length; k++) {
            pos[k] -= item.orig[k];
            normal[k] -= item.norm[k];
          }
          pr.targets.push({ POSITION: accessor(pos, 3, true), NORMAL: accessor(normal, 3) });
        }
      }
      if (f % 4 === 0) await new Promise(r => setTimeout(r, 0));
    }
    for (const { node, samples } of rotors) {
      j.nodes[node].rotation = samples.slice(0, 4);
      channel(node, 'rotation', accessor(new Float32Array(samples), 4));
    }
    j.animations = [anim];
    j.buffers[0].byteLength = cursor;
    j.asset.generator = 'Garagefiets 15.5';
    j.asset.copyright = 'Includes modified REZVIVO components, GPL-3.0-or-later';
    const json = new TextEncoder().encode(JSON.stringify(j)),
      pad = new Uint8Array((4 - (json.length % 4)) % 4).fill(32);
    const len = json.length + pad.length;
    return new Blob(
      [
        new Uint32Array([0x46546c67, 2, 28 + len + cursor, len, 0x4e4f534a]),
        json,
        pad,
        new Uint32Array([cursor, 0x004e4942]),
        ...binary,
      ],
      { type: 'model/gltf-binary' }
    );
  } finally {
    removeRider(u);
  }
}
