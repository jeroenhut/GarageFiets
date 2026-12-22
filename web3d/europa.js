// Europese bouwkit in de speler: losse planten, veldmodules en strooiobjecten uit web3d/packs/europa.
import { isTree } from './woodland.js';
import { MIDDEN } from './lagen.js';
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const pack = new URL('./packs/europa/', import.meta.url),
  plants = {},
  pending = {};
const gl = new GLTFLoader(),
  tl = new T.TextureLoader();
let manifest;
const grass = /^(wheat|barley|roots|maize|sunflower|rape|meadow|heather|reeds|flowers|vine|fern)$/;
const trees = /^(oak|beech|poplar|birch|apple|olive)$/;
export async function setupEurope(w, A, plantLit, windify) {
  manifest ||= await (await fetch(new URL('textures/assets.json', pack))).json();
  const rules = (await (await fetch(new URL('catalog.json', pack))).json()).assets;
  const used = new Set(
    w.tiles.flatMap(t =>
      Object.keys(t.n || {})
        .filter(k => k.startsWith('eu_'))
        .map(k => k.slice(3))
    )
  );
  for (const k of used) if (isTree(k)) used.delete(k);
  const required = new Set([
    ...(w.europa.materials || Object.keys(manifest)),
    'eu_kassei',
    'eu_akker',
    'eu_stro',
    'eu_grasland',
  ]);
  async function get(f, color) {
    const t = await tl.loadAsync(new URL('textures/' + f, pack).href);
    t.wrapS = t.wrapT = T.RepeatWrapping;
    t.anisotropy = 4;
    if (color) t.colorSpace = T.SRGBColorSpace;
    return t;
  }
  await Promise.all([
    ...Array.from(
      used,
      k =>
        (pending[k] ||= gl.loadAsync(new URL('models/' + k + '.glb', pack).href).then(g => {
          const mesh = g.scene.children[0],
            old = mesh.material;
          const rule = rules.find(row => row.id === k);
          if (rule) {
            old.side = rule.doubleSided ? T.DoubleSide : T.FrontSide;
            plants[k] = { geo: mesh.geometry, mat: old };
            return;
          }
          const m = new T.MeshLambertMaterial({
            vertexColors: true,
            map: old.map,
            side: T.DoubleSide,
            alphaTest: old.map ? (trees.test(k) ? 0.34 : 0.27) : 0,
          });
          if (old.map) {
            old.map.anisotropy = 4;
            plantLit(windify(m, trees.test(k) ? 0.009 : 0.047));
          }
          plants[k] = { geo: mesh.geometry, mat: m };
        }))
    ),
    ...Object.entries(manifest)
      .filter(([k]) => required.has(k) && !A[k])
      .map(async ([k, v]) => {
        const f = v.files;
        const [map, normalMap, roughnessMap] = await Promise.all([get(f.color, true), get(f.normal), get(f.rough)]);
        A[k] = { map, normalMap, roughnessMap, scale: v.scale };
      }),
  ]);
}
const yAxis = new T.Vector3(0, 1, 0),
  rot = new T.Quaternion(),
  d = new T.Object3D();
export function scatter(group, inst, season) {
  const tracking = (group.userData.europe = []);
  for (const [key, items] of Object.entries(inst)) {
    if (!key.startsWith('eu_')) continue;
    delete inst[key];
    const k = key.slice(3),
      p = plants[k];
    if (!p) continue;
    const tree = trees.test(k),
      low = grass.test(k);
    if (season === 'winter' && /^(flowers|sunflower|helianthus|rape)$/.test(k)) continue;
    const crop = /^(wheat|barley|maize|corn|sunflower|rape|roots)$/.test(k);
    const height =
      low || crop
        ? ({ lente: crop ? 0.51 : 0.87, herfst: crop ? 0.49 : 0.86, winter: crop ? 0.12 : 0.49 }[season] ?? 1)
        : 1;
    const size = tree ? 88 : 60,
      bins = new Map();
    for (const row of items) {
      const id = Math.floor(row[0] / size) + ',' + Math.floor(row[2] / size);
      if (!bins.has(id)) bins.set(id, []);
      bins.get(id).push(row);
    }
    for (const batch of bins.values()) {
      const mesh = new T.InstancedMesh(p.geo, p.mat, batch.length);
      const color = new T.Color(),
        up = new T.Vector3();
      batch.forEach(([x, y, z, s, a, nx = 0, nz = 0], i) => {
        up.set(nx, Math.sqrt(Math.max(0.01, 1 - nx * nx - nz * nz)), nz).normalize();
        d.position.set(x, y, z);
        const patch = Math.sin(0.14 * x + 0.15 * z) * Math.sin(0.19 * x - 0.063 * z);
        d.scale.set(s, s * height * (low ? 1 + 0.13 * patch : 1), s);
        d.quaternion.setFromUnitVectors(yAxis, up).multiply(rot.setFromAxisAngle(yAxis, a));
        d.updateMatrix();
        mesh.setMatrixAt(i, d.matrix);
        const f = 0.94 + 0.085 * Math.sin(16.34 * x + 8.9 * z);
        color.setRGB(f, f, 0.98 * f);
        if (low || crop) {
          color.multiplyScalar(0.97 + 0.16 * patch);
          if (season === 'lente') color.multiply(new T.Color(crop ? 0.63 : 1, 1.14, 0.91));
          if (season === 'herfst' || season === 'winter') color.multiply(new T.Color(1.19, 0.85, 0.67));
        }
        mesh.setColorAt(i, color);
      });
      mesh.castShadow = !low;
      if (!tree) mesh.layers.set(MIDDEN);
      mesh.receiveShadow = true;
      mesh.computeBoundingSphere();
      group.add(mesh);
      tracking.push({
        mesh,
        c: mesh.boundingSphere.center,
        r: mesh.boundingSphere.radius,
        range: tree ? 360 : low ? 155 : 125,
      });
    }
  }
}
export function europeRange(group, x, z, scale) {
  for (const { mesh, c, r, range } of group.userData.europe || []) {
    mesh.visible = (c.x - x) ** 2 + (c.z - z) ** 2 < (scale * range + r) ** 2;
  }
}
export function fields(sh, A) {
  Object.assign(sh.uniforms, {
    grainMap: { value: A.eu_stro.map },
    rowMap: { value: A.eu_akker.map },
    pastureMap: { value: A.eu_grasland.map },
  });
  sh.vertexShader =
    'attribute vec2 perceel; varying vec2 crop;\n' +
    sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\ncrop=perceel;');
  sh.fragmentShader =
    'varying vec2 crop;uniform sampler2D grainMap,rowMap,pastureMap;\n' +
    sh.fragmentShader.replace(
      'diffuseColor.rgb *= base * d;',
      `
  if(crop.x>.04) {
    vec2 p=mat2(cos(crop.y),sin(crop.y),-sin(crop.y),cos(crop.y))*vWp.xz;
    float strip=sin(p.y*1.04)+.24*sin(p.y*6.28);
    float f=1.;
    if(crop.x<1.5) f=texture2D(grainMap,p.yx*.175).g/.41;
    else if(crop.x<2.5) f=texture2D(rowMap,p.yx*.17).g/.30;
    else f=texture2D(pastureMap,p.yx*.165).g/.36;
    d=mix(d,vec3(clamp(f,.54,1.52)*(.96+.069*strip)),smoothstep(.03,.94,crop.x)*.72);
  }
  diffuseColor.rgb *= base * d;`
    );
}
