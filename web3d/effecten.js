// Effecten (15.8), alleen in het nieuwe beeld op WebGPU. Werkwijze en namen: de skill 'realistic-game-graphics' (twaalf
// effecten); de code is eigen werk voor WebGPU, want de code van die skill werkt alleen met WebGL.
// Elk effect heeft een schuif van 0 (uit) tot 1. Zo is het los te bekijken en te vergelijken: zie effecten() in world3d.js.
import { PhysicalLightingModel, MeshStandardNodeMaterial, Matrix4 } from 'three/webgpu';
import {
  Fn,
  uniform,
  texture,
  float,
  vec3,
  vec4,
  mix,
  smoothstep,
  screenUV,
  screenCoordinate,
  interleavedGradientNoise,
  getViewPosition,
  normalView,
  positionViewDirection,
} from 'three/tsl';

export const fx = {
  hoek: uniform(1), // omgevingsschaduw in hoeken (beeld.js)
  bundels: uniform(1), // zonlicht in de nevel, met echte schaduw erin
  zonrand: uniform(1), // lichte rand om de renner als de zon achter hem staat
  spiegel: uniform(1), // oever en bomen in het water (reflection.js)
  lak: uniform(1), // lucht weerspiegeld in autolak
  lampen: uniform(1), // lantaarns die branden als het donker wordt
};
export const toon = uniform(0); // 1 = alleen omgevingsschaduw, 2 = alleen de lichtbundels

// ------------------------------------------------------------------ zonrand
// Rond de renner vangt de rand licht op dat van achteren komt. Alleen waar de zon er echt bij kan: lightColor bevat de
// schaduw al. Platte vlakken en de kant die van de zon af ligt, krijgen niets; anders wordt het een omlijning.
class MetRand extends PhysicalLightingModel {
  /** Voegt een lichte rand toe waar de zon van achteren komt. */
  direct(d, b) {
    super.direct(d, b);
    const achter = positionViewDirection.dot(d.lightDirection).mul(-0.5).add(0.5),
      rand = normalView.dot(positionViewDirection).saturate().oneMinus().pow(3);
    d.reflectedLight.directSpecular.addAssign(
      d.lightColor
        .mul(fx.zonrand)
        .mul(rand)
        .mul(achter.pow(3))
        .mul(smoothstep(-0.35, 0.45, normalView.dot(d.lightDirection)))
        .mul(2.4)
    );
  }
}
const klaar = new WeakMap();
/** Geeft alle materialen in een groep die lichte rand. */
export function zonrand(groep) {
  groep.traverse(o => {
    if (!o.isMesh || !o.material?.isMeshStandardMaterial) return;
    if (!klaar.has(o.material)) {
      const m = new MeshStandardNodeMaterial();
      for (const k in o.material)
        if (k !== 'uuid' && k !== 'version' && typeof o.material[k] !== 'function') m[k] = o.material[k];
      m.setupLightingModel = () => new MetRand();
      klaar.set(o.material, m);
      klaar.set(m, m);
    }
    o.material = klaar.get(o.material);
  });
}

// ------------------------------------------------------------------ lichtbundels
// Loop van de camera naar het beeldpunt en kijk onderweg in de schaduwkaarten of de lucht daar in de zon staat. Zo krijgt
// de nevel echte banen licht en schaduw achter bomen en huizen. [begin in meters, schaduwvak]; de vakken: zie beeld.js.
const STAPPEN = [
  [2, 0],
  [8, 0],
  [16, 1],
  [25, 1],
  [36, 1],
  [52, 2],
  [72, 2],
  [98, 2],
  [150, 3],
  [215, 3],
  [300, 3],
  [410, 3],
];
/** r = meters lucht in de zon, g = meters lucht in totaal (allebei gewogen: vlak boven de grond en dichtbij telt het meest). */
export function bundels(diepte, camera, projInv, camWorld, vakken) {
  const tik = uniform(0),
    grond = uniform(0);
  const kaarten = vakken?.node.lights.map(() => uniform(new Matrix4())) || [];
  const uit = Fn(() => {
    const vp = getViewPosition(screenUV, diepte.sample(screenUV).r, projInv).toVar(),
      ver = vp.z.negate().max(0.1).toVar(),
      lijn = vp.div(ver).toVar(), // per meter diepte
      schuin = lijn.length(),
      korrel = interleavedGradientNoise(screenCoordinate.xy.add(tik.mul(5.588))).toVar();
    const zon = float(0).toVar(),
      alles = float(0).toVar();
    for (let i = 0; i < STAPPEN.length - 1; i++) {
      const [a, vak] = STAPPEN[i],
        b = STAPPEN[i + 1][0],
        w = camWorld.mul(vec4(lijn.mul(mix(float(a), float(b), korrel)), 1)).toVar(),
        stuk = ver
          .sub(a)
          .div(b - a)
          .clamp(0, 1)
          .mul((b - a) * Math.exp(-a / 260))
          .mul(schuin)
          .mul(w.y.sub(grond).max(0).mul(-0.045).exp())
          .toVar();
      alles.addAssign(stuk);
      const kaart = vakken?.node.lights[vak].shadow.map?.depthTexture;
      if (!kaart) {
        zon.addAssign(stuk);
        continue;
      }
      const c = kaarten[vak].mul(vec4(w.xyz, 1)).xyz.toVar(),
        rand = c.x.min(c.x.oneMinus()).min(c.y.min(c.y.oneMinus())),
        licht = texture(kaart, vec3(c.x, c.y.oneMinus(), c.z).xy).compare(c.z.sub(0.0004)).r;
      zon.addAssign(stuk.mul(mix(float(1), licht, smoothstep(0, 0.01, rand))));
    }
    return vec4(zon, alles, 0, 1);
  })();
  return {
    uit,
    /** Voor elk beeld: waar liggen de schaduwkaarten, en hoe hoog is de grond? */
    zet(beeld, hoogte) {
      tik.value = beeld % 32;
      grond.value = hoogte;
      vakken?.node.lights.forEach((l, i) => kaarten[i].value.copy(l.shadow.matrix));
    },
  };
}
