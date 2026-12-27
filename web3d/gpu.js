// Alle materialen voor WebGPU, geschreven in TSL (de shadertaal van three.js): weg, muren, grond, blad, gras, hemel
// en water.
// Het klassieke beeld (WebGL) heeft zijn eigen versie in world3d.js en luci.js. Verander je hier iets, kijk dan ook
// daar.
import { projection, weight, peil, lakeTexture } from './reflection.js';
import { fx } from './effecten.js';
// Three.js r187. Shared meshes, PBR maps and camera, native TSL shading for WebGPU.
import {
  WebGPURenderer,
  MeshBasicNodeMaterial,
  BackSide,
  CanvasTexture,
  DoubleSide,
  Color,
  LinearFilter,
  RepeatWrapping,
  Vector3,
} from 'three/webgpu';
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
  float,
  vec2,
  vec3,
  vec4,
  mix,
  clamp,
  smoothstep,
  sin,
  cos,
  abs,
  max,
  floor,
  fract,
  cameraPosition,
  cameraViewMatrix,
  dFdx,
  dFdy,
  normalWorld,
  normalLocal,
  normalViewGeometry,
  vertexColor,
  luminance,
} from 'three/tsl';
export let active = false;
// 'Nieuw beeld' (13.0): bolle belichting en doorschijnend blad, dicht gras, rustiger terrein. Zie beeld.js.
export let modern = false;
export function setModern(on) {
  modern = on;
}
/**
 * Geeft een materiaal een eigen naam voor three.js. Nodig zodra er iets vast in zit dat per materiaal verschilt: een foto,
 * een maat of een ander recept. three.js deelt shaders tussen gewone materialen die er van buiten hetzelfde uitzien en
 * kijkt niet naar zulke eigen onderdelen. Zonder naam krijgt alles de foto van het materiaal dat het eerst getekend werd:
 * tot en met 15.16 stonden er daardoor in Limburg beige bomen in de verte en lag op elk stuk horizon dezelfde luchtfoto.
 */
export function eigenShader(m, naam) {
  const vorig = m.customProgramCacheKey();
  m.customProgramCacheKey = () => vorig + '|' + naam;
  return m;
}
const sunLight = uniform(new Color(1, 0.9, 0.7)); // kleur × sterkte van de zon, voor licht dat door blad schijnt
export function setSunLight(color, strength) {
  sunLight.value.copy(color).multiplyScalar(strength);
}
// --- karakter van het gebied (15.14, karakter.js). Hoogtes in meters van de wereld, dus ten opzichte van de start.
const NOOIT = 1e6,
  sneeuwY = uniform(NOOIT), // hier ligt de helft onder de sneeuw
  boomSneeuw = uniform(0), // blijft er sneeuw op de takken liggen? alleen in de winter
  kaalY = uniform(NOOIT), // hier neemt rots en puin het over van gras
  rots = uniform(new Color(0.79, 0.75, 0.69)),
  aarde = uniform(new Color(0.26, 0.17, 0.09)),
  wegTint = uniform(new Color(1, 1, 1)),
  wegOud = uniform(0.4); // 0 = pas gelegd, 1 = vol scheuren en lappen
export function setKarakter(k) {
  sneeuwY.value = Number.isFinite(k.sneeuwY) ? k.sneeuwY : NOOIT;
  boomSneeuw.value = k.winter ? 1 : 0.12;
  kaalY.value = k.kaalY ?? NOOIT;
  rots.value.set('#' + k.rots);
  aarde.value.set('#' + k.aarde);
  wegTint.value.set('#' + k.weg.tint);
  wegOud.value = k.weg.oud;
}
const vlekjes = () =>
  ruis(P.xz.mul(0.017))
    .sub(0.5)
    .mul(190)
    .add(ruis(P.xz.mul(0.11)).sub(0.5).mul(70))
    .add(ruis(P.xz.mul(0.9)).sub(0.5).mul(26));
/** Hoeveel sneeuw ligt hier (0 tot 1)? Op steile wanden blijft hij niet liggen, en de rand is een lappendeken. */
const sneeuwdek = (omhoog, van = 0.42, tot = 0.72) =>
  smoothstep(-70, 80, P.y.sub(sneeuwY).add(vlekjes())).mul(smoothstep(van, tot, omhoog));
// vers wit met blauwige kuilen, korrelig van dichtbij
const sneeuwKleur = () =>
  vec3(0.66, 0.71, 0.79)
    .mul(ruis(P.xz.mul(0.42)).mul(0.13).add(0.9))
    .mul(ruis(P.xz.mul(7.3)).mul(0.06).add(0.97));
const besneeuwd = (c, deel) => mix(c, sneeuwKleur(), deel);
// Hoeveel zonlicht komt er van achteren door een blad? Alleen als je naar de zon toe kijkt.
const through = () => {
  const look = P.sub(cameraPosition).normalize();
  return look.dot(solar).max(0).pow(2.2).mul(0.75).add(0.13);
};
// 'Late middag' (docs/STIJL.md, stap 3): elke kroon krijgt een gouden zonkant en een koele, donkere schaduwkant, als een
// geschilderde bol. Per plek verschilt de tint een beetje, zodat buurbomen niet dezelfde kleur hebben.
const goud = uniform(0);
export function setGoud(v) {
  goud.value = v;
}
/** Bladkleur met een warme zonkant en een koele schaduwkant, per plek iets anders. */
const geschilderd = (leaf, n) => {
  const lit = n.dot(cameraViewMatrix.mul(vec4(solar, 0)).xyz),
    zon = smoothstep(-0.3, 0.72, lit),
    eigen = signal(P.xz.mul(0.13));
  // Sinds 15.9 veel rustiger: de zonkant was bijna geel en de schaduwkant bijna zwart, en dan zie je verf in plaats van blad.
  const verf = mix(vec3(0.74, 0.82, 0.86), vec3(1.13, 1.2, 0.82), zon).mul(
    mix(vec3(0.9, 0.98, 0.95), vec3(1.04, 1.0, 0.9), eigen)
  );
  // grijsgroen blad (olijf) en bloesem nemen minder goud aan, anders lijkt het herfst
  const grijs = smoothstep(0.26, 0.5, leaf.b.div(leaf.g.max(0.01)));
  return leaf.mul(mix(vec3(1), verf, goud.mul(grijs.mul(-0.6).add(1))));
};
// Boomkroon en struik: normalen van de kroon als bol (gezet in woodland.js), deels omhoog gericht.
const opTakken = () =>
  smoothstep(-20, 150, P.y.sub(sneeuwY))
    .mul(smoothstep(-0.3, 0.55, normalLocal.y.add(signal(P.xz.mul(1.9)).sub(0.5).mul(0.7))))
    .mul(boomSneeuw)
    .mul(0.82);
/** Materiaal voor blad dichtbij. Zon schijnt er een beetje doorheen. */
export function leaves(m) {
  const n = mix(normalViewGeometry, transformNormalToView(vec3(0, 1, 0)), 0.22).normalize();
  m.normalNode = n;
  const leaf = besneeuwd(geschilderd(materialColor.rgb, n), opTakken());
  m.colorNode = vec4(leaf, materialColor.a);
  m.emissiveNode = leaf
    .mul(vec3(0.95, 1.0, 0.36))
    .mul(sunLight)
    .mul(through())
    .mul(0.3)
    .add(leaf.mul(vec3(0.075, 0.105, 0.075)));
  return m;
}
// --- bomen uit bomen.js: blad, verre bomen en stam. Wind werkt op wereldmaat, hoger in de boom sterker.
const swayTree = (h, flutter) => {
  const lift = local.y.div(h).max(0),
    phase = P.x.mul(0.21).add(P.z.mul(0.17)).add(t.mul(1.15)),
    quick = local.x.mul(2.3).add(local.z.mul(1.9)).add(local.y.mul(1.7)).add(t.mul(3.1));
  return vec3(sin(phase), 0, cos(phase.mul(0.83)))
    .mul(lift.mul(lift).mul(h * 0.0065))
    .add(vec3(sin(quick), cos(quick.mul(1.3)), sin(quick.mul(0.8))).mul(flutter));
};
// Zonnevlekken: gaten in de schaduw, gemeten op het vlak loodrecht op de zon. Daardoor valt het licht door alle
// bladlagen heen op dezelfde plek op de weg, zoals door een echte kroon. Tot en met 15.0 kwam het patroon uit een paar
// golven, met ronde gaten van 2 tot 3 m. Nu is het een getekend bladerdak: veel vlekjes van 5 tot 30 cm in groepen, met
// bladpunten erdoorheen, en hier en daar een grotere opening.
let bladerdak = null;
/** Plaat met gaten waar het zonlicht door het bladerdak valt. */
function dakplaat() {
  if (bladerdak) return bladerdak;
  const n = 1024, // 9 x 9 m, dus 9 mm per pixel
    c = document.createElement('canvas');
  c.width = c.height = n;
  const x = c.getContext('2d', { willReadFrequently: true });
  let a = 20151;
  const r = () => (a = (a * 48271) % 2147483647) / 2147483647,
    m = n / 9;
  x.fillStyle = '#fff';
  x.fillRect(0, 0, n, n);
  // over de rand heen tekenen, zodat de plaat naadloos doorloopt
  const vorm = (px, py, rx, ry, h, kleur, punt) => {
    x.fillStyle = kleur;
    for (const ox of [-n, 0, n])
      for (const oy of [-n, 0, n]) {
        const X = px + ox,
          Y = py + oy;
        if (X < -90 || Y < -90 || X > n + 90 || Y > n + 90) continue;
        x.save();
        x.translate(X, Y);
        x.rotate(h);
        x.beginPath();
        if (punt) {
          x.moveTo(-rx, 0);
          x.quadraticCurveTo(0, -ry * 1.5, rx, 0);
          x.quadraticCurveTo(0, ry * 1.5, -rx, 0);
        } else x.ellipse(0, 0, rx, ry, 0, 0, 7);
        x.fill();
        x.restore();
      }
  };
  for (let g = 0; g < 70; g++) {
    const gx = r() * n,
      gy = r() * n,
      ruim = (0.35 + r() * 0.75) * m;
    for (let k = 0; k < 24; k++) {
      const h = r() * 6.283,
        d = Math.sqrt(r()) * ruim,
        s = (0.03 + r() ** 2.2 * 0.14) * m;
      vorm(gx + Math.cos(h) * d, gy + Math.sin(h) * d, s * (1 + r() * 0.7), s, r() * 3.14, '#000');
    }
  }
  for (let k = 0; k < 1500; k++) vorm(r() * n, r() * n, (0.05 + r() * 0.07) * m, 0.022 * m, r() * 3.14, '#fff', true);
  bladerdak = new CanvasTexture(c);
  bladerdak.wrapS = bladerdak.wrapT = RepeatWrapping;
  bladerdak.generateMipmaps = false;
  bladerdak.minFilter = bladerdak.magFilter = LinearFilter;
  return bladerdak;
}
const bos = uniform(0); // 0 = open land, 1 = midden in het bos
export function setBos(v) {
  bos.value = v;
}
/** Hoeveel zon komt er op dit punt door de bomen? */
const sunFlecks = () => {
  const e1 = solar.cross(vec3(0.0, 1.0, 0.001)).normalize(),
    e2 = solar.cross(e1).normalize(),
    // Elke 11 m langs de zonnestraal een ander stuk van de plaat. Tot en met 15.8 lieten alle bomen het licht op dezelfde plek
    // door: tien bomen achter elkaar gaven dan net zoveel zon op de weg als één boom.
    laag = floor(P.dot(solar).div(11)),
    q = vec2(P.dot(e1).add(laag.mul(3.71)), P.dot(e2).add(laag.mul(5.13)));
  // tweede keer gedraaid en groter: de herhaling van 9 m valt dan niet op, en er ontstaan dichte en open stukken
  const een = texture(dakplaat(), q.div(9)).r,
    twee = texture(dakplaat(), vec2(q.x.mul(0.8).add(q.y.mul(0.6)), q.y.mul(0.8).sub(q.x.mul(0.6))).div(15.7)).r;
  // In het bos vallen steeds meer openingen weg (setBos)
  const dicht = ruis(q.mul(0.9)).lessThan(bos.mul(0.85));
  return een.min(twee).greaterThan(0.5).or(dicht);
};
export function crown(m, h, bare) {
  leaves(m);
  if (!bare) m.maskShadowNode = sunFlecks();
  m.positionNode = positionLocal.add(swayTree(h, 0.012));
  return eigenShader(m, `kroon ${h} ${!!bare}`);
}
/** Materiaal voor bomen in de verte, die uit een foto bestaan. */
export function crownFar(m, photo) {
  const s = texture(photo, uv()),
    n = mix(normalViewGeometry, transformNormalToView(vec3(0, 1, 0)), 0.3).normalize(),
    leaf = besneeuwd(geschilderd(s.rgb.div(s.a.max(0.04)), n), opTakken());
  // Van ver is de foto van de boom verkleind tot een paar beeldpunten en wordt hij doorschijnend; zonder deze ophoging
  // verdwijnen bomen voorbij een kilometer.
  const ver = cameraPosition.distance(P).sub(250).div(900).clamp(0, 1.6);
  m.colorNode = vec4(leaf, s.a.mul(ver.add(1)).min(1));
  m.normalNode = n;
  m.emissiveNode = leaf
    .mul(vec3(0.95, 1.0, 0.6))
    .mul(sunLight)
    .mul(through())
    .mul(0.3)
    .add(leaf.mul(vec3(0.075, 0.105, 0.075)));
  return eigenShader(m, 'verre boom ' + photo.uuid);
}
export function bark(m, h) {
  m.positionNode = positionLocal.add(swayTree(h, 0));
  m.emissiveNode = materialColor.rgb.mul(0.05);
  return eigenShader(m, 'stam ' + h);
}
/** Materiaal voor losse grassprieten, met wind. */
export function grassBlades(m) {
  const blade = attribute('blade', 'vec2'),
    h = blade.x;
  const gust = signal(P.xz.mul(0.06).add(vec2(t.mul(0.5), t.mul(0.22))));
  const phase = P.x.mul(0.9).add(P.z.mul(0.7)).add(t.mul(2.1));
  m.positionNode = positionLocal.add(
    vec3(sin(phase).mul(0.05).add(gust.mul(0.16)), 0, cos(phase.mul(0.8)).mul(0.045)).mul(h.mul(h))
  );
  m.normalNode = transformNormalToView(vec3(0.05, 1, 0.05)).normalize();
  // instantiekleur = grondkleur. Voet donker (schaduw tussen de sprieten), top lichter en geler.
  const tone = mix(vec3(0.75, 0.78, 0.8), vec3(2.5, 2.3, 1.35), h.pow(0.8)).mul(blade.y.mul(0.5).add(0.75));
  m.colorNode = vec4(tone.mul(vec3(0.62, 0.63, 0.74)), 1);
  m.emissiveNode = vec3(0.12, 0.165, 0.03).mul(sunLight).mul(through()).mul(h.mul(h)).mul(0.34);
  return eigenShader(m, 'gras');
}
const t = uniform(0),
  donker = uniform(0), // 0 = dag, 1 = lampen aan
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
// de kleuren van de hemel, ook voor alles wat hem weerspiegelt
const hemel = { top: uniform(new Color()), mid: uniform(new Color()), hor: uniform(new Color()) };
const hemelkleur = h => mix(mix(hemel.hor, hemel.mid, smoothstep(0, 0.14, h)), hemel.top, smoothstep(0.13, 0.64, h));
/** Hemel als verloop met zon en wolken. */
export function sky() {
  const m = new MeshBasicNodeMaterial({ side: BackSide, depthWrite: false, fog: false });
  m.uniforms = {
    ...hemel,
    sunPosition: solar,
  };
  const v = local.normalize(),
    h = v.y,
    sun = v.dot(solar).max(0);
  const c = hemelkleur(h);
  m.colorNode = c.add(vec3(1, 0.74, 0.43).mul(sun.pow(600).mul(2.4).add(sun.pow(14).mul(0.31))));
  return m;
}
// Kanalen, plassen en vijvers. Sinds 15.8 spiegelen oever, bomen en huizen erin (reflection.js). De golfjes zijn negen
// golven in steeds een andere richting; wat kleiner is dan een beeldpunt valt weg, anders flikkert het of zie je een
// ruitjespatroon. Naar beneden kijk je in donker water, naar de overkant zie je een spiegel (Fresnel).
export function pond(m) {
  const q = P.xz,
    dx = dFdx(q),
    dy = dFdy(q),
    ver = cameraPosition.distance(P),
    wind_ = smoothstep(0.25, 0.8, signal(q.mul(0.045).add(vec2(t.mul(0.05), 0))))
      .mul(0.75)
      .add(0.3); // vlagen
  let s = vec2(0),
    amp = 0.075,
    f = 1.1,
    hoek = 0.4;
  for (let i = 0; i < 9; i++) {
    const d = vec2(Math.cos(hoek), Math.sin(hoek)),
      grof = abs(d.dot(dx))
        .add(abs(d.dot(dy)))
        .mul(f);
    s = s.add(
      d
        .mul(
          cos(
            d
              .dot(q)
              .mul(f)
              .add(t.mul(Math.sqrt(f) * 1.5))
              .add(hoek)
          )
        )
        .mul(smoothstep(2, 0.7, grof))
        .mul(amp)
    );
    amp *= 0.86;
    f *= 1.55;
    hoek += 2.4;
  }
  s = s.mul(wind_).toVar();
  const n = vec3(s.x.negate(), 1, s.y.negate()).normalize(),
    view = cameraPosition.sub(P).normalize(),
    ref = reflect(view.negate(), n),
    vlak = vec3(s.x.mul(-0.4), 1, s.y.mul(-0.4)).normalize(),
    fresnel = view.dot(vlak).max(0.06).oneMinus().pow(5).mul(0.98).add(0.02);
  const lucht = hemelkleur(ref.y.abs()),
    diep = mix(vec3(0.02, 0.034, 0.026), vec3(0.045, 0.058, 0.034), signal(q.mul(0.11))).mul(
      sunLight.mul(0.5).add(0.45)
    );
  const spiegel = uniform(projection).mul(vec4(P, 1)),
    plek = spiegel.xy
      .div(spiegel.w.max(0.001))
      .mul(vec2(0.5, -0.5))
      .add(0.5)
      .add(vec2(n.x, abs(n.z).negate()).mul(float(0.32).div(ver.mul(0.03).add(1)))),
    rand = plek.min(plek.oneMinus()),
    hoogte = uniform(0).onRenderUpdate(() => peil.value),
    kracht = uniform(0).onRenderUpdate(() => (weight.value > 0 ? 1 : 0)),
    hier = kracht
      .mul(fx.spiegel)
      .mul(smoothstep(0, 0.04, rand.x.min(rand.y)))
      .mul(smoothstep(0.6, 0.3, abs(P.y.sub(hoogte))));
  // golfjes kantelen naar je toe en vangen dan de lucht hoger op: daarom nooit een volmaakte spiegel
  const beeld = mix(lucht, texture(lakeTexture(), plek).rgb.min(3), hier.mul(0.78));
  m.colorNode = mix(diep, beeld, fresnel).add(sunLight.mul(ref.dot(solar).max(0).pow(520)).mul(2.2));
  return eigenShader(m, 'water');
}
/** Water van het Comomeer met WebGPU: golven en weerspiegeling. */
export function water(panorama) {
  const m = new MeshBasicNodeMaterial({ side: DoubleSide });
  const q = P.xz,
    view = cameraPosition.sub(P).normalize();
  const waves = sin(q.x.mul(2.4).add(q.y.mul(1.7)).add(t))
    .mul(0.34)
    .add(sin(q.y.mul(5.1).sub(q.x.mul(1.4)).sub(t.mul(1.9))).mul(0.32))
    .add(cos(q.y.mul(1.4).add(t.mul(0.8))).mul(0.34));
  const n = vec3(waves.mul(0.085), 1, sin(q.y.mul(3.2).add(t).add(waves)).mul(0.08)).normalize();
  const spec = view.add(solar).normalize().dot(n).max(0).pow(180);
  const glint = waves.mul(0.037);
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
    vec3(0.015, 0.22, 0.21),
    mix(lake, bank, mask),
    view.dot(n).abs().oneMinus().pow(3).mul(0.59).add(0.2)
  )
    .add(vec3(0.42, 0.93, 1).mul(glint))
    .add(vec3(1, 0.87, 0.61).mul(spec).mul(3))
    .mul(evening.mul(-0.33).add(1));
  return m;
}
/** Autolak: de hemel spiegelt mee aan de randen, het asfalt onderin. */
export function lak(m) {
  if (!active || !modern) return m;
  const kijk = P.sub(cameraPosition).normalize(),
    ref = reflect(kijk, normalWorld),
    f = normalWorld.dot(kijk.negate()).max(0).oneMinus().pow(3).mul(0.8).add(0.07);
  m.emissiveNode = mix(vec3(0.05, 0.05, 0.05), hemelkleur(ref.y.max(0)), smoothstep(-0.08, 0.1, ref.y))
    .mul(f)
    .mul(fx.lak)
    .mul(1.25);
  return eigenShader(m, 'lak');
}
/** Lantaarns: het glas (kenmerk 'gloei') brandt zodra het schemert. */
export function setDonker(v) {
  donker.value = v;
}
export function lamp(m) {
  if (!active || !modern) return m;
  m.emissiveNode = attribute('gloei', 'vec3').mul(donker).mul(fx.lampen).mul(20);
  return eigenShader(m, 'lamp');
}
export function trunk(m, bark) {
  if (!active) return;
  const trunk = uv().y.greaterThan(0.95).and(uv().x.lessThan(0.05));
  const coords = vec2(local.x.add(local.z.mul(0.61)), local.y).mul(0.54);
  const fibre = texture(bark, coords).rgb.mul(4.8).add(0.39);
  m.colorNode = vec4(materialColor.rgb.mul(trunk.select(fibre, vec3(1))), materialColor.a);
  m.emissiveNode = vec3(0.002, 0.003, 0.001);
  eigenShader(m, 'schors ' + bark.uuid);
}
export function foliage(m) {
  if (modern && m.userData.crown) return leaves(m);
  m.normalNode = transformNormalToView(vec3(0.12, 0.98, 0.14)).normalize();
  m.emissiveNode = vec3(0.014, 0.019, 0.005);
  eigenShader(m, 'blad');
}
/**
 * Laat een materiaal meebewegen met de wind. `strength` bepaalt ook wat het is: gewas en gras krijgen licht van
 * boven.
 */
export function wind(m, strength) {
  if (!active) return m;
  if (strength === 0.047 || strength === 0.12) {
    // All crop cards approximate foliage receiving light from above, even from the back.
    m.normalNode = transformNormalToView(vec3(0.12, 0.98, 0.14)).normalize();
    // gloed in de eigen kleur; zonder de hoekpuntkleur werd elke bloem en halm vaal
    m.emissiveNode = (m.vertexColors ? materialColor.rgb.mul(vertexColor().rgb) : materialColor.rgb).mul(0.15);
  } else if (modern && m.userData.crown) leaves(m);
  else if (m.map) m.emissiveNode = materialColor.rgb.mul(0.094);
  const phase = positionLocal.x.mul(0.62).add(positionLocal.z.mul(0.37)).add(t.mul(1.38));
  m.positionNode = positionLocal.add(
    vec3(sin(phase), 0, cos(phase.mul(0.93)).mul(0.45))
      .mul(local.y.max(0).min(8))
      .mul(strength)
  );
  return eigenShader(m, 'wind ' + strength);
}
const sample = (tex, coord) => texture(tex, coord).rgb;
const signal = q =>
  sin(q.x.add(sin(q.y.mul(0.71))))
    .mul(cos(q.y.add(cos(q.x.mul(0.52)))))
    .mul(0.5)
    .add(0.5);
/** Materiaal voor bergen in de verte: rots op steile hellingen, bos en gras op vlakkere. */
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
  eigenShader(m, 'bergen');
}
// ruis voor het wegdek: herhaalt zich niet, ook niet na kilometers
const los = (a, b) => fract(sin(a.mul(12.9898).add(float(b).mul(78.233))).mul(43758.5453)),
  los2 = q => fract(sin(q.x.mul(12.9898).add(q.y.mul(78.233))).mul(43758.5453)),
  ruis = q => {
    const i = floor(q),
      f = fract(q),
      s = f.mul(f).mul(f.mul(-2).add(3));
    return mix(
      mix(los2(i), los2(i.add(vec2(1, 0))), s.x),
      mix(los2(i.add(vec2(0, 1))), los2(i.add(vec2(1, 1))), s.x),
      s.y
    );
  };
// Wegdek (15.5): steentjes van een centimeter (tools/asfalt.py), vlekken en olie, gepolijste rijsporen, haarscheuren op
// slechte stukken en af en toe een reparatievak. q = meters in de wereld, a = (dwars, langs) in meters of null (zijweg).
const wegdek = (A, q, a, tint) => {
  const g = vec2(q.x.mul(0.8).add(q.y.mul(0.6)), q.y.mul(0.8).sub(q.x.mul(0.6))),
    ver = smoothstep(9, 40, P.distance(cameraPosition));
  // dichtbij de steentjes zelf; verderop een grotere maat erbij, anders wordt het egaal grijs of zie je tegels
  const steen = mix(sample(A.asphalt.map, q.mul(0.5)).r, sample(A.asphalt.map, g.mul(0.137)).r, ver.mul(0.6)).mul(8.8),
    l1 = sample(A.asphalt.leven, (a || q).div(16)),
    l2 = sample(A.asphalt.leven, g.div(41).add(0.37)),
    vlek = l1.r.sub(0.5).add(l2.r.sub(0.5).mul(1.3)),
    // wegOud: van af en toe een scheur tot een weg vol lappen
    slecht = smoothstep(wegOud.mul(-0.55).add(0.72), wegOud.mul(-0.5).add(0.92), l2.b),
    scheur = l1.g.mul(slecht);
  let c = vec3(0.112, 0.109, 0.105)
    .mul(tint)
    .mul(wegTint)
    .mul(mix(float(1), steen, 0.8))
    .mul(vlek.mul(0.95).add(1).clamp(0.6, 1.4));
  if (a) {
    const lat = abs(a.x),
      spoor = lat.sub(1.05).div(0.42).pow(2).negate().exp(),
      rand = smoothstep(1.7, 3.6, lat);
    c = c.mul(spoor.mul(0.1).add(0.97)).mul(mix(vec3(1), vec3(0.93, 0.88, 0.79), rand.mul(l2.b)));
    // reparatievak: strak gezaagd, donkerder als het nieuw is; een op de zes stukken van 17 m
    const vak = floor(a.y.div(17)),
      aan = los(vak, 3.7).greaterThan(wegOud.mul(-0.34).add(0.965)).select(float(1), float(0)),
      lang = los(vak, 9.1).mul(7).add(1.6),
      breed = los(vak, 5.5).mul(1.4).add(0.9),
      kant = los(vak, 1.3).lessThan(0.5).select(float(-1), float(1)),
      dx = abs(a.x.mul(kant).sub(los(vak, 6.6).mul(0.7)).sub(breed.mul(0.5))).sub(breed.mul(0.5)),
      dy = abs(a.y.sub(vak.mul(17)).sub(los(vak, 2.1).mul(6)).sub(lang.mul(0.5))).sub(lang.mul(0.5)),
      r = max(dx, dy),
      vlak = smoothstep(0.015, -0.015, r).mul(aan),
      naad = smoothstep(0.03, 0.008, abs(r)).mul(aan);
    c = c.mul(mix(float(1), los(vak, 7.7).mul(0.3).add(0.68), vlak)).mul(naad.mul(-0.3).add(1));
    c = c.mul(scheur.mul(vlak.oneMinus()).mul(-0.62).add(1));
    // betonplaten waar de kaart beton zegt (kenmerk 'beton', zie world3d.js): lichtgrijs, met om de 5,5 m een naad en een
    // naad in het midden
    const deel = attribute('beton', 'float'),
      plaat = a.y.div(5.5),
      dwars = abs(fract(plaat).sub(0.5)).sub(0.5).abs().mul(5.5),
      voeg = smoothstep(0.045, 0.015, dwars.min(lat)),
      grijs = vec3(0.215, 0.207, 0.19)
        .mul(steen.mul(0.18).add(0.82))
        .mul(los(floor(plaat), 2.9).mul(0.2).add(0.88))
        .mul(vlek.mul(0.7).add(1).clamp(0.7, 1.3))
        .mul(spoor.mul(-0.1).add(1));
    c = mix(c, mix(grijs, vec3(0.045, 0.043, 0.04), voeg), deel);
  } else c = c.mul(scheur.mul(-0.62).add(1));
  // De weg is geveegd: nat en donker, met hier en daar een waas aangestoven sneeuw
  const wit = smoothstep(-40, 160, P.y.sub(sneeuwY).add(vlekjes().mul(0.4)));
  c = c.mul(wit.mul(-0.3).add(1));
  const waas = ruis(q.mul(1.7))
    .mul(0.5)
    .add(ruis(q.mul(9.3)).mul(0.5));
  return besneeuwd(c, wit.mul(smoothstep(0.35, 0.95, waas)).mul(0.16));
};
// Land in de verte: percelen met elk hun eigen kleur gras, en boomkruinen in het bos. perceel() staat ook in
// app3d/verteland.py: daar staan de hagen op dezelfde grenzen.
const perceel = () => {
  const a = sin(P.x.div(1900))
      .mul(0.9)
      .add(cos(P.z.div(2300)).mul(0.7)),
    c = cos(a),
    s = sin(a);
  return vec2(P.x.mul(c).add(P.z.mul(s)).div(175), P.z.mul(c).sub(P.x.mul(s)).div(240));
};
/** Tekent percelen op het verre land, elk met een eigen tint en een donkere rand. */
const velden = (c, sterkte) => {
  const l = c.dot(vec3(0.3, 0.6, 0.1)),
    open = smoothstep(0.05, 0.12, l),
    u = perceel(),
    h = los2(floor(u)),
    h2 = los2(floor(u).add(19.7)),
    f = abs(fract(u).sub(0.5)), // naar de rand van het perceel toe donkerder: sloot, greppel, haag
    rand = smoothstep(0.47, 0.497, max(f.x, f.y)),
    grof = ruis(P.xz.mul(0.021))
      .mul(0.6)
      .add(ruis(P.xz.mul(0.09)).mul(0.4)),
    kruin = ruis(P.xz.mul(0.11))
      .mul(0.65)
      .add(ruis(P.xz.mul(0.035)).mul(0.35));
  const veld = mix(vec3(0.72, 0.9, 0.72), vec3(1.38, 1.14, 0.78), h)
    .mul(h2.mul(0.35).add(0.82))
    .mul(grof.mul(0.36).add(0.82))
    .mul(rand.mul(-0.4).add(1));
  return c.mul(mix(vec3(1), mix(vec3(kruin.mul(0.95).add(0.5)), veld, open), sterkte));
};
/** Het verre land (far.glb): met luchtbeeld alleen fijne tekening erbij, zonder luchtbeeld ook percelen. */
export function verLand(m) {
  if (!active || !modern) return m;
  const kaart = m.map ? texture(m.map, uv()).rgb : null,
    bron = kaart || vertexColor().rgb;
  const vol = mix(vec3(luminance(bron)), bron, kaart ? 1.25 : 1).max(0);
  // boven de boomgrens rots en puin, daarboven sneeuw. Het wit dat ooit bij het bouwen in de kleur kwam, gaat eruit.
  const oudWit = smoothstep(0.55, 0.75, vol.r.min(vol.b)),
    // een witte plek op de luchtfoto is een foto die ontbreekt (over de grens, tot en met 15.15): dan de kleur van de kaart
    land = kaart
      ? mix(vol, vertexColor().rgb, smoothstep(0.72, 0.9, kaart.r.min(kaart.g).min(kaart.b)))
      : mix(vol, rots.mul(0.6), oudWit),
    bloot = smoothstep(-120, 330, P.y.sub(kaalY).add(vlekjes())).mul(kaart ? 0.45 : 0.85),
    op = c =>
      besneeuwd(mix(c, rots.mul(ruis(P.xz.mul(0.05)).mul(0.5).add(0.5)), bloot), sneeuwdek(normalWorld.y, 0.45, 0.8));
  m.colorNode = op(velden(land, float(kaart ? 0.5 : 0.95)));
  if (kaart) m.emissiveNode = op(velden(land, float(0.5))).mul(m.emissiveIntensity);
  m.vertexColors = false;
  return eigenShader(m, 'ver land ' + (m.map?.uuid || ''));
}
// Ramen (15.9). Twee dingen maken een raam geloofwaardig: je kijkt een kamer in die met je blik meedraait, en het glas
// spiegelt, van opzij veel meer dan van voren.
// De kamer bestaat niet echt. Per beeldpunt wordt uitgerekend waar je blik de achtermuur, zijmuur, vloer of het plafond van
// een denkbeeldige kamer raakt ('interior mapping', Joost van Dongen, 2008). De spiegeling is de lucht, met daaronder een
// verzonnen overkant van de straat.
// uv = meters vanaf linksonder in de ruit; puntkleur = maat van de ruit (buildings.py, quad), bij oude werelden onbekend.
const ruit = m => {
  const u = uv(),
    maat = vertexColor(),
    weet = maat.b.greaterThan(0.7).select(float(1), float(0)),
    breed = mix(float(1.2), maat.r.mul(8), weet).max(0.3),
    hoog = mix(float(1.5), maat.g.mul(8), weet).max(0.3),
    N = normalWorld,
    langs = vec3(N.z, 0, N.x.negate()).normalize(), // naar rechts, van buiten gezien
    kijk = P.sub(cameraPosition).normalize();
  // elk raam zijn eigen kamer, gordijnen en meubels: getrokken uit de plek van de linkeronderhoek
  const hoek = P.sub(langs.mul(u.x)).sub(vec3(0, u.y, 0)),
    zaad = floor(
      vec2(hoek.dot(langs).add(hoek.dot(N).mul(3.7)), hoek.y)
        .mul(2.2)
        .add(0.5)
    ),
    h1 = los2(zaad),
    h2 = los2(zaad.add(11.3)),
    h3 = los2(zaad.add(27.9)),
    h4 = los2(zaad.add(41.7));
  // --- kamer: 4,2 m breed, 2,6 m hoog, 3 tot 5 m diep; de vensterbank zit op 0,8 m
  const maatK = vec3(4.2, 2.6, h1.mul(2).add(3)),
    p = vec3(u.x.sub(breed.mul(0.5)).add(h2.mul(1.2).add(1.5)), u.y.add(0.55).min(2.55), 0),
    ri = vec3(kijk.dot(langs), kijk.y, kijk.dot(N).negate().max(0.02)),
    veilig = vec3(
      ri.x
        .abs()
        .max(0.001)
        .mul(ri.x.lessThan(0).select(float(-1), float(1))),
      ri.y
        .abs()
        .max(0.001)
        .mul(ri.y.lessThan(0).select(float(-1), float(1))),
      ri.z
    ),
    doel = vec3(ri.x.greaterThan(0).select(maatK.x, float(0)), ri.y.greaterThan(0).select(maatK.y, float(0)), maatK.z),
    ts = doel.sub(p).div(veilig),
    ver = ts.x.max(0).min(ts.y.max(0)).min(ts.z),
    raak = p.add(ri.mul(ver)),
    achter = ts.z.lessThanEqual(ver.add(0.001)),
    vloer = ts.y.lessThanEqual(ver.add(0.001)).and(ri.y.lessThan(0)),
    boven = ts.y.lessThanEqual(ver.add(0.001)).and(ri.y.greaterThan(0));
  const behang = mix(vec3(0.62, 0.56, 0.47), mix(vec3(0.5, 0.55, 0.52), vec3(0.6, 0.42, 0.32), h3), h2.mul(0.8)),
    // kast, deur of schilderij tegen de achtermuur
    kx = raak.x.div(maatK.x),
    kast = smoothstep(0.02, 0.0, abs(kx.sub(h3.mul(0.6).add(0.2))).sub(0.13)).mul(
      raak.y.lessThan(h4.mul(1.1).add(0.8)).select(float(1), float(0))
    ),
    lijst = abs(kx.sub(h1.mul(0.5).add(0.25)))
      .lessThan(0.09)
      .and(abs(raak.y.sub(1.65)).lessThan(0.27))
      .select(float(1), float(0)),
    muur = mix(mix(behang, vec3(0.2, 0.25, 0.3), lijst.mul(kast.oneMinus())), vec3(0.17, 0.1, 0.06), kast);
  const kamer = achter
    .select(muur, vloer.select(vec3(0.3, 0.2, 0.12), boven.select(vec3(0.7, 0.68, 0.64), behang.mul(0.72))))
    // bij het raam licht, achterin donker
    .mul(raak.z.mul(-0.62).exp().mul(0.8).add(0.2));
  // --- gordijn, vitrage of rolgordijn, vlak achter het glas
  const plooi = sin(u.x.mul(46).add(sin(u.y.mul(1.3).add(h1.mul(9)))))
      .mul(0.5)
      .add(0.5),
    dicht = h4.mul(0.16).add(0.1).mul(breed),
    kant = smoothstep(0.03, 0, u.x.sub(dicht)).max(smoothstep(0.03, 0, breed.sub(u.x).sub(dicht)).mul(weet)),
    gordijn = kant.mul(h3.lessThan(0.55).select(float(1), float(0))),
    vitrage = u.y.lessThan(hoog.mul(0.52)).and(h1.lessThan(0.26)).select(float(0.72), float(0)),
    rol = u.y
      .greaterThan(hoog.mul(h2.mul(0.45).add(0.5)))
      .and(h4.greaterThan(0.74))
      .select(float(1), float(0)),
    stof = mix(
      vec3(0.62, 0.58, 0.5),
      mix(vec3(0.42, 0.16, 0.11), vec3(0.2, 0.27, 0.33), h2),
      h1.greaterThan(0.62).select(float(1), float(0))
    ),
    doek = gordijn.max(rol),
    licht = doek.max(vitrage),
    weefsel = mix(vec3(0.72, 0.71, 0.67), stof, doek).mul(mix(plooi.mul(0.45).add(0.55), float(0.9), rol));
  // --- spiegeling; elke ruit staat een fractie scheef en oud glas golft
  const scheef = langs
      .mul(
        h1
          .sub(0.5)
          .mul(0.05)
          .add(ruis(u.mul(2.3).add(zaad)).sub(0.5).mul(0.012))
      )
      .add(
        vec3(
          0,
          h2
            .sub(0.5)
            .mul(0.035)
            .add(ruis(u.mul(1.7).add(zaad.yx)).sub(0.5).mul(0.01)),
          0
        )
      ),
    n = N.add(scheef).normalize(),
    ref = reflect(kijk, n),
    schuin = kijk.dot(n).negate().clamp(0, 1),
    F = schuin.oneMinus().pow(4).mul(0.74).add(0.25),
    // waar raakt de weerspiegelde blik de overkant, 16 m verderop?
    s = float(16).div(ref.dot(N).max(0.05)).min(90),
    o = P.add(ref.mul(s)),
    ox = o.dot(langs),
    oy = o.y.sub(hoek.y),
    huis = floor(ox.div(7.5)),
    daklijn = los2(vec2(huis, floor(hoek.dot(N).div(20))))
      .mul(6)
      .add(2.5),
    raam = fract(ox.div(2.5))
      .sub(0.5)
      .abs()
      .lessThan(0.2)
      .and(fract(oy.div(2.9)).sub(0.5).abs().lessThan(0.22))
      .select(float(0.45), float(1)),
    gevel = mix(vec3(0.3, 0.24, 0.19), vec3(0.34, 0.33, 0.29), los2(vec2(huis, 3.1))).mul(raam),
    groen = vec3(0.09, 0.13, 0.05).mul(ruis(vec2(ox, oy).mul(1.4)).add(0.5)),
    straat = vec3(0.13, 0.125, 0.12),
    overkant = mix(gevel, groen, los2(vec2(huis, 8.8)).lessThan(0.38).select(float(1), float(0))).mul(
      sunLight.mul(0.5).add(0.35)
    ),
    onder = oy.lessThan(-1).select(straat, overkant),
    beeld = mix(hemelkleur(ref.y.max(0)), onder, smoothstep(0.4, -0.4, oy.sub(daklijn))),
    zon = sunLight.mul(ref.dot(solar).max(0).pow(900)).mul(6);
  // 's avonds brandt er in een deel van de kamers licht
  const aan = h3.greaterThan(0.55).select(float(1), float(0)).mul(donker),
    lamp = vec3(1, 0.7, 0.42).mul(aan).mul(h2.mul(0.7).add(0.55)),
    binnen = kamer.mul(vec3(0.13, 0.135, 0.15)).add(kamer.mul(lamp).mul(1.1)),
    achterGlas = mix(binnen, weefsel.mul(vec3(0.13, 0.135, 0.15)).add(weefsel.mul(lamp).mul(0.8)), licht);
  m.emissiveNode = mix(achterGlas, beeld, F).add(zon);
  m.roughness = 0.5; // de spiegeling zit hierboven al
  m.metalness = 0;
  // zonlicht dat op het gordijn valt
  return weefsel.mul(licht).mul(0.36).mul(F.oneMinus());
};
/**
 * Materiaal per soort oppervlak (weg, muur, dak, grond, streep, ...) in het nieuwe beeld. `k` = naam uit de tegel.
 * Hier zitten slijtage, nattigheid en sneeuw.
 */
export function surface(m, k, shade, A, eu) {
  if (!active) return;
  let c = materialColor.rgb;
  // Muren, daken en stoepen: de kleur per hoekpunt hier zelf erin. Anders kleurt three.js ook de sneeuw bruin als het dak.
  const eigenKleur = m.vertexColors && ((k.startsWith('b_') && k !== 'b_glass') || k === 'pietra');
  if (eigenKleur) {
    c = c.mul(vertexColor().rgb);
    m.vertexColors = false;
  }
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
    // akkers laten de grond van de streek zien: rood op Mallorca, licht in de Provence, zwart op Tenerife
    const akker = smoothstep(0.88, 0.96, raw.x.div(raw.y.max(0.01))).mul(
        smoothstep(0.75, 0.55, raw.b.div(raw.y.max(0.01)))
      ),
      kluit = aarde.mul(ruis(P.xz.mul(1.9)).mul(0.5).add(0.75)),
      veld = mix(raw2.pow(2.2).mul(tint), kluit, akker.mul(ruis(P.xz.mul(0.008)).mul(0.75).add(0.1)));
    // klassiek beeld (laptop): bosgrond is blad en humus; het donkere groen van de kaart werd in de schaduw bijna blauw
    const grond = modern ? veld : mix(veld, vec3(0.082, 0.08, 0.036), forest.mul(0.72));
    c = mix(grond.mul(d).mul(variation), rots.mul(1.04).mul(rock), steep.mul(0.86));
    // boven de boomgrens wint puin het van gras, eerst in plekken
    const puin = rots
        .mul(rock.mul(1.1).add(0.12))
        .mul(ruis(P.xz.mul(1.3)).mul(0.35).add(0.8))
        .mul(ruis(P.xz.mul(5.1)).mul(0.3).add(0.85)),
      kaal = smoothstep(-90, 260, P.y.sub(kaalY).add(vlekjes().mul(1.2)));
    c = mix(c, puin, kaal.mul(0.94));
    // verderop houdt de grastekening op; daar komen vlekken en percelen in de plaats
    if (modern)
      c = mix(c, velden(c, float(0.62)), smoothstep(45, 170, P.distance(cameraPosition)).mul(steep.oneMinus()));
    c = besneeuwd(c, sneeuwdek(normalWorld.y).mul(wet.mul(flatW).oneMinus()));
    c = mix(c, vec3(0.032, 0.118, 0.165), wet.mul(flatW));
  } else if (k === 'asfalto' && A.asphalt?.leven) {
    c = wegdek(A, P.xz, uv(), vertexColor().rgb);
    m.vertexColors = false;
  } else if (k === 'zijweg' && A.asphalt?.leven) {
    // 0,78 = wat de speler van de tint maakt, zie loadTile
    c = wegdek(A, P.xz, null, vertexColor().rgb.div(0.78));
    m.vertexColors = false;
  } else if (k === 'strisce') {
    // verf slijt: per stuk weg wat valer of frisser, zonder vlekken. Schilfers leken op happen (15.14) of op stippen (15.15).
    c = c.mul(
      mix(
        float(0.62),
        float(0.98),
        ruis(P.xz.mul(1.7))
          .mul(0.55)
          .add(ruis(P.xz.mul(0.23)).mul(0.45))
      )
    );
  } else if (k === 'b_glass' && modern) {
    c = ruit(m);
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
  else if (k.startsWith('b_')) {
    // verweerd: muren met natte strepen en vlekken, daken met pannen in verschillende tinten en hier en daar mos
    const langs = P.x.mul(normalWorld.z).sub(P.z.mul(normalWorld.x)),
      muur = mix(float(0.76), float(1.07), ruis(vec2(langs.mul(1.2), P.y.mul(0.17)))).mul(
        mix(float(0.9), float(1.06), ruis(vec2(langs.mul(0.37), P.y.mul(0.43))))
      ),
      pan = mix(float(0.7), float(1.2), ruis(P.xz.mul(vec2(1.9, 1.7)).add(P.y))).mul(
        mix(float(0.86), float(1.1), ruis(P.xz.mul(0.31)))
      ),
      mos = smoothstep(0.6, 0.82, ruis(P.xz.mul(0.62).add(P.y.mul(0.4)))).mul(0.5),
      dak = smoothstep(0.2, 0.4, normalWorld.y);
    c = mix(c.mul(muur), mix(c.mul(pan), vec3(0.075, 0.082, 0.03), mos), dak);
    c = besneeuwd(c, sneeuwdek(normalWorld.y, 0.3, 0.55).mul(0.95));
  }
  if (k === 'pietra')
    c = besneeuwd(
      c,
      sneeuwdek(normalWorld.y)
        .mul(smoothstep(0.35, 0.65, ruis(P.xz.mul(0.8))))
        .mul(0.85)
    );
  const beschaduwd = shade?.texture && ['asfalto', 'terrain', 'pietra', 'zijweg', 'strisce'].includes(k);
  if (beschaduwd) {
    const b = shade.box;
    const occ = sample(shade.texture, P.xz.sub(vec2(b.x, b.y)).div(vec2(b.z, b.w))).r;
    c = c.mul(mix(vec3(0.115, 0.151, 0.208), vec3(1), occ));
  }
  m.colorNode = c;
  // muren delen hun recept; de kleuren en foto's haalt three.js daar per materiaal uit het materiaal zelf
  const recept = k.startsWith('b_') && !['b_glass', 'b_shutter'].includes(k) ? 'muur' : k;
  eigenShader(m, `vlak ${recept} ${eigenKleur} ${beschaduwd ? shade.texture.uuid : ''}`);
}
