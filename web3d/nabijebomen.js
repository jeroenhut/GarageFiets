// De bomen om je heen (tot ±200 m) zijn echte bomen met duizenden blaadjes: het duurste van het hele beeld. Hier wordt per
// beeld bepaald welke je ziet, en per schaduwvak welke daar een schaduw in werpen. Verderop volstaat een lichtere boom, en
// in het verste vak de platte versie.
import * as T from 'three';
import { VAK, VER_VAK } from './lagen.js';

const bol = new T.Sphere(),
  kegel = new T.Frustum(),
  proj = new T.Matrix4();

// omhullende bol van een boomvariant (alle onderdelen samen), één keer uitgerekend
const maten = new Map();
function maat(v) {
  if (!maten.has(v)) {
    const doos = new T.Box3();
    for (const p of v.parts) {
      if (!p.geo.boundingBox) p.geo.computeBoundingBox();
      doos.union(p.geo.boundingBox);
    }
    maten.set(v, doos.getBoundingSphere(new T.Sphere()));
  }
  return maten.get(v);
}

// Een set InstancedMeshes, één per onderdeel van elke variant. Een variant wordt alleen herschreven als er andere bomen in staan.
export class Groep {
  constructor(scene, laag, schaduw) {
    Object.assign(this, { scene, laag, schaduw, pool: new Map(), vorige: [], aantal: 0 });
  }
  /**
   * Legt de bomen klaar voor de videokaart, gegroepeerd per model. Is de lijst gelijk aan de vorige, dan gebeurt er
   * niets. Anders gaan alleen de modellen waar iets aan verandert opnieuw naar de videokaart: komt er een eik in beeld, dan
   * blijven de beuken staan (15.18).
   */
  vul(items, kies, stand = b => b.m) {
    if (items.length && items.length === this.vorige.length && items.every((b, i) => b === this.vorige[i])) return;
    this.vorige = items;
    this.aantal = items.length;
    const per = new Map();
    for (const b of items) {
      const v = kies(b);
      (per.get(v) || per.set(v, []).get(v)).push(stand(b));
    }
    for (const [v, ims] of this.pool) if (!per.has(v)) for (const im of ims) im.visible = false;
    for (const [v, ms] of per) {
      let ims = this.pool.get(v);
      if (!ims || ims[0].instanceMatrix.count < ms.length) {
        ims?.forEach(im => (this.scene.remove(im), im.dispose()));
        const plek = Math.max(64, 2 ** Math.ceil(Math.log2(ms.length * 1.3)));
        ims = v.parts.map(p => {
          const im = new T.InstancedMesh(p.geo, p.mat, plek);
          im.name = 'boom dichtbij';
          im.castShadow = this.schaduw;
          im.receiveShadow = true;
          im.frustumCulled = false; // is hierboven per boom al gedaan
          im.layers.set(this.laag);
          this.scene.add(im);
          return im;
        });
        this.pool.set(v, ims);
      }
      const er = ims.er || [];
      ims.er = ms;
      if (er.length === ms.length && ms.every((m, k) => m === er[k])) {
        for (const im of ims) im.visible = true;
        continue;
      }
      for (const im of ims) {
        for (let k = 0; k < ms.length; k++) if (er[k] !== ms[k]) im.setMatrixAt(k, ms[k]);
        im.count = ms.length;
        im.visible = true;
        im.instanceMatrix.needsUpdate = true;
      }
    }
  }
  ruim() {
    for (const ims of this.pool.values()) ims.forEach(im => (this.scene.remove(im), im.dispose()));
    this.pool.clear();
    this.vorige = [];
  }
}

// In een bos groeien de kronen in elkaar. Hier staan ze net los, en door de kieren viel laag zonlicht in lange banen over de
// weg. Daarom is de schaduw (niet de boom zelf) in een dicht bos wat breder. Hij schuift ook van de zon af, anders zou de
// zonkant van de boom in zijn eigen schaduw staan.
const zon = new T.Vector3(0, 1, 0);
export const zetZon = v => zon.copy(v);
const VAKJE = 12,
  groei = new T.Matrix4();
/** Hoeveel bomen staan er rond elke boom? In een dicht bos mogen ze eerder eenvoudig getekend worden. */
export function dichtheid(lijst) {
  const vol = new Map(),
    sleutel = (i, j) => i * 100003 + j;
  for (const b of lijst) {
    if (b.r < 2.2) continue; // struiken tellen niet mee
    const k = sleutel(Math.floor(b.mid.x / VAKJE), Math.floor(b.mid.z / VAKJE));
    vol.set(k, (vol.get(k) || 0) + 1);
  }
  for (const b of lijst) {
    b.ms = null;
    b.bos = 0;
    if (b.r < 2.2) continue;
    const i = Math.floor(b.mid.x / VAKJE),
      j = Math.floor(b.mid.z / VAKJE);
    let n = 0;
    for (let p = -1; p < 2; p++) for (let q = -1; q < 2; q++) n += vol.get(sleutel(i + p, j + q)) || 0;
    b.bos = Math.min(1, Math.max(0, (n - 3) / 5));
    if (!b.bos) continue;
    const f = 1 + 0.42 * b.bos,
      e = b.m.elements;
    // rond de voet van de boom vergroten, alleen in de breedte
    groei.makeScale(f, 1, f);
    b.ms = b.m.clone().multiply(groei);
    b.ms.elements[12] = e[12] - zon.x * b.r * (f - 1);
    b.ms.elements[14] = e[14] - zon.z * b.r * (f - 1);
  }
}
/**
 * De bomen dichtbij, in beeld en in elk schaduwvak apart. Een schaduw mag een eenvoudiger model gebruiken dan de
 * boom zelf.
 */
export class NabijeBomen {
  // begin: waar elk eigen schaduwvak begint, in meters (nieuw beeld). Leeg = één gewone schaduwkaart, dan werpt het zichtbare
  // model de schaduw
  constructor(scene, begin = []) {
    this.lijst = [];
    this.begin = begin;
    this.beeld = new Groep(scene, 0, !begin.length);
    this.vak = begin.map((_, i) => new Groep(scene, VAK + i, true));
  }
  // lijst = [{ v: variant in beeld, l: middelste variant (schaduw vlakbij), s: lichtste variant (schaduw verderop), ver: platte variant, m: matrix, x, y, z (voet), schaal }]
  zet(lijst) {
    for (const g of [this.beeld, ...this.vak]) g.vorige = [];
    for (const b of lijst) {
      const { center: c, radius } = maat(b.v);
      const q = new T.Vector3().copy(c).applyMatrix4(b.m);
      b.mid = q;
      b.r = radius * b.schaal * 1.08; // de wind buigt de takken iets buiten hun maat
    }
    dichtheid(lijst);
    this.lijst = lijst;
  }
  // welke bomen staan er in beeld? In het klassieke beeld blijft wat vlakbij staat altijd mee: dat werpt schaduw naar voren
  kijk(camera, schaduw) {
    kegel.setFromProjectionMatrix(
      proj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
      camera.coordinateSystem,
      camera.reversedDepth
    );
    const houd = !this.vak.length && schaduw ? 45 * 45 : 0,
      p = camera.position;
    this.beeld.vul(
      this.lijst.filter(
        b =>
          (houd && (b.mid.x - p.x) ** 2 + (b.mid.z - p.z) ** 2 < houd) ||
          kegel.intersectsSphere(bol.set(b.mid, b.r + 0.6))
      ),
      b => b.v
    );
  }
  // schaduwvak i gaat dit beeld opnieuw getekend worden
  schaduw(i, licht) {
    licht.shadow.updateMatrices(licht);
    const vak = licht.shadow.getFrustum(),
      ver = this.begin[i] >= VER_VAK;
    this.vak[i].vul(
      this.lijst.filter(b => vak.intersectsSphere(bol.set(b.mid, b.r + 0.6))),
      b => (ver ? b.ver : i === 0 ? b.l || b.v : b.s),
      b => b.ms || b.m
    );
  }
  /** Hoe diep in het bos is het hier? 0 tot 1, over de bomen binnen 28 m. */
  bosBij(x, z) {
    let som = 0;
    for (const b of this.lijst) if (b.bos && (b.mid.x - x) ** 2 + (b.mid.z - z) ** 2 < 784) som += b.bos;
    return Math.min(1, Math.max(0, (som - 3) / 9));
  }
  ruim() {
    [this.beeld, ...this.vak].forEach(g => g.ruim());
    this.lijst = [];
  }
  stand() {
    return { alle: this.lijst.length, beeld: this.beeld.aantal, vakken: this.vak.map(g => g.aantal) };
  }
}
