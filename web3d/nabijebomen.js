// De bomen om je heen (tot ±200 m) zijn echte bomen met duizenden blaadjes: het duurste van het hele beeld. Hier wordt per
// beeld bepaald welke je ziet, en per schaduwvak welke daar een schaduw in werpen. Verderop volstaat een lichtere boom, en
// in het verste vak de platte versie.
import * as T from 'three';
import { VAK } from './lagen.js';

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

// Een set InstancedMeshes, één per onderdeel van elke variant. Wordt alleen herschreven als er andere bomen in staan.
class Groep {
  constructor(scene, laag, schaduw) {
    Object.assign(this, { scene, laag, schaduw, pool: new Map(), vorige: [], aantal: 0 });
  }
  vul(items, kies) {
    if (items.length && items.length === this.vorige.length && items.every((b, i) => b === this.vorige[i])) return;
    this.vorige = items;
    this.aantal = items.length;
    const per = new Map();
    for (const b of items) {
      const v = kies(b);
      (per.get(v) || per.set(v, []).get(v)).push(b.m);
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
      for (const im of ims) {
        for (let k = 0; k < ms.length; k++) im.setMatrixAt(k, ms[k]);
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

export class NabijeBomen {
  // vakken: aantal eigen schaduwvakken (nieuw beeld); 0 = één gewone schaduwkaart, dan werpt het zichtbare model de schaduw
  constructor(scene, vakken) {
    this.lijst = [];
    this.beeld = new Groep(scene, 0, !vakken);
    this.vak = Array.from({ length: vakken }, (_, i) => new Groep(scene, VAK + i, true));
  }
  // lijst = [{ v: variant in beeld, s: lichtere variant, ver: platte variant, m: matrix, x, y, z (voet), schaal }]
  zet(lijst) {
    for (const g of [this.beeld, ...this.vak]) g.vorige = [];
    for (const b of lijst) {
      const { center: c, radius } = maat(b.v);
      const q = new T.Vector3().copy(c).applyMatrix4(b.m);
      b.mid = q;
      b.r = radius * b.schaal * 1.08; // de wind buigt de takken iets buiten hun maat
    }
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
      verste = i === this.vak.length - 1;
    this.vak[i].vul(
      this.lijst.filter(b => vak.intersectsSphere(bol.set(b.mid, b.r + 0.6))),
      b => (verste ? b.ver : i === 0 ? b.v : b.s)
    );
  }
  ruim() {
    [this.beeld, ...this.vak].forEach(g => g.ruim());
    this.lijst = [];
  }
  stand() {
    return { alle: this.lijst.length, beeld: this.beeld.aantal, vakken: this.vak.map(g => g.aantal) };
  }
}
