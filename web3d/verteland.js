// Bomen, hagen, dorpen en een kerk op het verre land (15.9), tot ruim 4 km. De plekken komen uit verte.pts, gemaakt door
// app3d/verteland.py (daar staat ook de indeling van het bestand). Alles is grof: van ver zie je alleen de vorm. Wat bij een
// tegel hoort, gaat weg zodra die tegel zelf geladen is. Werpt geen schaduw.
import * as T from 'three';

const BLOK = 1500,
  los = (x, z) => {
    const n = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453;
    return n - Math.floor(n);
  };
// muur en dak, in lineair licht
const BAKSTEEN = [
    [0.36, 0.15, 0.09],
    [0.42, 0.2, 0.12],
    [0.55, 0.46, 0.34],
  ],
  PLEISTER = [
    [0.68, 0.58, 0.42],
    [0.72, 0.68, 0.58],
    [0.6, 0.4, 0.24],
  ],
  DAK = [
    [0.33, 0.1, 0.05],
    [0.26, 0.09, 0.06],
    [0.09, 0.085, 0.09],
  ];

class Huizen {
  constructor(muren) {
    Object.assign(this, { muren, p: [], n: [], c: [], i: [] });
  }
  vlak(punten, kleur) {
    const [a, b, d] = punten,
      k = this.p.length / 3,
      u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]],
      v = [d[0] - a[0], d[1] - a[1], d[2] - a[2]],
      n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]],
      L = Math.hypot(...n) || 1;
    for (const q of punten) {
      this.p.push(...q);
      this.n.push(n[0] / L, n[1] / L, n[2] / L);
      this.c.push(...kleur);
    }
    for (let j = 2; j < punten.length; j++) this.i.push(k, k + j - 1, k + j);
  }
  /** Huis met zadeldak; de nok ligt over de lange kant. */
  huis(x, y, z, b, l, h, hoek, stijgt = 0.42, muur, dak) {
    if (b > l) [b, l, hoek] = [l, b, hoek + Math.PI / 2];
    const r = los(x, z);
    muur ||= this.muren[Math.floor(r * 2.99)];
    dak ||= DAK[Math.floor(los(z, x) * 2.6)];
    const co = Math.cos(hoek),
      si = Math.sin(hoek),
      q = (u, v, w) => [x + u * co + w * si, y + v, z - u * si + w * co],
      B = b / 2,
      L = l / 2,
      N = h + Math.min(6, b * stijgt),
      e = 0.35;
    this.vlak([q(-B, 0, L), q(B, 0, L), q(B, h, L), q(0, N, L), q(-B, h, L)], muur);
    this.vlak([q(B, 0, -L), q(-B, 0, -L), q(-B, h, -L), q(0, N, -L), q(B, h, -L)], muur);
    this.vlak([q(B, 0, L), q(B, 0, -L), q(B, h, -L), q(B, h, L)], muur);
    this.vlak([q(-B, 0, -L), q(-B, 0, L), q(-B, h, L), q(-B, h, -L)], muur);
    this.vlak([q(B + e, h - e, L + e), q(B + e, h - e, -L - e), q(0, N, -L - e), q(0, N, L + e)], dak);
    this.vlak([q(-B - e, h - e, -L - e), q(-B - e, h - e, L + e), q(0, N, L + e), q(0, N, -L - e)], dak);
  }
  kerk(x, y, z, m, hoek) {
    const steen = this.muren[0],
      co = Math.cos(hoek),
      si = Math.sin(hoek),
      ver = 15 * m;
    this.huis(x, y, z, 11 * m, 26 * m, 9 * m, hoek, 0.75, steen, DAK[2]);
    const tx = x + ver * si,
      tz = z + ver * co,
      t = 3.2 * m,
      q = (u, v, w) => [tx + u * co + w * si, y + v, tz - u * si + w * co],
      H = 23 * m,
      hoeken = [
        [-t, t],
        [t, t],
        [t, -t],
        [-t, -t],
      ];
    hoeken.forEach(([a, b], k) => {
      const [c, d] = hoeken[(k + 1) % 4];
      this.vlak([q(a, 0, b), q(c, 0, d), q(c, H, d), q(a, H, b)], steen);
      this.vlak([q(a * 1.1, H, b * 1.1), q(c * 1.1, H, d * 1.1), q(0, H + 15 * m, 0)], DAK[2]);
    });
  }
  mesh(mat) {
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new T.Float32BufferAttribute(this.n, 3));
    g.setAttribute('color', new T.Float32BufferAttribute(this.c, 3));
    g.setIndex(this.i);
    g.computeBoundingSphere();
    return new T.Mesh(g, mat);
  }
}

/**
 * url: verte.pts. boom(naald, x, z) -> { geo, mat } van een platte boom (woodland.js). tegel: grootte van een tegel.
 * ver: hoe ver in meters; dicht: deel van de bomen dat getekend wordt.
 */
export async function maakVerteland({ url, boom, tegel, baksteen, ver = 1e9, dicht = 1 }) {
  const r = await fetch(url);
  if (!r.ok) return null;
  const d = new Float32Array(await r.arrayBuffer()),
    groep = new T.Group(),
    blokken = new Map(),
    muren = baksteen ? BAKSTEEN : PLEISTER;
  groep.name = 'Verre aankleding';
  for (let i = 0; i < d.length; i += 8) {
    const binnen = d[i] >= 10,
      soort = d[i] % 10,
      x = d[i + 1],
      z = d[i + 3];
    if (soort < 2 && los(x, z) > dicht) continue;
    const m = binnen ? tegel : BLOK,
      key = (binnen ? 't' : 'b') + Math.floor(x / m) + '_' + Math.floor(z / m);
    if (!blokken.has(key)) blokken.set(key, { bomen: new Map(), huizen: null });
    const b = blokken.get(key);
    if (soort < 2) {
      const v = boom(soort === 1, x, z);
      if (!v) continue;
      if (!b.bomen.has(v)) b.bomen.set(v, []);
      b.bomen.get(v).push(i);
    } else {
      b.huizen ||= new Huizen(muren);
      if (soort === 2) b.huizen.huis(x, d[i + 2], z, d[i + 4], d[i + 5], d[i + 6], d[i + 7]);
      else b.huizen.kerk(x, d[i + 2], z, d[i + 4], d[i + 7]);
    }
  }
  const mat = new T.MeshLambertMaterial({ vertexColors: true }),
    pos = new T.Vector3(),
    maat = new T.Vector3(),
    draai = new T.Quaternion(),
    op = new T.Vector3(0, 1, 0),
    M = new T.Matrix4(),
    deel = [];
  for (const [key, b] of blokken) {
    const g = new T.Group();
    for (const [v, rij] of b.bomen) {
      const im = new T.InstancedMesh(v.geo, v.mat, rij.length);
      rij.forEach((i, k) => {
        const s = d[i + 4];
        pos.set(d[i + 1], d[i + 2], d[i + 3]);
        draai.setFromAxisAngle(op, los(d[i + 3], d[i + 1]) * 6.28);
        maat.set(s * d[i + 5], s, s * d[i + 5]);
        im.setMatrixAt(k, M.compose(pos, draai, maat));
      });
      im.computeBoundingSphere();
      g.add(im);
    }
    if (b.huizen) g.add(b.huizen.mesh(mat));
    g.traverse(o => {
      o.matrixAutoUpdate = false;
      o.castShadow = o.receiveShadow = false;
    });
    const [i, j] = key.slice(1).split('_').map(Number),
      m = key[0] === 't' ? tegel : BLOK;
    deel.push({ g, tegel: key[0] === 't' ? key.slice(1) : null, x: (i + 0.5) * m, z: (j + 0.5) * m, half: m * 0.71 });
    groep.add(g);
  }
  return {
    groep,
    /** Wat is er te zien vanaf (x, z)? klaar(id) = staat die tegel er zelf al? */
    kijk(x, z, klaar) {
      for (const q of deel) q.g.visible = Math.hypot(q.x - x, q.z - z) - q.half < ver && !(q.tegel && klaar(q.tegel));
    },
    stand: () => ({ blokken: deel.length, zichtbaar: deel.filter(q => q.g.visible).length, dingen: d.length / 8 }),
    /** Tot hoe ver er bomen en dorpen staan; de regelaar kan dit tijdens de rit verlagen. */
    zetVer(m) {
      ver = m;
    },
    weg() {
      groep.removeFromParent();
      groep.traverse(o => {
        if (o.isInstancedMesh) o.dispose();
        else if (o.isMesh) {
          o.geometry.dispose();
          o.dispatchEvent({ type: 'dispose' }); // anders houdt three.js zijn tekengegevens vast (zie afmelden in world3d.js)
        }
      });
      mat.dispose();
    },
  };
}
