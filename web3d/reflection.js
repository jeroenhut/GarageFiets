import * as T from 'three';
const clipMatrix = new T.Matrix4(), frustum = new T.Frustum(), bounds = new T.Box3();
// Reproject the last low-resolution capture as the cyclist moves.
const view = new T.PerspectiveCamera(),
  up = new T.Vector3(),
  forward = new T.Vector3();
const plane = new T.Plane(),
  clip = new T.Vector4(),
  q = new T.Vector4();
export const projection = new T.Matrix4(),
  weight = { value: 0 };
let target,
  water,
  level,
  last = -Infinity,
  previous = new T.Vector3(),
  direction = new T.Vector3();
export let captures = 0;
export function lakeTexture() {
  target ||= new T.RenderTarget(448, 252, { type: T.HalfFloatType, depthBuffer: true });
  return target.texture;
}
export function attachLake(mesh) {
  water = mesh;
  water.geometry.computeBoundingBox();
  water.updateWorldMatrix(true, false);
  bounds.copy(water.geometry.boundingBox).applyMatrix4(water.matrixWorld);
  level = bounds.max.y;
  last = -Infinity;
  weight.value = 0;
}
export function reflectLake(renderer, scene, camera, quality, time, force = false) {
  if (!water || !water.visible || !water.parent?.parent) return;
  const height = camera.position.y - level,
    high = T.MathUtils.smoothstep(height, 31, 155),
    fade = (1 - 0.48 * high) * (1 - T.MathUtils.smoothstep(height, 540, 860));
  if (height < 0.1 || fade <= 0 || (quality.software && !quality.photoState && !force)) {
    weight.value = 0;
    last = -Infinity;
    return;
  }
  camera.updateMatrixWorld();
  clipMatrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
  frustum.setFromProjectionMatrix(clipMatrix, camera.coordinateSystem);
  if (!frustum.intersectsBox(bounds)) {
    weight.value = 0;
    last = -Infinity;
    return;
  }
  camera.getWorldDirection(forward);
  const delta = previous.distanceTo(camera.position),
    turn = forward.dot(direction);
  // Van bovenaf beweegt het spiegelbeeld traag. Hergebruik het langer op de klim.
  const interval = (quality.integrated ? 180 : 82) + high * 300;
  if (!force && delta < 3 + high * 9 && turn > 0.986 && time - last < interval) return;
  if (!force && delta < 0.02 && turn > 0.999995 && time - last < 650) return;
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
