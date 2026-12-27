// Training in de wereld zelf (15.4). Aan het begin van elk blok staat een poort over de weg met wat je moet doen, langs het
// blok lopen gekleurde lijnen aan beide kanten van de weg, borden tellen af, en aan het eind staat een poort met wat je mag
// laten. De kleur is die van de vermogenszone. Bij een training die op tijd loopt (los van de route) staat er één poort op de
// plek waar je volgens je snelheid bent als het blok wisselt.
import * as T from 'three';

function doek(b, h, teken) {
  const c = document.createElement('canvas');
  c.width = b;
  c.height = h;
  teken(c.getContext('2d'), b, h);
  const t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
const donker = hex => {
  const c = new T.Color(hex),
    l = 0.3 * c.r + 0.59 * c.g + 0.11 * c.b;
  return l > 0.36 ? '#1e1628' : '#ffffff';
};
/** Tekst voor op de poort boven de weg. */
function bord(kop, regel, kleur) {
  return doek(1024, 200, (x, b, h) => {
    x.fillStyle = kleur;
    x.fillRect(0, 0, b, h);
    x.fillStyle = donker(kleur);
    x.textAlign = 'center';
    x.textBaseline = 'middle';
    x.font = '800 104px Overpass, sans-serif';
    x.fillText(kop, b / 2, regel ? 72 : h / 2 + 8, b - 60);
    if (regel) {
      x.font = '700 58px Overpass, sans-serif';
      x.fillText(regel, b / 2, 154, b - 60);
    }
  });
}

const paal = new T.BoxGeometry(0.26, 5.1, 0.26).translate(0, 2.55, 0);
/** Eén poort: twee palen en een balk met tekst aan beide kanten. */
class Poort {
  constructor(groep) {
    this.g = new T.Group();
    this.g.rotation.order = 'YXZ';
    this.staal = new T.MeshLambertMaterial({ color: 0x33263f });
    this.links = new T.Mesh(paal, this.staal);
    this.rechts = new T.Mesh(paal, this.staal);
    this.mat = new T.MeshLambertMaterial({ emissive: 0xffffff, emissiveIntensity: 0.35 });
    this.rand = new T.MeshLambertMaterial({ color: 0x33263f });
    this.balk = new T.Mesh(new T.BoxGeometry(1, 1.5, 0.3), [
      this.rand,
      this.rand,
      this.rand,
      this.rand,
      this.mat,
      this.mat,
    ]);
    this.balk.position.y = 5.1;
    for (const m of [this.links, this.rechts, this.balk]) {
      m.castShadow = m.receiveShadow = true;
      this.g.add(m);
    }
    groep.add(this.g);
  }
  tekst(kop, regel, kleur) {
    const s = kop + '|' + regel + '|' + kleur;
    if (s === this.s) return;
    this.s = s;
    this.mat.map?.dispose();
    this.mat.map = this.mat.emissiveMap = bord(kop, regel, kleur);
    this.mat.needsUpdate = true;
  }
  zet(p, breed) {
    const h = Math.max(3.2, breed / 2 + 0.75);
    this.links.position.x = -h;
    this.rechts.position.x = h;
    this.balk.scale.x = 2 * h + 0.3;
    this.g.position.set(p.x, p.y, p.z);
    this.g.rotation.y = -p.h;
  }
  weg() {
    this.mat.map?.dispose();
    for (const m of [this.mat, this.rand, this.staal]) m.dispose();
    this.balk.geometry.dispose();
  }
}

/** Lijnen langs de weg van a tot b meter. */
function lijnen(env, a, b, kleur) {
  const pos = [],
    idx = [];
  for (const kant of [-1, 1]) {
    let n = 0;
    const begin = pos.length / 3;
    for (let d = a; ; d = Math.min(b, d + 1)) {
      // per meter: met grotere stappen werd de lijn in een bocht hoekig
      const p = env.posAt(d),
        w = env.breed(d) / 2 - 0.1,
        c = Math.cos(p.h) * kant,
        s = Math.sin(p.h) * kant;
      pos.push(p.x + c * (w - 0.16), p.y + 0.085, p.z + s * (w - 0.16), p.x + c * w, p.y + 0.085, p.z + s * w);
      n++;
      if (d >= b) break;
    }
    for (let i = 0; i < n - 1; i++) {
      const q = begin + 2 * i;
      idx.push(q, q + 1, q + 2, q + 2, q + 1, q + 3);
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute(
    'normal',
    new T.Float32BufferAttribute(
      new Float32Array(pos.length).map((_, i) => (i % 3 === 1 ? 1 : 0)),
      3
    )
  );
  g.setIndex(idx);
  const m = new T.Mesh(
    g,
    new T.MeshLambertMaterial({
      color: kleur,
      emissive: kleur,
      emissiveIntensity: 0.45,
      side: T.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -9,
      polygonOffsetUnits: -9,
    })
  );
  m.receiveShadow = true;
  return m;
}
/** Klein bord rechts van de weg: nog zoveel meter. */
function meterbord(env, d, tekst, kleur) {
  const p = env.posAt(d),
    w = env.breed(d) / 2 + 0.9,
    g = new T.Group(),
    t = doek(256, 128, (x, b, h) => {
      x.fillStyle = kleur;
      x.fillRect(0, 0, b, h);
      x.fillStyle = donker(kleur);
      x.textAlign = 'center';
      x.textBaseline = 'middle';
      x.font = '800 74px Overpass, sans-serif';
      x.fillText(tekst, b / 2, h / 2 + 5, b - 24);
    }),
    m = new T.Mesh(
      new T.PlaneGeometry(1.5, 0.75),
      new T.MeshLambertMaterial({
        map: t,
        emissive: 0xffffff,
        emissiveMap: t,
        emissiveIntensity: 0.3,
        side: T.DoubleSide,
      })
    ),
    s = new T.Mesh(new T.BoxGeometry(0.07, 2.2, 0.07), new T.MeshLambertMaterial({ color: 0x33263f }));
  m.position.y = 1.95;
  s.position.y = 1.1;
  s.position.z = -0.05;
  g.add(m, s);
  g.position.set(p.x + Math.cos(p.h) * w, p.y, p.z + Math.sin(p.h) * w);
  g.rotation.y = -p.h;
  return g;
}

/**
 * blokken: [{ van, tot, kleur, kop, regel, slot }] op de weg. env: { posAt, breed(d), lengte }.
 * Geeft { bij(d, v, straks), weg() }. straks: { over (s), kop, regel, kleur } voor een training op tijd.
 */
export function zetPoorten(scene, blokken, env) {
  const groep = new T.Group();
  groep.name = 'training';
  const poorten = [],
    los = [];
  for (const b of blokken) {
    const in_ = new Poort(groep),
      uit = new Poort(groep);
    in_.tekst(b.kop, b.regel, b.kleur);
    in_.zet(env.posAt(b.van), env.breed(b.van));
    uit.tekst(b.slot, '', '#fbf0da');
    uit.zet(env.posAt(b.tot), env.breed(b.tot));
    poorten.push([b.van, in_], [b.tot, uit]);
    los.push([b, lijnen(env, b.van, b.tot, b.kleur)]);
    const L = b.tot - b.van;
    for (const m of [100, 200, 300, 500, 1000, 1500, 2000, 3000])
      if (m < L * 0.85)
        los.push([
          { van: b.tot - m, tot: b.tot - m },
          meterbord(env, b.tot - m, m >= 1000 ? `${m / 1000} km` : `${m} m`, b.kleur),
        ]);
  }
  for (const [, m] of los) groep.add(m);
  const vooruit = new Poort(groep);
  vooruit.g.visible = false;
  let plek = null;
  scene.add(groep);
  return {
    groep,
    bij(d, v, straks) {
      // dezelfde klim komt vaak een paar keer voorbij: op één plek alleen de poort en de lijnen die nu aan de beurt zijn
      const gezien = [],
        vrij = (soort, q) => {
          const p = env.posAt(q);
          if (gezien.some(g => g[0] === soort && Math.hypot(g[1] - p.x, g[2] - p.z) < 14)) return false;
          return gezien.push([soort, p.x, p.z]);
        };
      for (const [q, p] of poorten) p.g.visible = q > d - 60 && q < d + 900 && !!vrij('poort', q);
      for (const [b, m] of los)
        m.visible = b.tot > d - 60 && b.van < d + 700 && !!vrij(b.tot > b.van ? 'lijn' : 'bord', (b.van + b.tot) / 2);
      const over = straks && v > 1.5 ? straks.over : null;
      if (over === null || over > 40 || over < 0) {
        vooruit.g.visible = false;
        plek = null;
        return;
      }
      // schuift met je snelheid mee, en steeds minder naarmate je dichterbij komt: dan rijd je er op het juiste moment onderdoor
      const doel = Math.min(env.lengte - 1, d + v * over);
      plek = plek === null ? doel : plek + (doel - plek) * (over < 4 ? 0.02 : 0.08);
      vooruit.tekst(straks.kop, straks.regel, straks.kleur);
      vooruit.zet(env.posAt(plek), env.breed(plek));
      vooruit.g.visible = true;
    },
    weg() {
      scene.remove(groep);
      for (const [, p] of poorten) p.weg();
      vooruit.weg();
      for (const [, m] of los)
        m.traverse(o => {
          if (!o.isMesh) return;
          o.geometry.dispose();
          o.material.map?.dispose();
          o.material.dispose();
        });
    },
  };
}
