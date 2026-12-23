// Coordinates in metres: rear contact patch at the origin, forward along -Z.
import { anatomy, KLEDING } from './anatomy.js';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clone as skClone } from 'three/addons/utils/SkeletonUtils.js';
const loader = new GLTFLoader(),
  sources = new Map(),
  base = new URL('./packs/rider/', import.meta.url);
const V = (...a) => new THREE.Vector3(...a),
  Q = (x, y, z) => new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'));
const pi = Math.PI;
function source(file) {
  if (!sources.has(file)) {
    const task = loader.loadAsync(new URL(file, base).href).then(({ scene }) => {
      // The fitted cycling pose uses skeletal animation. Don't send unused
      // corrective targets for other sports to the GPU.
      scene.traverse(m => {
        if (!m.isSkinnedMesh) return;
        m.geometry.morphAttributes = {};
        m.morphTargetInfluences = m.morphTargetDictionary = undefined;
      });
      return scene;
    });
    sources.set(
      file,
      task.catch(err => {
        sources.delete(file);
        throw err;
      })
    );
  }
  return sources.get(file);
}
export function preloadRider(type) {
  return Promise.all(['Cube_Ride.glb', type === 'vrouw' ? 'Fenna.glb' : 'Floris.glb'].map(source));
}
function kit(root, c, female) {
  const hidden = [];
  root.traverse(o => {
    if (!o.isMesh) return;
    const m = (o.material = o.material.clone()),
      name = m.name.toLowerCase();
    if (
      /^(Part_Shorts|Part_Jersey|Part_Socks|Part_Sleeves|KitLogo)/.test(m.name) ||
      (name.startsWith('skin') && o.geometry.attributes.position.count < 1000) ||
      (name === 'zipper hardware' && o.geometry.attributes.position.count !== 33)
    )
      hidden.push(o);
    if (name.startsWith('head_anatomical')) {
      const geom = (o.geometry = o.geometry.clone());
      o.userData.ownGeometry = true;
      const pos = geom.getAttribute('position'),
        index = geom.index.array,
        tri = [];
      const shade = new THREE.BufferAttribute(new Float32Array(pos.count * 3), 3);
      // The new torso supplies its own neck and collar.
      for (let i = 0; i < index.length; i += 3) {
        if (Math.min(pos.getY(index[i]), pos.getY(index[i + 1]), pos.getY(index[i + 2])) > 1.433)
          tri.push(index[i], index[i + 1], index[i + 2]);
      }
      geom.setIndex(tri);
      for (let i = 0; i < pos.count; i++) {
        const x = Math.abs(pos.getX(i)),
          y = pos.getY(i),
          z = pos.getZ(i);
        const jaw = Math.exp(-(((y - 1.465) / 0.038) ** 2)),
          cheek = Math.exp(-(((y - 1.514) / 0.021) ** 2 + ((x - 0.038) / 0.024) ** 2));
        pos.setXYZ(
          i,
          pos.getX(i) * (1 - jaw * (female ? 0.05 : 0.07) + 0.045 * cheek),
          y - 0.003 * jaw,
          z + 0.003 * cheek + 0.004 * jaw * Math.max(0, z * 10)
        );
        const stubble = female
          ? 0
          : THREE.MathUtils.smoothstep(z, -0.024, 0.034) *
            (1 - THREE.MathUtils.smoothstep(y, 1.462 + x * 0.66, 1.48 + x * 0.56));
        const lip = Math.exp(-(((y - 1.49) / 0.006) ** 2 + (x / 0.024) ** 2)) * Math.max(0, Math.min(1, z * 14));
        shade.setXYZ(i, 1.13 - 0.49 * stubble, 0.92 - 0.35 * stubble - 0.25 * lip, 0.82 - 0.27 * stubble - 0.13 * lip);
      }
      geom.computeVertexNormals();
      geom.setAttribute('color', shade);
      m.vertexColors = true;
    }
    if (name.includes('gloves')) {
      m.color.set('#202733');
      m.roughness = 0.86;
      m.metalness = 0;
    }
    if (name.includes('boots') || name.includes('footwear'))
      m.color.set(c.shoes || KLEDING[c.seizoen]?.schoen || '#ffffff');
    if (name.startsWith('skin')) m.color.set(c.skin || '#e2b08c');
  });
  for (const mesh of hidden) {
    mesh.removeFromParent();
    mesh.material.dispose();
  }
}
function equipment(model, c, female) {
  const { B } = model;
  const gear = new THREE.Group();
  gear.scale.setScalar((1 / B.Head.getWorldScale(V()).x) * model.scale);
  B.Head.add(gear);
  const mat = (color, roughness = 0.68, metalness = 0.01) =>
    new THREE.MeshStandardMaterial({ color, roughness, metalness, side: THREE.DoubleSide });
  const black = mat('#161c25'),
    hair = mat(female ? '#512c1b' : '#342522'),
    lens = mat('#106487', 0.14, 0.42);
  function part(geo, m, x = 0, y = 0, z = 0) {
    const o = new THREE.Mesh(geo, m);
    o.userData.ownGeometry = true;
    o.position.set(x, y, z);
    gear.add(o);
    return o;
  }
  function oval(m, x, y, z, w, h, d) {
    const o = part(new THREE.SphereGeometry(1, 20, 14), m, x, y, z);
    o.scale.set(w, h, d);
    return o;
  }
  function arc(m, r, ...pts) {
    return part(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 16, r, 7, false), m);
  }
  oval(hair, 0, 0.047, 0.025, 0.071, 0.061, 0.052);
  const strand = mat(female ? '#694333' : '#473125');
  for (const s of [-1, 1])
    for (let i = 0; i < 5; i++) {
      const x = (0.065 - 0.002 * i) * s;
      arc(strand, 0.0015, V(x, 0.065, 0.003), V(x, 0.049 - 0.003 * i, 0.036), V(x * 0.72, 0.034 - 0.004 * i, 0.065));
    }
  if (female) {
    const tail = new THREE.Group();
    gear.add(tail);
    tail.position.set(0, 0.039, 0.079);
    model.tail = tail;
    for (let i = -4; i <= 4; i++) {
      const a = i * 0.005;
      const curve = new THREE.CatmullRomCurve3([
        V(a * 0.56, 0.002, 0),
        V(a * 0.72, 0.019, 0.032),
        V(a, 0.014, 0.064),
        V(a * 0.91, -0.002, 0.097),
        V(a * 0.59, -0.017 + 0.003 * i, 0.136 - 0.002 * i * i),
      ]);
      const geo = new THREE.TubeGeometry(curve, 24, 0.0095, 8, false);
      const points = geo.attributes.position;
      for (let j = 0; j <= 24; j++) {
        const t = j / 24,
          mid = curve.getPointAt(t),
          k = 1 - THREE.MathUtils.smoothstep(t, 0.61, 1);
        for (let l = 0; l <= 8; l++) {
          const idx = 9 * j + l,
            v = V()
              .fromBufferAttribute(points, idx)
              .lerp(mid, 1 - k);
          points.setXYZ(idx, v.x, v.y, v.z);
        }
      }
      geo.computeVertexNormals();
      tail.add(part(geo, i % 3 === 0 ? strand : hair));
    }
    oval(black, 0, 0.056, 0.112, 0.026, 0.014, 0.009);
  }
  // Dimensions in millimetres in the anatomical head coordinate frame.
  const aero = c.shell === 'aero',
    split = c.lens === 'split',
    P = (x, y, z) => V(0.001 * x, 0.001 * y, 0.001 * z);
  const shell = mat(c.helmet || '#f2f2f2', 0.31, 0.16),
    foam = mat('#121a27', 0.72);
  function patch(name, m, n, k, fn) {
    const p = [],
      uv = [],
      idx = [];
    for (let i = 0; i <= n; i++)
      for (let j = 0; j <= k; j++) {
        const v = fn(i / n, j / k);
        p.push(v.x, v.y, v.z);
        uv.push(i / n, j / k);
        if (i < n && j < k) {
          const a = i * (k + 1) + j;
          idx.push(a, a + k + 1, a + 1, a + 1, a + k + 1, a + k + 2);
        }
      }
    const geo = new THREE.BufferGeometry();
    geo.setIndex(idx);
    geo.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.computeVertexNormals();
    part(geo, m).name = name;
  }
  function dome(a, t, depth) {
    const x = Math.sin(a),
      z = -Math.cos(a) * Math.cos(t),
      y = Math.cos(a) * Math.sin(t);
    return P(
      x * (96 - depth),
      79 + (103 - depth) * y - 13 * z - 6 * x * x - 14 * y * x * x,
      -37 + z * ((z < 0 ? 122 : aero ? 152 : 138) - depth) + 18 * y * x * x
    );
  }
  patch('EPS', foam, 44, 32, (u, v) => dome((u - 0.5) * pi, pi * v, 8));
  const gaps = aero ? [0, 0.59, 1.22, pi / 2] : [0, 0.246, 0.565, 0.92, 1.29, pi / 2];
  for (const s of [-1, 1]) {
    for (let i = 1; i < gaps.length; i++) {
      const lo = gaps[i - 1],
        hi = gaps[i];
      const rib = (u, v) => {
        const t = v * pi;
        const slot =
          (aero ? 0.036 : 0.082) *
          Math.min(1, Math.sqrt(Math.max(0, Math.sin(t) * 3))) *
          (0.64 + 0.36 * Math.cos(t * 2) ** 2);
        const sweep = x => x + 0.16 * Math.sin(2 * x) * Math.cos(t);
        const a = sweep(lo) + (lo === 0 ? 0 : slot),
          b = sweep(hi) - (hi === pi / 2 ? 0 : slot);
        return dome(s * (a + (b - a) * u), t, -1.7 * Math.sin(pi * u));
      };
      patch('Shell', shell, 8, 36, rib);
      for (const edge of [0, 1])
        if ((edge || lo) && (!edge || hi < pi / 2))
          patch('Vent edge', shell, 1, 36, (u, v) => rib(edge, v).lerp(P(0, 70, -37), 0.09 * u));
    }
    const rim = (u, v) => {
      const t = pi * u,
        a = dome(s * t, 0, 0),
        z = a.z * 1000;
      a.y -=
        v * (0.008 + 0.026 * THREE.MathUtils.smoothstep(z, -16, 64) + 0.013 * THREE.MathUtils.smoothstep(-z, 72, 148));
      a.x *= 1 - 0.018 * v;
      a.z += 0.003 * v * Math.cos(t);
      return a;
    };
    patch('Rim', shell, 36, 3, rim);
    arc(foam, 0.0024, ...Array.from({ length: 25 }, (_, i) => rim(i / 24, 1)));
  }
  function tape(points, width, s) {
    const curve = new THREE.CatmullRomCurve3(points);
    patch('Webbing', black, 24, 1, (t, f) =>
      curve.getPoint(t).addScaledVector(V(s, 0, 0).cross(curve.getTangent(t)).normalize(), (f - 0.5) * width)
    );
  }
  for (const s of [-1, 1]) {
    const join = P((female ? 59 : 66) * s, -8, -27);
    tape([P(83 * s, 81, -69), P(76 * s, 38, -55), join], 0.009, s);
    tape([P(78 * s, 57, 27), P(77 * s, 24, 7), join], 0.009, s);
    tape(
      [
        join,
        P((female ? 53 : 61) * s, -31, -42),
        P((female ? 48 : 56) * s, -49, -59),
        P((female ? 37 : 43) * s, -60, -71),
        P(15 * s, -60, -79),
        P(0, -60, -79),
      ],
      0.011,
      s
    );
    oval(black, join.x, join.y, join.z, 0.003, 0.008, 0.008);
    arc(black, 0.0036, P(83 * s, 53, -77), P(82 * s, 59, -51), P(79 * s, 65, -20), P(77 * s, 59, 1), P(71 * s, 48, 8));
    arc(shell, 0.0017, P(85 * s, 55, -80), P(85 * s, 59, -63), P(83 * s, 62, -43));
  }
  oval(black, female ? 0.04 : 0.048, -0.058, -0.067, 0.007, 0.009, 0.012);
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext('2d'),
    grad = ctx.createLinearGradient(0, 0, 24, 256);
  const hues = split
    ? ['#442243', '#e93630', '#ffb43f', '#ffe899', '#b12437', '#491038']
    : ['#122244', '#1565a5', '#3ae2ff', '#bbf5ff', '#14769e', '#11244b'];
  [0, 0.24, 0.5, 0.56, 0.63, 1].forEach((t, i) => grad.addColorStop(t, hues[i]));
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 256);
  const tex = new THREE.CanvasTexture(canvas);
  tex.flipY = false;
  tex.colorSpace = THREE.SRGBColorSpace;
  lens.color.set('#ffffff');
  lens.metalness = 0.22;
  lens.map = tex;
  lens.userData.personalMap = true;
  const shield = (t, v) => {
    const a = 1.32 * t,
      w = Math.abs(t);
    const y0 = 66 - 10 * w * w - 4 * Math.exp(-t * t * 27);
    const y1 = 21 + (split ? 21 : 18) * w ** 3 + 22 * Math.exp(-t * t * 48);
    return P(86 * Math.sin(a), y0 * (1 - v) + y1 * v, -50 - 107 * Math.cos(a) + 5 * v);
  };
  if (split) {
    for (const s of [-1, 1]) {
      const glass = (u, v) => shield(s * (0.087 + 0.913 * u + 0.046 * v * (1 - u)), v);
      patch('Amber', lens, 26, 8, glass);
      arc(black, 0.002, ...Array.from({ length: 13 }, (_, i) => glass(i / 12, 1)));
      arc(black, 0.0025, glass(0, 0), glass(0, 0.5), glass(0, 1));
    }
  } else patch('Ice', lens, 52, 10, (u, v) => shield(u * 2 - 1, v));
  arc(black, 0.003, ...Array.from({ length: 23 }, (_, i) => shield(i / 11 - 1, 0)));
  arc(black, 0.0025, shield(-0.14, 1), shield(0, 1), shield(0.14, 1));
}
export function buildRider(c = {}) {
  const g = new THREE.Group(),
    u = g.userData;
  g.name = 'Cube_Attain';
  u.kind = c.rider === 'vrouw' ? 'vrouw' : 'man';
  u.ready = preloadRider(u.kind).then(([bike, body]) => {
    if (u.disposed) return;
    const frame = (u.frame = bike.clone());
    frame.rotation.y = pi / 2;
    frame.position.z = -0.49990099;
    g.add(frame);
    u.cranks = frame.getObjectByName('Crankset');
    u.wheels = ['Wheel_Rear', 'Wheel_Front'].map(k => frame.getObjectByName(k));
    u.pedals = ['Pedal_L', 'Pedal_R'].map(k => frame.getObjectByName(k));
    u.controls = frame.getObjectByName('Steering');
    const female = u.kind === 'vrouw',
      root = skClone(body),
      scale = female ? 0.971 : 1.021;
    root.scale.setScalar(scale);
    root.rotation.y = pi;
    kit(root, c);
    const B = {},
      rest = {};
    root.traverse(o => {
      if (o.isBone) {
        B[o.name] = o;
        rest[o.name] = o.quaternion.clone();
      }
    });
    root.updateMatrixWorld(true);
    const avatar = new THREE.Group();
    avatar.name = u.kind;
    const suit = anatomy(avatar, c, female);
    u.model = { root: avatar, rig: root, B, rest, scale, suit };
    // Locate the actual shoe plates in bone space before bending the legs.
    root.updateMatrixWorld(true);
    const plates = [];
    root.traverse(m => {
      if (!m.isSkinnedMesh || m.material.name !== 'Zipper hardware' || m.geometry.attributes.position.count !== 33)
        return;
      for (let i = 0; i < 33; i++) plates.push(m.localToWorld(m.getVertexPosition(i, V())));
    });
    u.offsets = {};
    u.grips = {};
    for (const s of [-1, 1]) {
      const foot = B[s > 0 ? 'R_Foot' : 'L_Foot'],
        pts = plates.filter(v => v.x * s > 0);
      if (!pts.length) throw Error('Schoenplaatjes ontbreken in het model');
      const center = pts.reduce((a, b) => a.add(b), V()).divideScalar(pts.length);
      u.offsets[s] = foot.worldToLocal(center).multiplyScalar(foot.getWorldScale(V()).x);
      u.grips[s] = u.controls.worldToLocal(g.localToWorld(V(0.2 * s, 0.956, -0.883)));
    }
    equipment(u.model, c, female);
    avatar.add(root);
    g.add(avatar);
    g.traverse(o => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        if (o.isSkinnedMesh) o.frustumCulled = false;
      }
    });
    updateLegs(g, 0, 0);
  });
  return g;
}
export function removeRider(g) {
  if (!g) return;
  g.userData.disposed = true;
  g.removeFromParent();
  g.userData.model?.root.traverse(o => {
    if (o.isMesh) {
      if (o.material.userData.personalMap) o.material.map.dispose();
      o.material.dispose();
    }
    if (o.userData.ownGeometry) o.geometry.dispose();
    if (o.isSkinnedMesh) o.skeleton.dispose();
  });
}
const _v1 = new THREE.Vector3(),
  _v2 = new THREE.Vector3(),
  _q1 = new THREE.Quaternion(),
  _q2 = new THREE.Quaternion(),
  _q3 = new THREE.Quaternion();
// draai 'bone' (wereldruimte) zodat de richting naar 'child' naar 'target' wijst
function aim(bone, child, target) {
  bone.updateWorldMatrix(true, true);
  const P = bone.getWorldPosition(_v1.clone()),
    C = child.getWorldPosition(_v2.clone());
  const cur = C.sub(P).normalize(),
    des = target.clone().sub(P).normalize();
  if (cur.lengthSq() < 1e-8 || des.lengthSq() < 1e-8) return;
  _q1.setFromUnitVectors(cur, des);
  bone.getWorldQuaternion(_q2);
  _q2.premultiply(_q1);
  bone.parent.getWorldQuaternion(_q3).invert();
  bone.quaternion.copy(_q3.multiply(_q2));
  bone.updateWorldMatrix(false, true);
}
function setWorldQuat(bone, q) {
  bone.parent.updateWorldMatrix(true, false);
  bone.parent.getWorldQuaternion(_q3).invert();
  bone.quaternion.copy(_q3.multiply(q.clone()));
  bone.updateWorldMatrix(false, true);
}
function ik(A, C, l1, l2, pole) {
  const AC = new THREE.Vector3().subVectors(C, A);
  let d = AC.length();
  d = Math.min(d, l1 + l2 - 1e-3);
  const dir = AC.normalize();
  const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d),
    h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  const perp = pole.clone().addScaledVector(dir, -pole.dot(dir)).normalize();
  return A.clone().addScaledVector(dir, a).addScaledVector(perp, h);
}

/** kijk = hoe ver het hoofd de bocht in draait (rad, rechts is plus), leun = hoe schuin de fiets hangt. */
export function updateLegs(g, ang, wheel = 0, steer = 0, kijk = 0, leun = 0) {
  const u = g.userData;
  if (!u.model) return;
  if (u.lastAngle === ang && u.lastSteer === steer && u.lastKijk === kijk) {
    for (const obj of u.wheels) obj.rotation.z = -wheel;
    return;
  }
  u.lastAngle = ang;
  u.lastSteer = steer;
  u.lastKijk = kijk;
  const { B, rest, tail, suit } = u.model;
  const [femur, tibia, humerus, radius] = suit.lengths;
  const gw = g.getWorldQuaternion(new THREE.Quaternion());
  const crank = pi / 2 - Math.atan2(-0.0370297, 0.16663366) - ang;
  u.cranks.rotation.z = crank;
  for (const obj of u.wheels) obj.rotation.z = -wheel;
  u.controls.rotation.y = steer;
  if (tail) {
    tail.rotation.x = 0.03 * Math.sin(ang * 2);
    tail.rotation.y = 0.095 * Math.sin(ang + 0.7);
  }
  for (const name in rest) B[name].quaternion.copy(rest[name]);
  g.updateWorldMatrix(true, true);
  // Targets are specified in bike coordinates, independent of terrain and heading.
  const matrix = g.matrixWorld,
    inverse = matrix.clone().invert();
  function place(bone, p) {
    bone.position.copy(bone.parent.worldToLocal(p.clone().applyMatrix4(matrix)));
    bone.updateWorldMatrix(false, true);
  }
  const { head, hip, shoulder } = suit.upper(ang);
  place(B.Spine02, head.clone().add(V(0, -0.183, 0.247)));
  setWorldQuat(B.Spine02, gw.clone().multiply(Q(-0.919, 0, 0)));
  place(B.NeckTwist01, head.clone().add(V(0, -0.081, 0.092)));
  setWorldQuat(B.NeckTwist01, gw.clone().multiply(Q(-0.73, -0.3 * kijk, -0.2 * leun)));
  place(B.Head, head);
  setWorldQuat(
    B.Head,
    gw.clone().multiply(Q(-0.07 + 0.014 * Math.sin(ang), 0.023 * Math.sin(ang) - 0.75 * kijk, -0.6 * leun))
  );
  for (const s of [-1, 1]) {
    const p = s < 0 ? 'L_' : 'R_',
      bone = k => B[p + k],
      a = ang + (s > 0 ? 0 : pi);
    const sh = shoulder(s);
    const hand = u.controls.localToWorld(u.grips[s].clone()).applyMatrix4(inverse);
    const elbow = ik(sh, hand, humerus, radius, V(0.39 * s, -0.65, 0.85));
    place(bone('Upperarm'), sh);
    place(bone('Forearm'), elbow);
    place(bone('Hand'), hand);
    setWorldQuat(bone('Hand'), gw.clone().multiply(Q(-1.94, 0, 0).multiply(Q(0, -2.05 * s, 0))));
    for (const f of ['Index', 'Middle', 'Ring', 'Little']) for (let k = 1; k <= 3; k++) bone(f + k)?.rotateX(0.62);
    const thumb = hand
      .clone()
      .add(V(-0.044 * s, -0.029, -0.081))
      .applyMatrix4(matrix);
    aim(bone('Thumb1'), bone('Thumb3'), thumb);
    const pedal = u.pedals[s > 0 ? 1 : 0];
    const tilt = -0.065 - 0.116 * Math.sin(a - 0.46);
    pedal.rotation.z = -crank + tilt;
    const cleat = pedal.localToWorld(V(0, 0.012, 0.044 * s)).applyMatrix4(inverse);
    const qFoot = Q(-1.985 + tilt, 0, 0);
    const ankle = cleat.sub(u.offsets[s].clone().applyQuaternion(qFoot));
    const h = hip(s),
      knee = ik(h, ankle, femur, tibia, V(0.034 * s, 0.23, -1));
    place(bone('Thigh'), h);
    place(bone('Calf'), knee);
    place(bone('Foot'), ankle);
    setWorldQuat(bone('Foot'), gw.clone().multiply(qFoot));
    suit.lower(s > 0 ? 1 : 0, h, knee, ankle, sh, elbow, hand);
  }
}
