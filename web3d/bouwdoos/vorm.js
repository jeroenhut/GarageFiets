// GarageFiets. Meters, Y omhoog. Een voorkant kijkt naar +Z. Lokale assen blijven haaks.
// De onderdelenexport bewaart namen. In de speler vormen alle vaste delen één geïndexeerd net.
import * as T from 'three';
export const staal = 0x46525a,
  ijzer = 0x29363a,
  zink = 0x9ca6a6,
  licht = 0xece7d7,
  glas = 0x365568,
  band = 0x20232b,
  hout = 0x935839,
  eik = 0xbf8a56,
  rood = 0xb42729,
  geel = 0xecaa35,
  blad = 0x517431,
  mos = 0x344c31;
export const Z = [-1, 1],
  pi = Math.PI;
const v = a => new T.Vector3(...a),
  as = new T.Vector3(0, 1, 0);
const kern = new Map(),
  kleuren = new Map();
function basis(id, maak) {
  if (!kern.has(id)) kern.set(id, maak());
  return kern.get(id);
}
function rgb(c) {
  if (!kleuren.has(c)) kleuren.set(c, new T.Color(c).toArray());
  return kleuren.get(c);
}
/**
 * Gereedschap om een model uit eenvoudige vormen op te bouwen. `klein` maakt de versie voor in de verte, met minder
 * hoeken. `deel` begint een nieuw onderdeel.
 */
export class Bouw {
  constructor(klein = false) {
    this.klein = klein;
    this.groep = 'basis';
    this.items = [];
    this.matrix = new T.Matrix4();
  }
  deel(s) {
    this.groep = s;
    return this;
  }
  lokaal(p, hoek, teken) {
    const vorige = this.matrix,
      naam = this.groep;
    this.matrix = vorige.clone().multiply(new T.Matrix4().makeRotationY(hoek).setPosition(...p));
    teken(this);
    this.matrix = vorige;
    this.groep = naam;
  }
  stuk(g, kleur, p, s = [1, 1, 1], r = null) {
    if (s.some(q => !(q > 0))) throw new Error('Afmeting in ' + this.groep);
    const q = r?.isQuaternion ? r : new T.Quaternion().setFromEuler(new T.Euler(...(r || [0, 0, 0]), 'YXZ'));
    const M = new T.Matrix4().compose(v(p), q, v(s)).premultiply(this.matrix);
    this.items.push({ naam: this.groep, g, M, kleur });
  }
  blok(c, x, y, z, b, h, d, rot) {
    this.stuk(
      basis('kubus', () => new T.BoxGeometry()),
      c,
      [x, y, z],
      [b, h, d],
      rot
    );
  }
  bol(c, x, y, z, b, h, d, n = 8, r) {
    const m = this.klein ? Math.max(5, n - 3) : n;
    this.stuk(
      basis('bol' + m, () => new T.SphereGeometry(1, m, Math.max(3, Math.floor(m * 0.57)))),
      c,
      [x, y, z],
      [b, h, d],
      r
    );
  }
  /** Buis of kegel van punt a naar punt b. */
  buis(c, a, b, r, n = 7, e = r) {
    const A = v(a),
      B = v(b),
      as2 = B.clone().sub(A),
      l = as2.length();
    if (l < 1e-6) throw Error('Lengte in ' + this.groep);
    const ratio = e / r,
      k = this.klein ? Math.max(4, n - 3) : n;
    this.stuk(
      basis('cil' + k + '_' + ratio, () => new T.CylinderGeometry(ratio, 1, 1, k)),
      c,
      A.lerp(B, 0.5).toArray(),
      [r, l, r],
      new T.Quaternion().setFromUnitVectors(as, as2.normalize())
    );
  }
  /** Rechte balk van punt a naar punt b. */
  lat(c, a, b, breed, dik = breed) {
    const A = v(a),
      B = v(b),
      t = B.clone().sub(A);
    this.stuk(
      basis('kubus', () => new T.BoxGeometry()),
      c,
      A.lerp(B, 0.5).toArray(),
      [breed, t.length(), dik],
      new T.Quaternion().setFromUnitVectors(as, t.normalize())
    );
  }
  lijn(c, pts, r, n = 6) {
    for (let j = 1; j < pts.length; j++) this.buis(c, pts[j - 1], pts[j], r, n);
  }
  ring(c, p, r, d, as = 'x', n = 20, m = 5) {
    const l = this.klein ? Math.max(8, Math.floor(n * 0.65)) : n,
      k = this.klein ? 4 : m;
    this.stuk(
      basis('ring' + [l, k, r, d].join(':'), () => new T.TorusGeometry(r, d, k, l)),
      c,
      p,
      [1, 1, 1],
      as === 'x' ? [0, pi / 2, 0] : as === 'y' ? [pi / 2, 0, 0] : [0, 0, 0]
    );
  }
  // Driehoeken van buiten gezien tegen de klok in. Losse vlakken voor carrosserie, stof en dak.
  vlak(c, ...ps) {
    const a = [];
    for (let j = 2; j < ps.length; j++) a.push(...ps[0], ...ps[j - 1], ...ps[j]);
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(a, 3));
    g.computeVertexNormals();
    this.stuk(g, c, [0, 0, 0]);
  }
  samen(perDeel = false) {
    const m = new Map();
    for (const it of this.items) {
      const n = perDeel ? it.naam : 'vast';
      if (!m.has(n)) m.set(n, []);
      m.get(n).push(it);
    }
    return Object.fromEntries([...m].map(([n, l]) => [n, net(l, n)]));
  }
}
/** Voegt alle stukken samen tot één model met kleur per hoekpunt: één tekenopdracht in plaats van tientallen. */
function net(lijst, naam) {
  let nv = 0,
    ni = 0;
  for (const { g } of lijst) {
    nv += g.attributes.position.count;
    ni += g.index?.count ?? g.attributes.position.count;
  }
  const p = new Float32Array(3 * nv),
    n = new Float32Array(3 * nv),
    c = new Float32Array(3 * nv),
    idx = nv <= 65535 ? new Uint16Array(ni) : new Uint32Array(ni),
    a = new T.Vector3(),
    b = new T.Matrix3();
  let o = 0,
    j = 0;
  for (const { g, M, kleur } of lijst) {
    const count = g.attributes.position.count,
      col = rgb(kleur);
    b.getNormalMatrix(M);
    for (let i = 0; i < count; i++) {
      const off = 3 * (o + i);
      a.fromBufferAttribute(g.attributes.position, i).applyMatrix4(M).toArray(p, off);
      a.fromBufferAttribute(g.attributes.normal, i).applyNormalMatrix(b).toArray(n, off);
      c.set(col, off);
    }
    if (g.index) for (const k of g.index.array) idx[j++] = o + k;
    else for (let i = 0; i < count; i++) idx[j++] = o + i;
    o += count;
  }
  const geo = new T.BufferGeometry();
  geo.name = naam;
  for (const [k, v] of [
    ['position', p],
    ['normal', n],
    ['color', c],
  ])
    geo.setAttribute(k, new T.BufferAttribute(v, 3));
  geo.setIndex(new T.BufferAttribute(idx, 1));
  geo.computeBoundingBox();
  geo.computeBoundingSphere();
  return geo;
}
