// Begroeiing vlak langs de weg: plukjes gras, bloemen, blad en graan, rond de fietser gelegd.
import * as T from 'three';
// Four small buffers are reused as the rider moves. Seed by strip, never by frame.
function random(seed) {
  let a = seed | 0;
  return () => {
    a = (Math.imul(a, 1664525) + 1013904223) | 0;
    return (a >>> 0) / 4294967296;
  };
}
/** Model van een plukje gras, bloemen, blad of graan. */
function tuft(kind) {
  const pos = [],
    rgb = [],
    nr = [],
    rand = random(3291 + kind.length),
    tau = Math.PI * 2;
  const point = ([x, y, z], c, f) => {
    pos.push(x, y, z);
    rgb.push(c.r * f, c.g * f, c.b * f);
    nr.push(0, 1, 0);
  };
  const tri = (a, b, c, t, shade = 1) => {
    point(a, t, 0.69 * shade);
    point(b, t, 0.8 * shade);
    point(c, t, 1.19 * shade);
  };
  const paint = palette => new T.Color(palette[Math.floor(rand() * palette.length)]);
  function strip(a, b, w, end, angle, t) {
    const u = Math.cos(angle),
      v = Math.sin(angle);
    const edge = (p, s) => [p[0] + u * s, p[1], p[2] + v * s];
    tri(edge(a, -w), edge(a, w), edge(b, end), t);
    if (end) tri(edge(a, -w), edge(b, end), edge(b, -end), t);
  }
  if (kind === 'grain') {
    // A metre-square piece of a row. Each stem has a leaf, a bent tip and a two-sided ear.
    for (let i = 0; i < 27; i++) {
      const x = ((i % 5) + 0.14 + rand() * 0.66) / 5 - 0.5,
        z = rand() - 0.5,
        h = 0.82 + rand() * 0.31;
      const t = paint([0xc19846, 0xd7b760, 0xdec677, 0xe3bd5a]),
        a = rand() * tau;
      const head = [x + 0.03, h * 0.84, z + 0.02],
        tip = [x + 0.09, h, z + 0.035];
      strip([x, -0.06, z], head, 0.008, 0.005, a, t);
      strip([x, 0.36, z], [x + 0.14 * Math.cos(a), 0.69, z + 0.18 * Math.sin(a)], 0.023, 0, a + 1.5, t);
      for (const az of [a, a + 1.57]) {
        strip(head, tip, 0.019, 0.011, az, t);
        strip(tip, [tip[0] + 0.022, h + 0.068, tip[2]], 0.012, 0, az, t);
      }
    }
  } else if (kind === 'litter') {
    for (let i = 0; i < 16; i++) {
      const x = rand() * 1.08 - 0.54,
        z = rand() - 0.5,
        a = rand() * tau,
        r = 0.04 + rand() * 0.066;
      const t = paint([0x835126, 0xb28c48, 0x605129, 0x735337, 0x877033]);
      const pt = (d, b) => [
        x + r * d * Math.cos(a) + r * b * Math.sin(a),
        0.023 + rand() * 0.016,
        z + r * d * Math.sin(a) - r * b * Math.cos(a),
      ];
      const left = pt(0, -0.52),
        right = pt(0, 0.52),
        top = pt(0.96, 0),
        bottom = pt(-0.89, 0);
      tri(bottom, left, top, t);
      tri(top, right, bottom, t, 0.8);
    }
    for (let i = 0; i < 18; i++) {
      const x = rand() * 0.68 - 0.34,
        z = rand() * 0.42 - 0.21,
        h = 0.03 + rand() * 0.07,
        r = 0.09 + rand() * 0.15;
      const c = paint([0x5d7129, 0x667432, 0x414f1d, 0x43532a]);
      for (let j = 0; j < 5; j++) {
        const at = k => [x + Math.cos((k * tau) / 5) * r, -0.025, z + Math.sin((k * tau) / 5) * r * 0.69];
        tri(at(j), at(j + 1), [x, h, z], c);
      }
    }
    const bark = new T.Color(0x563a24);
    strip([-0.38, 0.05, -0.2], [0.07, 0.07, 0.17], 0.026, 0.018, 2, bark);
    strip([0.07, 0.07, 0.17], [0.53, 0.028, 0.22], 0.018, 0.009, 1.57, bark);
    strip([0.07, 0.07, 0.17], [0.22, 0.04, 0.42], 0.014, 0.005, 3, bark);
  } else {
    for (let i = 0; i < (kind === 'flowers' ? 9 : 24); i++) {
      const a = rand() * tau,
        x = (rand() - 0.5) * 0.49,
        z = (rand() - 0.5) * 0.49;
      const h = 0.12 + rand() * 0.25,
        l = 0.08 + rand() * 0.17;
      const dx = l * Math.cos(a),
        dz = l * Math.sin(a);
      const c = paint([0x6a812e, 0x9b9d45, 0x839d39, 0x56752a, 0x9c9b4f]);
      const mid = [x + dx * 0.28, h * 0.67, z + dz * 0.28],
        top = [x + dx, h, z + dz];
      strip([x, -0.04, z], mid, 0.015, 0.01, a + 1.57, c);
      strip(mid, top, 0.01, 0, a + 1.57, c);
      if (kind === 'flowers') {
        const t = paint([0xfffaf0, 0xffdb51, 0xe4ddff, 0xfff9cd]);
        for (let j = 0; j < 5; j++) {
          const theta = (j * tau) / 5;
          strip(
            top,
            [top[0] + Math.cos(theta) * 0.04, h + 0.016, top[2] + Math.sin(theta) * 0.04],
            0.006,
            0.016,
            theta + 1.57,
            t
          );
        }
      }
    }
  }
  const geo = new T.BufferGeometry();
  for (const [key, data] of Object.entries({ position: pos, color: rgb, normal: nr }))
    geo.setAttribute(key, new T.Float32BufferAttribute(data, 3));
  return geo;
}
const axis = new T.Vector3(0, 1, 0),
  slope = new T.Vector3(),
  rot = new T.Quaternion(),
  tmp = new T.Object3D();
/** Begroeiing vlak langs de weg: gras, bloemen, blad en graan. */
export function roadside(scene, windify, plantLit) {
  const parts = {};
  for (const [key, limit] of Object.entries({ grass: 2050, flowers: 225, litter: 450, grain: 270 })) {
    let m = new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide });
    // Alle normalen wijzen omhoog. Zonder plantLit draait three.js ze bij de achterkant van een dubbelzijdig blad om:
    // bladeren en mos die je van boven op hun achterkant ziet, werden dan zwarte vlekken in de berm.
    m = key === 'litter' ? plantLit(m) : plantLit(windify(m, 0.047));
    const mesh = new T.InstancedMesh(tuft(key), m, limit);
    mesh.name = 'Verge_' + key;
    mesh.count = 0;
    mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    scene.add(mesh);
    parts[key] = mesh;
  }
  function put(kind, x, y, z, yaw, w, h, c, nx = 0, nz = 0) {
    const mesh = parts[kind],
      i = mesh.count;
    if (i >= mesh.instanceMatrix.count) return;
    tmp.position.set(x, y, z);
    tmp.scale.set(w, h, w);
    slope.set(nx, Math.sqrt(Math.max(0.01, 1 - nx * nx - nz * nz)), nz).normalize();
    tmp.quaternion.setFromUnitVectors(axis, slope).multiply(rot.setFromAxisAngle(axis, yaw));
    tmp.updateMatrix();
    mesh.setMatrixAt(i, tmp.matrix);
    mesh.setColorAt(i, c);
    mesh.count++;
  }
  const tint = new T.Color();
  function update(d, w, season, quality, posAt, widthAt, heightAt, onRoad, tiles, onSideRoad) {
    for (const mesh of Object.values(parts)) mesh.count = 0;
    const winter = season === 'winter',
      autumn = season === 'herfst',
      spring = season === 'lente';
    const f = quality.grass > 0 ? Math.min(1, 0.32 + quality.grass * 0.8) : 0;
    if (!f) return;
    const center = posAt(d),
      strip = Math.floor(d / 12);
    for (let j = strip - 1; j < strip + 6; j++) {
      const rnd = random(Math.imul(j, 719333) ^ 13173);
      for (let i = 0; i < Math.floor(275 * f); i++) {
        const dd = j * 12 + rnd() * 12,
          side = rnd() < 0.5 ? -1 : 1,
          edge = rnd(),
          r = rnd(),
          yaw = rnd() * 6.28;
        if (dd < 0 || dd >= w.length || w.road.urban?.[Math.floor(dd / 20)]) continue;
        const p = posAt(dd),
          width = widthAt(w, dd) / 2;
        const gap = 0.68 + edge ** 2 * 5.9;
        const x = p.x + side * (width + gap) * Math.cos(p.h),
          z = p.z + side * (width + gap) * Math.sin(p.h);
        const h = heightAt(x, z);
        if (!h?.green || onRoad(x, z, 0.51) || onSideRoad(x, z, 0.3)) continue;
        const patch = 0.54 + 0.25 * Math.sin(x * 1.6 + z * 0.51) + 0.21 * Math.sin(z * 1.8 - x * 0.79);
        if (h.wood && r < 0.61 && gap > 1.17) {
          tint.setRGB(autumn ? 1.26 : 0.88, winter ? 0.73 : 0.97, 0.86);
          put('litter', x, h.y, z, yaw, 0.58 + 0.7 * edge, 0.88, tint, h.nx, h.nz);
        } else if (!winter || r < 0.23) {
          const flower = !h.wood && !winter && patch > 0.57 && r < (spring ? 0.37 : autumn ? 0.045 : 0.19);
          tint.setRGB(autumn || winter ? 1.45 : 0.8 + 0.47 * patch, winter ? 0.81 : 1, 0.82 + 0.3 * r);
          if (flower) tint.setRGB(1, 1, 1);
          if (quality.modern) continue; // het nieuwe beeld heeft eigen dicht gras (gras.js) en bloemen (berm.js)
          const base = gap < 1 && Math.abs(h.y - p.y) < 0.45 ? Math.max(h.y, p.y) : h.y;
          put(
            flower ? 'flowers' : 'grass',
            x,
            base - 0.01,
            z,
            yaw,
            0.76 + patch * 0.82,
            (0.41 + 0.84 * patch) * (gap < 1 ? 0.61 : 1),
            tint,
            h.nx,
            h.nz
          );
        }
      }
    }
    if (!winter) {
      const plots = [];
      for (const t of tiles.values())
        for (const p of t.group?.userData.grains || []) {
          const dist = (center.x - p[0]) ** 2 + (center.z - p[2]) ** 2;
          if (dist < 34 ** 2) plots.push({ p, dist });
        }
      plots.sort((a, b) => a.dist - b.dist);
      for (const {
        p: [x, y, z, s, a, nx = 0, nz = 0],
      } of plots.slice(0, Math.ceil(24 * f))) {
        const rnd = random(Math.round(x * 391 + z * 791));
        for (let i = 0; i < 11; i++) {
          const dx = ((i % 4) - 1.5) * 1.13 + rnd() * 0.27,
            dz = (Math.floor(i / 4) - 1) * 1.44 + rnd() * 0.38;
          const u = dx * Math.cos(a) + dz * Math.sin(a),
            v = dz * Math.cos(a) - dx * Math.sin(a);
          if (onSideRoad(x + u, z + v, 0.4)) continue;
          const base = y - (nx * u + nz * v) / Math.sqrt(Math.max(0.1, 1 - nx * nx - nz * nz));
          tint.setRGB(spring ? 0.47 : 1, 0.88 + rnd() * 0.26, spring ? 0.44 : 1);
          put(
            'grain',
            x + u,
            base,
            z + v,
            a,
            0.95,
            (spring ? 0.51 : autumn ? 0.49 : 1) * s * (0.95 + 0.19 * rnd()),
            tint,
            nx,
            nz
          );
        }
      }
    }
    for (const mesh of Object.values(parts)) {
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    }
  }
  return { update, stats: () => Object.fromEntries(Object.entries(parts).map(([k, v]) => [k, v.count])) };
}
