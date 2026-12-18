import { ripples } from './ripples.js';
import { projection, weight, lakeTexture } from './reflection.js';
// Three.js r187. Shared meshes, PBR maps and camera, native TSL shading for WebGPU.
import { WebGPURenderer, MeshBasicNodeMaterial, BackSide, DoubleSide, Color, Vector3 } from 'three/webgpu';
import {
  reflect,
  atan,
  asin,
  transformNormalToView,
  attribute,
  positionWorld as P,
  positionGeometry as local,
  positionLocal,
  materialColor,
  uv,
  uniform,
  texture,
  vec2,
  vec3,
  vec4,
  mix,
  clamp,
  smoothstep,
  sin,
  cos,
  abs,
  fract,
  cameraPosition,
  normalWorld,
  vertexColor,
} from 'three/tsl';
export let active = false;
const t = uniform(0),
  evening = uniform(0),
  solar = uniform(new Vector3(0, 1, 0));
const shore = uniform(0);
export function syncReflection() {
  shore.value = weight.value;
}
export function tick(time, dir, low) {
  t.value = time * 0.001;
  solar.value.copy(dir);
  evening.value = low;
}
export async function create(canvas) {
  const renderer = new WebGPURenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  await renderer.init();
  if (!renderer.backend.isWebGPUBackend) {
    renderer.dispose();
    throw Error('Geen geschikte WebGPU-adapter');
  }
  renderer.info.autoReset = false;
  active = true;
  return renderer;
}
export function sky() {
  const m = new MeshBasicNodeMaterial({ side: BackSide, depthWrite: false, fog: false });
  const u = (m.uniforms = {
    top: uniform(new Color()),
    mid: uniform(new Color()),
    hor: uniform(new Color()),
    sunPosition: solar,
  });
  const v = local.normalize(),
    h = v.y,
    sun = v.dot(solar).max(0);
  const c = mix(mix(u.hor, u.mid, smoothstep(0, 0.14, h)), u.top, smoothstep(0.13, 0.64, h));
  m.colorNode = c.add(vec3(1, 0.74, 0.43).mul(sun.pow(600).mul(2.4).add(sun.pow(14).mul(0.31))));
  return m;
}
export function water(panorama) {
  const m = new MeshBasicNodeMaterial({ side: DoubleSide });
  const q = P.xz,
    view = cameraPosition.sub(P).normalize();
  // Houd de afstanden en windsnelheden gelijk aan het WebGL-pad in lario.js.
  const field = ripples(), dist = cameraPosition.sub(P).length();
  const wind = texture(field, q.div(891).add(vec2(-0.002, 0.001).mul(t))).b;
  const slopeAt = (p, width, x, y) =>
    texture(field, p.div(width).add(vec2(x, y).mul(t))).rg.mul(2).sub(1);
  const turned = vec2(q.x.mul(0.8).sub(q.y.mul(0.6)), q.x.mul(0.6).add(q.y.mul(0.8)));
  const a = slopeAt(turned, 7.3, -0.051, 0.017);
  const b = slopeAt(q, 28.7, 0.009, -0.024);
  const c = slopeAt(q, 173, -0.006, -0.002);
  const near = smoothstep(25, 180, dist).oneMinus();
  const mid = smoothstep(100, 650, dist).oneMinus();
  const far = smoothstep(480, 3200, dist).oneMinus();
  const fine = vec2(a.x.mul(0.8).add(a.y.mul(0.6)), a.y.mul(0.8).sub(a.x.mul(0.6)));
  const slope = fine.mul(near).mul(0.079).add(b.mul(mid).mul(0.061))
    .add(c.mul(far).mul(0.028)).mul(wind.mul(0.84).add(0.55));
  const n = vec3(slope.x, 1, slope.y).normalize();
  const spec = view.add(solar).normalize().dot(n).max(0).pow(180).mul(mid.mul(0.87).add(0.13));
  const glint = slope.y.mul(0.39).add(wind.sub(0.5).mul(0.034));
  const ref = reflect(view.negate(), n),
    rot = atan(solar.x, solar.z).sub(0.975);
  const st = vec2(
    fract(atan(ref.z, ref.x).add(rot).mul(-0.15915494).add(0.5)),
    asin(clamp(ref.y, 0.015, 0.99))
      .mul(0.31830988)
      .add(0.5)
  );
  const env = texture(panorama, st)
    .rgb.min(2)
    .mul(mix(vec3(0.77, 0.94, 1), vec3(1, 0.51, 0.27), evening));
  const lake = mix(vec3(0.061, 0.18, 0.22), env, smoothstep(0.03, 0.24, ref.y)).add(
    vec3(0.19, 0.084, 0.026).mul(evening)
  );
  const mirror = uniform(projection).mul(vec4(P, 1));
  const coords = mirror.xy
    .div(mirror.w.max(0.001))
    .mul(vec2(0.5, -0.5))
    .add(0.5)
    .add(n.xz.mul(vec2(0.068, -0.27)));
  const bounds = coords.min(coords.oneMinus());
  const mask = shore.mul(smoothstep(0, 0.04, bounds.x.min(bounds.y)));
  const bank = texture(lakeTexture(), coords).rgb.min(2);
  m.colorNode = mix(
    mix(vec3(0.015, 0.20, 0.22), vec3(0.012, 0.092, 0.154), smoothstep(30, 1100, dist)),
    mix(lake, bank, mask),
    view.dot(n).abs().oneMinus().pow(3).mul(0.59).add(0.2)
  )
    .add(vec3(0.42, 0.93, 1).mul(glint))
    .add(vec3(1, 0.87, 0.61).mul(spec).mul(3))
    .mul(evening.mul(-0.33).add(1));
  return m;
}
export function trunk(m, bark) {
  if (!active) return;
  const trunk = uv().y.greaterThan(0.95).and(uv().x.lessThan(0.05));
  const coords = vec2(local.x.add(local.z.mul(0.61)), local.y).mul(0.54);
  const fibre = texture(bark, coords).rgb.mul(4.8).add(0.39);
  m.colorNode = vec4(materialColor.rgb.mul(trunk.select(fibre, vec3(1))), materialColor.a);
  m.emissiveNode = vec3(0.002, 0.003, 0.001);
}
export function foliage(m) {
  m.normalNode = transformNormalToView(vec3(0.12, 0.98, 0.14)).normalize();
  m.emissiveNode = vec3(0.014, 0.019, 0.005);
}
export function wind(m, strength) {
  if (!active) return m;
  if (strength === 0.047 || strength === 0.12) {
    // All crop cards approximate foliage receiving light from above, even from the back.
    m.normalNode = transformNormalToView(vec3(0.12, 0.98, 0.14)).normalize();
    m.emissiveNode = materialColor.rgb.mul(0.15);
  } else if (m.map) m.emissiveNode = materialColor.rgb.mul(0.094);
  const phase = positionLocal.x.mul(0.62).add(positionLocal.z.mul(0.37)).add(t.mul(1.38));
  m.positionNode = positionLocal.add(
    vec3(sin(phase), 0, cos(phase.mul(0.93)).mul(0.45))
      .mul(local.y.max(0).min(8))
      .mul(strength)
  );
  return m;
}
const sample = (tex, coord) => texture(tex, coord).rgb;
const signal = q =>
  sin(q.x.add(sin(q.y.mul(0.71))))
    .mul(cos(q.y.add(cos(q.x.mul(0.52)))))
    .mul(0.5)
    .add(0.5);
export function mountains(m, rock, grass) {
  m.vertexColors = false;
  const q = P.xz.add(P.y.mul(vec2(0.19, 0.27))),
    ridge = vec2(P.x.mul(0.72).add(P.z.mul(0.65)), P.y.mul(0.64));
  const stone = sample(rock, ridge.div(260));
  const cracks = sample(rock, ridge.mul(vec2(0.004, 0.0015))).r;
  const patches = sample(grass, q.div(198)).g;
  const woods = sample(grass, q.div(48)).r;
  const slope = abs(normalWorld.y).oneMinus();
  const border = signal(q.mul(0.015))
    .mul(0.21)
    .add(signal(q.mul(0.052)).mul(0.17))
    .sub(0.19);
  const cliff = smoothstep(0.22, 0.54, slope.add(stone.r.mul(0.56)).add(cracks.mul(0.24)).add(border));
  const pine = vec3(0.039, 0.084, 0.05).mul(patches.mul(2).add(woods.mul(1.25)).add(cracks).add(0.32));
  const rockFace = vec3(0.058, 0.071, 0.085).add(stone.mul(0.48));
  const snow = smoothstep(1830, 2210, P.y.add(stone.r.sub(0.3).mul(540)).sub(slope.mul(650)));
  const base = mix(pine, rockFace, cliff.max(smoothstep(1120, 2100, P.y)));
  const height = mix(base, vec3(0.78, 0.87, 0.94), snow).mul(cracks.mul(0.97).add(0.62).add(border));
  m.colorNode = mix(height, vec3(0.082, 0.166, 0.231), smoothstep(330, 5900, P.distance(cameraPosition)).mul(0.33));
}
export function surface(m, k, shade, A, eu) {
  if (!active) return;
  let c = materialColor.rgb;
  if (k === 'terrain') {
    const q = P.xz.add(P.y.mul(vec2(0.31, -0.23)));
    const raw = vertexColor().rgb;
    m.vertexColors = false;
    const g = sample(A.grass.map, q.mul(0.35)).g;
    const rock = sample((A.rock || A.concrete).map, q.mul(0.28)).r;
    let d = g.mul(3.45).add(0.41).clamp(0.42, 1.5);
    if (eu) {
      const f = attribute('perceel', 'vec2'),
        s = sin(f.y),
        co = cos(f.y);
      const v = vec2(P.x.mul(s).add(P.z.mul(co)), P.x.mul(co).sub(P.z.mul(s))).mul(0.17);
      const wheat = sample(A.eu_stro.map, v).g.mul(2.4),
        rows = sample(A.eu_akker.map, v).g.mul(3.28);
      const pasture = sample(A.eu_grasland.map, v).g.mul(2.67);
      const crop = mix(mix(wheat, rows, smoothstep(1.25, 1.75, f.x)), pasture, smoothstep(2.2, 2.8, f.x));
      d = mix(
        d,
        crop.clamp(0.56, 1.45).mul(sin(v.x.mul(6.11)).mul(0.075).add(0.98)),
        smoothstep(0.06, 0.9, f.x).mul(0.75)
      );
    }
    const variation = signal(q.mul(0.23))
      .mul(0.21)
      .add(signal(q.mul(0.061)).mul(0.3))
      .add(0.72);
    const green = smoothstep(0.015, 0.16, raw.y.sub(raw.x.mul(0.8)));
    const tint = mix(vec3(1), vec3(0.78, 0.68, 0.87).mul(uniform(A.groundTint)), green);
    const floor = sample((A.forestfloor || A.grass).map, q.mul(0.33)).g;
    const forest = smoothstep(0.31, 0.52, raw.y).oneMinus().mul(green);
    d = mix(d, floor.mul(3.95).add(0.44).clamp(0.53, 1.47), forest);
    const close = smoothstep(8, 49, P.distance(cameraPosition)).oneMinus();
    d = d.mul(sample(A.soilDetail, P.xz.mul(0.53)).r.sub(0.5).mul(0.54).mul(close).add(1));
    const steep = smoothstep(0.56, 0.85, abs(normalWorld.y)).oneMinus();
    // water alleen op vlak terrein; 'water' op een helling wordt gras (geen blauwe ondergrond in de berm)
    const wet = smoothstep(0.08, 0.14, raw.b.sub(raw.g)),
      flatW = smoothstep(0.985, 0.996, normalWorld.y);
    const raw2 = mix(raw, vec3(0.42, 0.62, 0.27), wet.mul(flatW.oneMinus()));
    c = mix(raw2.pow(2.2).mul(tint).mul(d).mul(variation), vec3(0.82, 0.77, 0.69).mul(rock), steep.mul(0.86));
    c = mix(c, vec3(0.032, 0.118, 0.165), wet.mul(flatW));
  } else if (k === 'asfalto') {
    const a = uv(),
      albedo = c.dot(vec3(0.29, 0.57, 0.14)).clamp(0.02, 0.42);
    const track = abs(abs(a.x).sub(1.12)).mul(2.7).pow(2).negate().exp();
    const grain = sample(A.asphalt.map, P.xz.mul(0.114).add(0.72)).r;
    const edge = smoothstep(1.8, 3.8, abs(a.x));
    c = vec3(0.039, 0.042, 0.049)
      .add(vec3(0.46, 0.48, 0.5).mul(albedo))
      .mul(grain.mul(0.43).add(0.83).add(track.mul(0.065)))
      .mul(edge.mul(-0.125).add(1));
    if (A.asphalt.bump) {
      const chip = sample(A.asphalt.bump, a.mul(0.52)).r.sub(0.5);
      const patches = signal(a.mul(vec2(0.34, 0.083))).sub(0.5);
      c = c.mul(chip.mul(0.77).add(patches.mul(0.23)).add(1)).add(vec3(0.017, 0.014, 0.008).mul(edge));
    }
  } else if (k === 'b_glass') {
    const shine = signal(P.xz.mul(0.34).add(P.y.mul(0.27)));
    c = mix(
      vec3(0.02, 0.034, 0.045),
      vec3(0.14, 0.265, 0.36),
      smoothstep(0.04, 1.4, uv().y).mul(shine.mul(0.52).add(0.48))
    );
    const blinds = cos(uv().x.mul(39)).mul(0.011);
    c = c.add(blinds);
    m.emissiveNode = vec3(0.79, 0.34, 0.081)
      .mul(evening)
      .mul(smoothstep(0.58, 0.78, shine));
  } else if (k === 'b_shutter') c = c.mul(fract(uv().y.mul(14)).mul(0.65).add(0.55));
  else if (k.startsWith('b_'))
    c = c.mul(
      signal(P.xz.mul(0.64).add(P.y.mul(0.41)))
        .mul(0.21)
        .add(0.87)
    );
  if (shade?.texture && ['asfalto', 'terrain', 'pietra', 'roads', 'strisce'].includes(k)) {
    const b = shade.box;
    const occ = sample(shade.texture, P.xz.sub(vec2(b.x, b.y)).div(vec2(b.z, b.w))).r;
    c = c.mul(mix(vec3(0.115, 0.151, 0.208), vec3(1), occ));
  }
  m.colorNode = c;
}
