// Spiegeling in het water: de wereld nog een keer getekend, ondersteboven, voor één water tegelijk.
import * as T from 'three';
// Reproject the last low-resolution capture as the cyclist moves.
const view = new T.PerspectiveCamera(),
  up = new T.Vector3(),
  forward = new T.Vector3();
const plane = new T.Plane(),
  clip = new T.Vector4(),
  q = new T.Vector4();
export const projection = new T.Matrix4(),
  weight = { value: 0 },
  peil = { value: 0 }; // hoogte van het gespiegelde water
let target,
  water,
  level,
  last = -Infinity,
  previous = new T.Vector3(),
  direction = new T.Vector3();
export let captures = 0;
export function lakeTexture() {
  target ||= new T.RenderTarget(960, 540, { type: T.HalfFloatType, depthBuffer: true });
  return target.texture;
}
/** Water in tegels: het vlak dat je het best ziet (dichtbij en voor je, binnen 170 m) krijgt de spiegel. */
let gezocht = -Infinity;
const plekken = new WeakMap(),
  dozen = new WeakMap(),
  hier = new T.Vector3(),
  kegel = new T.Frustum(),
  ruim = new T.Box3(),
  blik = new T.Matrix4();
/**
 * Kan dit water in beeld zijn? Tot 15.9 werd ook water achter je gespiegeld. De doos krijgt een ruime rand (een derde van de
 * afstand, zo'n 18 graden), zodat de spiegel er al is als je er een bocht later naar toe draait.
 */
function inZicht(mesh, camera) {
  let doos = dozen.get(mesh);
  if (!doos) {
    mesh.geometry.computeBoundingBox();
    mesh.updateWorldMatrix(true, false);
    dozen.set(mesh, (doos = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld)));
  }
  ruim.copy(doos).expandByScalar(6 + 0.33 * doos.distanceToPoint(camera.position));
  return kegel.intersectsBox(ruim);
}
function punten(mesh) {
  if (plekken.has(mesh)) return plekken.get(mesh);
  const p = mesh.geometry.attributes.position,
    stap = Math.max(1, Math.floor(p.count / 400)),
    uit = [];
  mesh.updateWorldMatrix(true, false);
  for (let i = 0; i < p.count; i += stap)
    uit.push(new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld));
  plekken.set(mesh, uit);
  return uit;
}
/**
 * Zoekt het dichtstbijzijnde water in beeld. Alleen dat ene vlak krijgt een echte spiegeling, want die kost een extra
 * tekenbeurt.
 */
export function zoekWater(vlakken, materiaal, camera, tijd, nu = false) {
  if (!nu && tijd - gezocht < 400) return;
  gezocht = tijd;
  camera.getWorldDirection(forward);
  kegel.setFromProjectionMatrix(
    blik.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
    camera.coordinateSystem,
    camera.reversedDepth
  );
  let best = null,
    bij = 170;
  for (const mesh of vlakken.filter(v => v.parent)) {
    if (!inZicht(mesh, camera)) continue;
    for (const p of punten(mesh)) {
      const d = hier.copy(p).sub(camera.position).length();
      if (d > 170) continue;
      const s = d * (hier.dot(forward) > 0 ? 1 : 2.5);
      if (s < bij) ((bij = s), (best = p));
    }
  }
  if (!best) {
    water = null;
    weight.value = 0;
    return;
  }
  if (!water || Math.abs(level - best.y) > 0.05) last = -Infinity;
  level = best.y;
  peil.value = level;
  water = materiaal; // tijdens de opname is het water zelf even weg
}
export function attachLake(mesh) {
  water = mesh;
  water.geometry.computeBoundingBox();
  level = water.geometry.boundingBox.max.y;
  last = -Infinity;
  weight.value = 0;
}
/**
 * Tekent de wereld ondersteboven voor de spiegeling in het water. Van hoog bekeken verdwijnt hij, want dan zie je
 * hem niet.
 */
export function reflectLake(renderer, scene, camera, quality, time, force = false) {
  if (!water || !water.visible || !(water.isMaterial || water.parent?.parent)) return;
  const height = camera.position.y - level,
    fade = 1 - T.MathUtils.smoothstep(height, 31, 76);
  if (height < 0.1 || fade <= 0 || (quality.software && !quality.photoState && !force)) {
    weight.value = 0;
    last = -Infinity;
    return;
  }
  camera.updateMatrixWorld();
  camera.getWorldDirection(forward);
  const delta = previous.distanceTo(camera.position),
    turn = forward.dot(direction);
  if (!force && delta < 3 && turn > 0.986 && time - last < (quality.integrated ? 180 : 82)) return;
  if (!force && delta < 0.02 && turn > 0.999995 && time - last < 650) return;
  view.layers.set(0); // in het water zie je gebouwen, bomen en bergen; gras, verkeer en klein spul vallen weg (lagen.js)
  view.position.copy(camera.position);
  view.position.y = 2 * level - camera.position.y;
  direction.copy(forward);
  forward.y *= -1;
  up.set(0, 1, 0).applyQuaternion(camera.quaternion);
  up.y *= -1;
  view.up.copy(up);
  view.lookAt(forward.add(view.position));
  view.updateMatrixWorld();
  view.coordinateSystem = renderer.coordinateSystem;
  view.aspect = camera.aspect;
  view.fov = camera.fov + 5;
  view.near = 0.1;
  view.far = camera.far;
  view.updateProjectionMatrix();
  // Oblique near plane clips submerged geometry. NDC near is 0 on GPU and -1 on GL.
  plane.setComponents(0, 1, 0, -level + 0.025).applyMatrix4(view.matrixWorldInverse);
  clip.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
  q.set(Math.sign(clip.x) || 1, Math.sign(clip.y) || 1, 1, 1).applyMatrix4(view.projectionMatrixInverse);
  const gpu = view.coordinateSystem === T.WebGPUCoordinateSystem;
  if (clip.dot(q) < 0.00001) {
    weight.value = 0;
    return;
  }
  clip.multiplyScalar((gpu ? 1 : 2) / clip.dot(q));
  const e = view.projectionMatrix.elements;
  e[2] = clip.x;
  e[6] = clip.y;
  e[10] = clip.z + (gpu ? 0 : 1);
  e[14] = clip.w;
  view.projectionMatrixInverse.copy(view.projectionMatrix).invert();
  projection.multiplyMatrices(view.projectionMatrix, view.matrixWorldInverse);
  const old = renderer.getRenderTarget(),
    auto = renderer.shadowMap.autoUpdate;
  try {
    water.visible = false;
    renderer.shadowMap.autoUpdate = false;
    renderer.setRenderTarget(target);
    renderer.render(scene, view);
    previous.copy(camera.position);
    last = time;
    weight.value = 0.78 * fade;
    captures++;
  } finally {
    renderer.setRenderTarget(old);
    renderer.shadowMap.autoUpdate = auto;
    water.visible = true;
  }
}
