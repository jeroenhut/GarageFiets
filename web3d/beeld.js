// Nieuw beeld (13.0), alleen WebGPU op een losse videokaart: schaduw over grote afstand, omgevingsschaduw, gloed,
// zonnige nevel en een rustig kleurpalet. Alles wat hier staat is nabewerking of schaduw; de modellen, het gras
// (gras.js) en het blad (gpu.js) hebben hun eigen aandeel. Mislukt er iets, dan valt world3d.js terug op ambient.js.
import { RenderPipeline, Vector3, Quaternion, Color } from 'three/webgpu';
import {
  pass,
  screenUV,
  uniform,
  vec2,
  vec3,
  vec4,
  float,
  mix,
  smoothstep,
  clamp,
  renderOutput,
  getViewPosition,
  luminance,
  rtt,
  max,
  min,
} from 'three/tsl';
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { smaa } from 'three/addons/tsl/display/SMAANode.js';
import { schaduwvak } from './lagen.js';
import { SCHADUW, beginVan } from './profiel.js';
import { vloeiend, ontdruk } from './taa.js';
import { fx, toon, bundels } from './effecten.js';

// ------------------------------------------------------------------ schaduw
// Schaduwvakken achter elkaar: scherp bij de fietser, verderop grover. Op de desktop vier tot 420 m, op een laptop twee tot
// 150 m; de getallen staan in SCHADUW (profiel.js). Eén vak van 90 m (het oude beeld) liet bomen verderop zonder schaduw
// staan, en juist die lange schaduwen over weg en veld maken het licht geloofwaardig.
// Niet elk vak hoeft elk beeld opnieuw: verderop zie je een paar beelden vertraging niet. Zo wordt er per beeld naast het
// voorste vak hooguit één ander vak getekend. Draai of spring je, dan gaat een vak meteen mee.
export function longShadows(sun, camera, renderer, vakken = SCHADUW.vol) {
  const tot = vakken.map(v => v.tot),
    begin = beginVan(vakken),
    ver = tot.at(-1);
  sun.shadow.camera.near = 1;
  sun.shadow.camera.far = 900;
  const csm = new CSMShadowNode(sun, {
    cascades: vakken.length,
    maxFar: ver,
    mode: 'custom',
    lightMargin: 260,
    customSplitsCallback: (n, near, far, target) => tot.forEach(m => target.push(m / far)),
  });
  csm.fade = true;
  sun.shadow.shadowNode = csm;
  // three legt de vakken pas aan tijdens het eerste beeld; dan zou dat beeld nog geen boomschaduw hebben
  csm._init({ camera, renderer });
  let beeld = 0;
  const laatst = vakken.map(() => ({ p: new Vector3(1e9, 0, 0), q: new Quaternion() }));
  csm.lights.forEach((l, i) => {
    // grovere vakken hebben grotere schaduwpixels: daar moet het vergelijkingspunt verder van het oppervlak af
    l.shadow.mapSize.setScalar(vakken[i].maat);
    l.shadow.normalBias = vakken[i].af;
    l.shadow.bias = -0.00012 * (i + 1);
    l.shadow.radius = vakken[i].zacht;
    l.shadow.autoUpdate = false; // zie plan()
    l.shadow.needsUpdate = true;
    schaduwvak(l.shadow.camera, i, begin[i]);
  });
  return {
    node: csm,
    begin,
    tot,
    /** Welke vakken worden dit beeld getekend? -> [{ i, licht }]. alles = een los beeld (foto): dan allemaal. */
    plan(alles) {
      if (!sun.parent) return [];
      beeld++;
      camera.updateMatrixWorld();
      csm.updateBefore(); // legt de vakken goed voor dit beeld; three doet dit straks nog eens, met dezelfde uitkomst
      const nu = [];
      csm.lights.forEach((licht, i) => {
        const o = laatst[i],
          v = vakken[i];
        if (
          !alles &&
          beeld % v.elke !== v.fase &&
          o.p.distanceTo(camera.position) < v.ruim &&
          o.q.angleTo(camera.quaternion) < v.draai
        )
          return;
        o.p.copy(camera.position);
        o.q.copy(camera.quaternion);
        licht.shadow.needsUpdate = true;
        nu.push({ i, licht });
      });
      return nu;
    },
    resize() {
      if (csm.mainFrustum) csm.updateFrustums();
    },
  };
}

// ------------------------------------------------------------------ nabewerking
// randen: 'vloeiend' = temporele anti-aliasing met schaalbare resolutie (taa.js), 'eenvoudig' = SMAA zoals tot en met 13.3
// licht = de laptop: dezelfde kleuren en sfeer, met minder metingen per beeldpunt
export function modernPass(
  renderer,
  scene,
  camera,
  shadows,
  { randen = 'vloeiend', extra = true, licht = false } = {}
) {
  const taa = randen !== 'eenvoudig';
  const beauty = pass(scene, camera, { samples: 0 }),
    color = beauty.getTextureNode('output'),
    depth = beauty.getTextureNode('depth');
  const projInv = uniform(camera.projectionMatrixInverse),
    camWorld = uniform(camera.matrixWorld);
  const u = {
    sunDir: uniform(new Vector3(0, 1, 0)),
    sunView: uniform(new Vector3(0, 1, 0)),
    glow: uniform(new Color(1, 0.86, 0.62)),
    haze: uniform(0.00042),
    shafts: uniform(0),
    sunUV: uniform(new Vector3(0.5, 0.5, 0)),
    warm: uniform(0.5),
    up: uniform(new Vector3(0, 1, 0)),
    scherp: uniform(0.95),
    // 'late middag' (docs/STIJL.md): 0 = het gewone palet, 1 = goudgeel licht en blauwpaarse schaduw
    goud: uniform(0),
    donkerte: uniform(new Color().setRGB(0.99, 0.94, 1.02)), // tint van de schaduw
    zonkant: uniform(new Color().setRGB(1.06, 1.0, 0.82)), // tint van wat in de zon ligt
    vol: uniform(1.15), // verzadiging
    diep: uniform(0.24), // zachte S-curve
    bundel: uniform(0.8), // sterkte van de lichtbundels
    verte: uniform(new Color().setRGB(0.86, 0.72, 0.62)), // kleur van nevel en horizon
  };
  // omgevingsschaduw op halve resolutie: onder struiken, langs stoepen, in portieken
  const gtao = ao(depth, null, camera);
  gtao.resolutionScale = 0.5;
  gtao.radius.value = 1.6;
  gtao.thickness.value = 1.6;
  gtao.samples.value = licht && taa ? 6 : taa ? 8 : 12; // de vloeiende randen middelen de ruis van meerdere beelden weg
  gtao.useTemporalFiltering = taa;
  gtao.distanceFallOff.value = 0.9;
  const aoTex = gtao.getTextureNode();
  const px = vec2(1).div(vec2(aoTex.size()));
  // kleine vervaging: de helft-resolutie geeft anders ruis
  let shade = aoTex.sample(screenUV).r.mul(2);
  for (const [x, y] of [
    [1.2, 0.4],
    [-0.4, 1.2],
    [-1.2, -0.4],
    [0.4, -1.2],
  ])
    shade = shade.add(aoTex.sample(screenUV.add(px.mul(vec2(x, y)))).r);
  shade = shade.div(6);

  const z = depth.sample(screenUV).r,
    isSky = z.greaterThanEqual(0.99999),
    vp = getViewPosition(screenUV, z, projInv),
    dist = vp.length(),
    toward = vp.normalize().dot(u.sunView).max(0);
  // tot en met 15.7 bleef de hoekschaduw bijna wit; nu zie je waar een huis op de grond staat en een wiel op de weg
  const occ = mix(float(1), shade.pow(fx.hoek.mul(1.3).add(1)), smoothstep(70, 220, dist).oneMinus().mul(0.9));
  let c = color.rgb.mul(mix(mix(vec3(0.34, 0.36, 0.42), vec3(0.3, 0.25, 0.42), u.goud), vec3(1), occ));
  // nevel met zon erin: neemt met de afstand alleen maar toe (tot en met 15.3 was hij rond 1 km dikker dan op 3 km, waardoor
  // het land achter de eerste kilometer weer opklaarde). De rest van de verte komt uit scene.fog; verte.js doet dit in WebGL.
  // Sinds 15.9 een derde zo dik: heuvels en bergen op 2 tot 8 km houden hun vorm en kleur. In mist blijft hij dik (setSun).
  const air = float(1)
    .sub(dist.sub(25).max(0).mul(u.haze.mul(0.75)).negate().exp())
    .mul(0.34);
  // lichtbundels (effecten.js) op halve resolutie, met dezelfde kleine vervaging als de hoekschaduw
  const nevel = extra ? bundels(depth, camera, projInv, camWorld, shadows) : null,
    nevelTex = extra ? rtt(nevel.uit, null, null, { depthBuffer: false }).setResolutionScale(0.5) : null;
  let zonnig = vec2(0, 1),
    deel = float(1); // welk deel van de lucht tot hier staat in de zon?
  if (extra) {
    const lp = vec2(1).div(vec2(nevelTex.size()));
    zonnig = nevelTex.sample(screenUV).rg.mul(2);
    for (const [x, y] of [
      [1.5, 0.5],
      [-0.5, 1.5],
      [-1.5, -0.5],
      [0.5, -1.5],
    ])
      zonnig = zonnig.add(nevelTex.sample(screenUV.add(lp.mul(vec2(x, y)))).rg);
    zonnig = zonnig.div(6).toVar();
    deel = zonnig.x.div(zonnig.y.max(0.01));
  }
  // de gloed van de zon in de nevel valt weg waar huizen en bomen ervoor staan
  const airCol = mix(
    mix(vec3(0.62, 0.74, 0.86), u.verte, u.goud),
    u.glow.mul(1.3),
    toward
      .pow(3)
      .mul(0.75)
      .mul(mix(float(1), deel.mul(0.65).add(0.35), fx.bundels))
  );
  // het palet verderop maakt lichte delen geler; lucht en verte krijgen daarom vooraf het omgekeerde mee (crème, geen citroen)
  const tegen = mix(vec3(1), vec3(0.93, 0.97, 1.75), u.goud);
  // de lucht loopt aan de horizon over in diezelfde nevel, anders steekt het land er hard tegen af
  const rise = vp.normalize().dot(u.up).max(0);
  const skyCol = mix(color.rgb.mul(1.12), airCol, rise.mul(-7.5).exp().mul(0.72));
  c = isSky.select(skyCol.mul(tegen), mix(c, airCol.mul(tegen), air));
  // zonnestralen: hoeveel lucht is er zichtbaar op de lijn naar de zon?
  let open = float(0);
  const stralen = licht ? 7 : 14,
    step = u.sunUV.xy.sub(screenUV).mul(0.77 / stralen);
  for (let i = 1; i <= stralen; i++)
    open = open.add(
      depth
        .sample(clamp(screenUV.add(step.mul(i)), 0.001, 0.999))
        .r.greaterThanEqual(0.99999)
        .select(float(1 - (i * 14) / stralen / 22), float(0))
    );
  c = c.add(u.glow.mul(open.div(stralen)).mul(toward.pow(5)).mul(u.shafts).mul(fx.bundels.mul(-0.55).add(1)));
  // en de bundels zelf: het helderst als je naar de zon kijkt (Henyey-Greenstein, g = 0,6)
  const naarZon = vp.normalize().dot(u.sunView),
    fase = float(0.64).div(float(1.36).sub(naarZon.mul(1.2)).pow(1.5));
  c = c.add(
    u.glow
      .mul(zonnig.x)
      .mul(fase)
      .mul(u.haze)
      .mul(u.bundel)
      .mul(isSky.select(float(0.35), float(1)))
      .mul(fx.bundels)
  );

  let hdr = vec4(c, 1),
    glad = null,
    kaart = null;
  if (taa) {
    kaart = rtt(hdr, null, null, { depthBuffer: false });
    glad = vloeiend(kaart, depth, camera);
    // het gladde beeld is een tikje zacht: verscherpen, maar nooit voorbij de lichtste of donkerste buur (geen randjes)
    const t = glad.uit,
      stap = vec2(1).div(vec2(t.size())),
      lees = (x, y) => t.sample(screenUV.add(stap.mul(vec2(x, y)))).rgb;
    const m = lees(0, 0).toVar(),
      buren = [lees(1, 0), lees(-1, 0), lees(0, 1), lees(0, -1)].map(q => q.toVar());
    const lo = min(m, ...buren),
      hi = max(m, ...buren),
      gem = buren.reduce((a, b) => a.add(b)).mul(0.25);
    hdr = vec4(ontdruk(m.add(m.sub(gem).mul(u.scherp)).clamp(lo, hi)), 1);
  }
  const glare = bloom(hdr, 0.16, 0.62, 0.92);
  u.gloed = glare.strength;
  const mapped = renderOutput(hdr.add(glare)).rgb;
  // kleurpalet: schaduw iets blauwgroen, licht warm, groen minder fel en meer één familie
  const l = luminance(mapped);
  const split = mix(vec3(0.98, 1.0, 1.015), mix(vec3(1), vec3(1.045, 1.01, 0.945), u.warm), smoothstep(0.08, 0.72, l));
  let g = mapped.mul(split);
  const greenness = clamp(g.g.sub(g.r.max(g.b)).mul(4), 0, 1);
  g = mix(g, vec3(g.r.mul(1.03).add(0.008), g.g.mul(0.965), g.b.mul(0.9).add(0.006)), greenness);
  g = mix(vec3(luminance(g)), g, 1.07);
  g = mix(g, smoothstep(0, 1, g), 0.12); // zachte S-curve
  // late middag: donkere delen naar aubergine, lichte delen naar graan, groen naar geelgroen, en meer kleur
  // blauwe delen (de lucht) krijgen geen gele tint, anders wordt de hemel groen
  const lucht = smoothstep(0.04, -0.06, mapped.r.sub(mapped.b)).mul(smoothstep(0.3, 0.6, l));
  let w = mapped.mul(mix(mix(u.donkerte, u.zonkant, smoothstep(0.06, 0.55, l)), vec3(1), lucht));
  w = w.add(vec3(0.02, 0.01, 0.036).mul(smoothstep(0.3, 0.0, l)));
  const groen = clamp(w.g.sub(w.r.max(w.b)).mul(5), 0, 1);
  w = mix(w, vec3(w.r.add(w.g.mul(0.16)), w.g.mul(0.94), w.b.mul(0.74)), groen);
  w = max(mix(vec3(luminance(w)), w, u.vol), 0);
  w = mix(w, smoothstep(0, 1, w), u.diep);
  g = mix(g, w, u.goud);
  const edge = screenUV.sub(0.5).length();
  const rand = mix(float(0.13), float(0.24), u.goud); // hoeken iets donkerder
  g = g.mul(smoothstep(0.95, 0.42, edge).mul(rand).add(float(1).sub(rand)));

  // los bekijken (alleen bij het afstellen)
  g = toon.equal(1).select(vec3(occ), toon.equal(2).select(vec3(deel, zonnig.x.div(260), zonnig.y.div(260)), g));

  const pipe = new RenderPipeline(renderer);
  pipe.outputColorTransform = false;
  pipe.outputNode = taa ? vec4(g, 1) : smaa(vec4(g, 1));
  const v = new Vector3();
  let beeld = 0;
  return {
    modern: true,
    uniforms: u,
    vloeiend: taa,
    /** Tekenschaal (0,5 tot 1). Het venster blijft op volle scherpte; alleen het 3D-beeld wordt kleiner getekend. */
    setScale(f) {
      if (!taa || f === kaart.getResolutionScale()) return;
      beauty.setResolutionScale(f);
      kaart.setResolutionScale(f);
      gtao.resolutionScale = 0.5 * f;
      nevelTex?.setResolutionScale(0.5 * f);
    },
    /** Proef (kosten.js): zonder omgevingsschaduw. Een piepklein kaartje kost niets en het beeld blijft verder gelijk. */
    zonderHoek(uit) {
      gtao.resolutionScale = uit ? 0.02 : 0.5 * (taa ? kaart.getResolutionScale() : 1);
    },
    /** De fietser beweegt met de camera mee en heeft daarom zijn eigen verplaatsing. */
    volg(groep) {
      if (glad) glad.fietser = groep;
    },
    /** Begin met een schoon beeld, bijvoorbeeld na een sprong over de route. */
    opnieuw() {
      if (glad) glad.fris = true;
    },
    render() {
      projInv.value = camera.projectionMatrixInverse;
      camWorld.value = camera.matrixWorld;
      u.up.value.set(0, 1, 0).transformDirection(camera.matrixWorldInverse);
      u.sunView.value.copy(u.sunDir.value).transformDirection(camera.matrixWorldInverse);
      v.copy(camera.position).addScaledVector(u.sunDir.value, 5000).project(camera);
      u.sunUV.value.set(v.x * 0.5 + 0.5, 0.5 - v.y * 0.5, 0);
      const ahead = -u.sunView.value.z;
      u.shafts.value = Math.max(0, ahead) * 0.55;
      nevel?.zet(beeld++, camera.position.y - 2.5);
      pipe.render();
    },
    setSize() {
      shadows?.resize();
    },
    setPixelRatio() {},
  };
}
