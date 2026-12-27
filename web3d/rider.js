// Coordinates in metres: rear contact patch at the origin, forward along -Z.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { maakRenner } from './renner.js';
const loader = new GLTFLoader(),
  sources = new Map(),
  base = new URL('./packs/rider/', import.meta.url);
const plaats = file => window.bikes?.[file] || new URL(file, base).href;
const V = (...a) => new THREE.Vector3(...a);
const pi = Math.PI;
/** Laadt een model één keer. Na een fout mag het opnieuw geprobeerd worden. */
function source(file) {
  if (!sources.has(file))
    sources.set(
      file,
      loader.loadAsync(plaats(file)).then(
        ({ scene }) => scene,
        err => {
          sources.delete(file);
          throw err;
        }
      )
    );
  return sources.get(file);
}
export function preloadRider(type) {
  return Promise.all(['Cube_Ride.glb', type === 'vrouw' ? 'vrouw.glb' : 'man.glb'].map(source));
}
/** De fiets met renner. userData.ready is klaar als alles geladen is; bot = de gewrichten, pedaal en stuur bewegen mee. */
export function buildRider(c = {}) {
  const g = new THREE.Group(),
    u = g.userData;
  g.name = 'Cube_Attain';
  u.kind = c.rider === 'vrouw' ? 'vrouw' : 'man';
  u.ready = Promise.all([source('Cube_Ride.glb'), maakRenner(source, plaats, u.kind, c)]).then(([bike, renner]) => {
    if (u.disposed) return renner.weg();
    const frame = (u.frame = bike.clone());
    frame.rotation.y = pi / 2;
    frame.position.z = -0.49990099;
    g.add(frame);
    u.cranks = frame.getObjectByName('Crankset');
    u.wheels = ['Wheel_Rear', 'Wheel_Front'].map(k => frame.getObjectByName(k));
    u.pedals = ['Pedal_L', 'Pedal_R'].map(k => frame.getObjectByName(k));
    u.controls = frame.getObjectByName('Steering');
    g.add(renner.root);
    u.model = renner;
    // waar de handen het stuur vasthouden en de schoenplaatjes het pedaal, in de bindstand
    g.updateMatrixWorld(true);
    // (gemeten vanuit de fiets zelf: die kan al op de weg staan als het model binnenkomt)
    u.stuur0 = g.matrixWorld.clone().invert().multiply(u.controls.matrixWorld).invert();
    u.plaatje = plaatje(u, pi / 2, 1);
    g.traverse(o => {
      if (o.isMesh) o.castShadow = o.receiveShadow = true;
    });
    updateLegs(g, 0, 0);
  });
  return g;
}
export function removeRider(g) {
  if (!g) return;
  g.userData.disposed = true;
  g.removeFromParent();
  g.userData.model?.weg();
}
const kruk = ang => pi / 2 - Math.atan2(-0.0370297, 0.16663366) - ang;
const helling = a => -0.065 - 0.116 * Math.sin(a - 0.46);
/** Plek van het schoenplaatje op het pedaal in het stelsel van de fiets. s: -1 = links, 1 = rechts. */
function plaatje(u, ang, s) {
  const crank = kruk(ang),
    pedal = u.pedals[s > 0 ? 1 : 0],
    g = u.frame.parent;
  u.cranks.rotation.z = crank;
  pedal.rotation.z = -crank + helling(ang + (s > 0 ? 0 : pi));
  pedal.updateWorldMatrix(true, false);
  return g.worldToLocal(pedal.localToWorld(V(0, 0.012, 0.044 * s)));
}

/** kijk = hoe ver het hoofd de bocht in draait (rad, rechts is plus), leun = hoe schuin de fiets hangt. */
export function updateLegs(g, ang, wheel = 0, steer = 0, kijk = 0, leun = 0) {
  const u = g.userData,
    m = u.model;
  if (!m) return;
  for (const obj of u.wheels) obj.rotation.z = -wheel;
  if (u.lastAngle === ang && u.lastSteer === steer && u.lastKijk === kijk) return;
  u.lastAngle = ang;
  u.lastSteer = steer;
  u.lastKijk = kijk;
  u.controls.rotation.y = steer;
  g.updateWorldMatrix(true, false);
  u.controls.updateWorldMatrix(true, false);
  const inverse = g.matrixWorld.clone().invert(),
    stuur = inverse.multiply(u.controls.matrixWorld).multiply(u.stuur0),
    qHand = new THREE.Quaternion().setFromRotationMatrix(stuur);
  const { op, aan } = m.romp(ang, kijk, leun),
    [dij, scheen, boven, onder] = m.lengte;
  for (const s of [-1, 1]) {
    const k = s < 0 ? 'L' : 'R';
    m.ledemaat('arm', k, op('Bovenarm' + k), m.rust['Hand' + k].clone().applyMatrix4(stuur), boven, onder, qHand);
    // de voet kantelt met het pedaal mee, om het schoenplaatje
    const a = ang + (s > 0 ? 0 : pi),
      p = plaatje(u, ang, s),
      qVoet = new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), helling(a) - helling(pi / 2)),
      p0 = u.plaatje.clone();
    p0.x *= s;
    const enkel = m.rust['Voet' + k].clone().sub(p0).applyQuaternion(qVoet).add(p);
    m.ledemaat('been', k, aan('Dij' + k), enkel, dij, scheen, qVoet);
  }
}
