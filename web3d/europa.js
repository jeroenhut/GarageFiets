// Europese bouwkit in de speler: losse planten, veldmodules en strooiobjecten uit web3d/packs/europa.
import { isTree } from './woodland.js';
import { MIDDEN } from './lagen.js';
import { buiten, dier, dierNu, vervang } from './dieren.js';
import { midden } from './karakter.js';
import { vlagKleur } from './vlaggen.js';
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const pack = new URL('./packs/europa/', import.meta.url),
  plants = {},
  pending = {};
const gl = new GLTFLoader(),
  tl = new T.TextureLoader();
let manifest,
  ras = () => null;
const grass = /^(wheat|barley|roots|maize|sunflower|rape|meadow|heather|reeds|flowers|vine|fern)$/;
const trees = /^(oak|beech|poplar|birch|apple|olive)$/;
/** Laadt de planten en texturen die deze wereld nodig heeft, en niet meer. */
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
  // vee van de streek: dezelfde plek in de wei, een ander ras
  const vee = [...used].map(k => vervang(w.karakter, k)).filter(Boolean);
  ras = k => vervang(w.karakter, k);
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
    ...vee.map(dier),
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
          plants[k] = {
            geo: /^(flowers|fern|heather|reeds|meadow)$/.test(k) ? pol(mesh.geometry) : mesh.geometry,
            mat: m,
          };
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
  if (used.has('vlaggenmast')) await vlag(w);
}
/** Vlaggenmast met de vlag van het land: de mast uit het model, met een nieuw doek eraan (vlaggen.js). */
let mast = null;
/** Geeft de vlaggenmast de vlag van het land waar je rijdt. */
async function vlag(w) {
  if (!plants.vlaggenmast) return;
  mast ||= plants.vlaggenmast.geo;
  let land = null;
  try {
    const { lat, lon } = midden(w);
    land = (await (await fetch(`/api3d/land?lat=${lat.toFixed(4)}&lon=${lon.toFixed(4)}`)).json()).land;
  } catch {} // onbekend: een effen doek
  const bron = mast.index ? mast.toNonIndexed() : mast,
    P = bron.attributes.position,
    N = bron.attributes.normal,
    C = bron.attributes.color,
    p = [],
    n = [],
    c = [];
  for (let i = 0; i < P.count; i += 3) {
    const doek = [0, 1, 2].every(k => P.getX(i + k) > 0.047 && P.getY(i + k) > 4.9 && P.getY(i + k) < 6.72);
    if (doek) continue;
    for (let k = i; k < i + 3; k++) {
      p.push(P.getX(k), P.getY(k), P.getZ(k));
      n.push(N.getX(k), N.getY(k), N.getZ(k));
      c.push(C.getX(k), C.getY(k), C.getZ(k));
    }
  }
  const B = 30,
    H = 18,
    kleur = new T.Color(),
    punt = (u, v) => [0.05 + u * 1.85, 6.65 - v * 1.26 - 0.28 * u * u, 0.13 * Math.sin(u * 5.2) * u];
  for (let i = 0; i < B; i++)
    for (let j = 0; j < H; j++) {
      const hoek = (a, b) => [(i + a) / B, (j + b) / H];
      kleur.set('#' + vlagKleur(land, (i + 0.5) / B, (j + 0.5) / H));
      const u = (i + 0.5) / B,
        helling = 0.13 * (Math.sin(u * 5.2) + u * 5.2 * Math.cos(u * 5.2)),
        lang = Math.hypot(helling, 1.85);
      for (const [a, b] of [
        [0, 0],
        [0, 1],
        [1, 1],
        [1, 1],
        [1, 0],
        [0, 0],
      ]) {
        // prettier-ignore
        p.push(...punt(...hoek(a, b)));
        n.push(-helling / lang, 0, 1.85 / lang);
        c.push(kleur.r, kleur.g, kleur.b);
      }
    }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  g.setAttribute('normal', new T.Float32BufferAttribute(n, 3));
  g.setAttribute('color', new T.Float32BufferAttribute(c, 3));
  if (plants.vlaggenmast.geo !== mast) plants.vlaggenmast.geo.dispose();
  plants.vlaggenmast.geo = g;
}
/** Een pol bloemen of varens. Het model bestaat uit vier gekruiste kaarten van 1,8 m: dat zag eruit als een afgezaagd blok.
 * Hier wordt het een losse groep smalle plukjes, in het midden dicht en hoog, naar de rand toe ijl en laag. */
function pol(bron) {
  bron.computeBoundingBox();
  const { min, max } = bron.boundingBox,
    voet = min.y,
    top = max.y,
    p = [],
    uv = [],
    col = [];
  let zaad = 11;
  const q = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 26; i++) {
    const r = 1.15 * Math.pow(q(), 0.8),
      a = i * 2.399 + q(),
      x = Math.cos(a) * r,
      z = Math.sin(a) * r * 0.8,
      w = 0.17 + 0.12 * q(),
      t = q() * Math.PI,
      u = Math.cos(t) * w,
      v = Math.sin(t) * w,
      h = top * (0.72 + 0.4 * q()) * (1 - 0.42 * (r / 1.15) ** 2),
      dx = (q() - 0.5) * 0.16 + x * 0.09,
      dz = (q() - 0.5) * 0.16 + z * 0.09,
      u0 = q() * 0.8,
      u1 = u0 + w * 0.62,
      licht = 0.84 + 0.16 * q();
    const hoek = [
      [x - u, voet, z - v, u0, 1],
      [x + u, voet, z + v, u1, 1],
      [x + u * 1.25 + dx, h, z + v * 1.25 + dz, u1, 0],
      [x - u * 1.25 + dx, h, z - v * 1.25 + dz, u0, 0],
    ];
    for (const k of [0, 1, 2, 2, 3, 0]) {
      p.push(...hoek[k].slice(0, 3));
      uv.push(hoek[k][3], hoek[k][4]);
      col.push(licht, licht, licht);
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new T.Float32BufferAttribute(col, 3));
  g.setAttribute(
    'normal',
    new T.Float32BufferAttribute(
      p.map((_, i) => (i % 3 === 1 ? 1 : 0)),
      3
    )
  );
  bron.dispose();
  return g;
}
const yAxis = new T.Vector3(0, 1, 0),
  rot = new T.Quaternion(),
  d = new T.Object3D();
// Gebruik de lokale grenzen van het al geladen model. Het plaatsen van varianten
// vraagt zo geen extra GLB of tweede kopie van de oorspronkelijke geometrie.
export function modelgrens(naam) {
  const geo = plants[naam]?.geo;
  if (!geo) return;
  if (!geo.boundingBox) geo.computeBoundingBox();
  return geo.boundingBox;
}
/**
 * Zet planten en losse dingen uit een tegel in de wereld. Wat hier getekend is, verdwijnt uit `inst`, zodat het niet
 * dubbel komt.
 */
export function scatter(group, inst, season, modern) {
  const tracking = (group.userData.europe ||= []);
  for (const [key, items] of Object.entries(inst)) {
    if (!key.startsWith('eu_')) continue;
    delete inst[key];
    const k = key.slice(3),
      soort = ras(k),
      eigen = soort && dierNu(soort),
      p = eigen && plants[k] ? { geo: eigen, mat: plants[k].mat } : plants[k];
    if (!p || (soort && !buiten(soort, season))) continue;
    const tree = trees.test(k),
      low = grass.test(k);
    if (modern && k === 'meadow') continue; // het nieuwe beeld heeft eigen gras (gras.js); deze pollen werden donkere blokken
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
        if (k === 'meadow') color.multiplyScalar(1.7); // net zo licht als de wei eronder
        if (low || crop) {
          color.multiplyScalar(0.97 + 0.16 * patch);
          if (season === 'lente') color.multiply(new T.Color(crop ? 0.63 : 1, 1.14, 0.91));
          if (k === 'heather' && season !== 'zomer')
            color.multiply(new T.Color(0.52, 1.15, 0.5)); // heide bloeit in augustus, daarbuiten is hij bruin
          else if (season === 'herfst' || season === 'winter') color.multiply(new T.Color(1.19, 0.85, 0.67));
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
/** Voegt gewassen toe aan het materiaal van de grond, in het klassieke beeld (WebGL). */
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
