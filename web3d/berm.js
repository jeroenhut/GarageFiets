// Wilde berm (15.0): bloemen in vlekken, hoge pluimen en een houten hek of draad langs de wei. Hoort bij de stijl 'late
// middag' (docs/STIJL.md, stap 2). Alles ontstaat in de speler, dus bestaande werelden krijgen het vanzelf.
// De route is verdeeld in stroken van 6 m. Elke strook heeft vaste plekken in de geheugenblokken op de videokaart en een
// eigen zaad: rijdt de fietser door, dan wordt alleen de nieuwe strook uitgerekend en verspringt er nooit iets.
import * as T from 'three';
import { MIDDEN } from './lagen.js';
import { bermVlekken, streekOp, strekenVan } from './biome.js';

const STROOK = 6,
  ACHTER = 3,
  VOOR = 17,
  N = ACHTER + VOOR,
  TAU = Math.PI * 2;
function toeval(zaad) {
  let a = zaad | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ------------------------------------------------------------------ planten
const BLADGROEN = [0x5f7a2c, 0x748a36, 0x55702a, 0x8a9440];
/** soort: vorm. eigen: [blad, bloei] voor een plant uit streken.js, anders de vaste kleuren van die vorm. */
function plant(soort, eigen) {
  const pos = [],
    rgb = [],
    r = toeval(soort.length * 977 + soort.charCodeAt(0)),
    kies = a => new T.Color(a[Math.floor(r() * a.length)]),
    tinten = k => [0.88, 1, 1.12].map(f => new T.Color('#' + k).multiplyScalar(f)),
    GROEN = eigen ? tinten(eigen[0]) : BLADGROEN,
    BLOEI = eigen && tinten(eigen[1]);
  // zelf donker van kleur: in de lage zon wordt een klaproos anders roze in plaats van rood
  const punt = (p, c, f) => {
    pos.push(...p);
    f *= soort === 'pluim' ? 0.55 : 0.62;
    rgb.push(c.r * f, c.g * f, c.b * f);
  };
  // onderkant donkerder: tussen de sprieten komt weinig licht
  const vlak = (a, b, c, k, f = [0.75, 0.75, 1.1]) => {
    punt(a, k, f[0]);
    punt(b, k, f[1]);
    punt(c, k, f[2]);
  };
  const steel = (x, z, dx, dz, h, dik, k) => {
    const a = r() * TAU,
      u = Math.cos(a) * dik,
      v = Math.sin(a) * dik;
    vlak([x - u, -0.05, z - v], [x + u, -0.05, z + v], [x + dx, h, z + dz], k, [0.45, 0.45, 0.95]);
  };
  const blad = (x, z, h, l, k) => {
    const a = r() * TAU,
      dx = Math.cos(a) * l,
      dz = Math.sin(a) * l;
    vlak(
      [x - dz * 0.13, -0.03, z + dx * 0.13],
      [x + dz * 0.13, -0.03, z - dx * 0.13],
      [x + dx, h, z + dz],
      k,
      [0.45, 0.45, 1.05]
    );
  };
  const rond = (x, y, z, s, k, n, hol, hart) => {
    // bloem van n blaadjes; hol > 0 = kelk omhoog
    const a0 = r() * TAU;
    for (let i = 0; i < n; i++) {
      const a = a0 + (i * TAU) / n,
        b = a0 + ((i + 1) * TAU) / n;
      vlak(
        [x, y, z],
        [x + Math.cos(a) * s, y + hol * s, z + Math.sin(a) * s],
        [x + Math.cos(b) * s, y + hol * s, z + Math.sin(b) * s],
        k,
        [hart, 1.05, i % 2 ? 0.92 : 1.12]
      );
    }
  };
  const verspreid = n =>
    Array.from({ length: n }, () => {
      const a = r() * TAU,
        d = Math.sqrt(r()) * 0.36;
      return [Math.cos(a) * d, Math.sin(a) * d];
    });
  if (soort.startsWith('aar')) {
    // hoge bloemaren (lupine, wederik, vingerhoedskruid)
    const verf =
      BLOEI || (soort === 'aarpaars' ? [0x7a4bc0, 0x9a62d0, 0x5f46b4] : [0xc9244e, 0xe0406a, 0xb01c5c, 0xd8305a]);
    for (const [x, z] of verspreid(4)) {
      const h = 0.72 + r() * 0.42,
        dx = (r() - 0.5) * 0.14,
        dz = (r() - 0.5) * 0.14,
        k = kies(verf);
      steel(x, z, dx, dz, h, 0.014, kies(GROEN));
      for (let i = 0; i < 7; i++) {
        const t = 0.4 + (0.6 * i) / 6,
          s = 0.066 * (1.12 - t * 0.85) + 0.008,
          a0 = r() * TAU;
        for (let j = 0; j < 3; j++) {
          const a = a0 + (j * TAU) / 3,
            cx = x + dx * t,
            cz = z + dz * t,
            y = h * t;
          vlak(
            [cx - Math.sin(a) * s * 0.7, y - 0.012, cz + Math.cos(a) * s * 0.7],
            [cx + Math.sin(a) * s * 0.7, y - 0.012, cz - Math.cos(a) * s * 0.7],
            [cx + Math.cos(a) * s * 1.5, y + 0.055, cz + Math.sin(a) * s * 1.5],
            k,
            [0.7, 0.7, 1.25]
          );
        }
      }
      for (let i = 0; i < 3; i++) blad(x, z, 0.16 + r() * 0.2, 0.2 + r() * 0.12, kies(GROEN));
    }
  } else if (soort === 'klaproos' || soort === 'korenbloem' || soort === 'boterbloem') {
    const verf =
      BLOEI ||
      {
        klaproos: [0xd9321c, 0xe8452a, 0xc6261a],
        korenbloem: [0x3f63d6, 0x5a7ae6, 0x4a55c8],
        boterbloem: [0xf2c21a, 0xf7d23c, 0xe8b010],
      }[soort];
    const s = { klaproos: 0.062, korenbloem: 0.043, boterbloem: 0.036 }[soort];
    for (const [x, z] of verspreid(soort === 'boterbloem' ? 9 : 6)) {
      const h = 0.34 + r() * 0.3,
        dx = (r() - 0.5) * 0.16,
        dz = (r() - 0.5) * 0.16;
      steel(x, z, dx, dz, h, 0.007, kies(GROEN));
      rond(x + dx, h, z + dz, s * (0.8 + r() * 0.5), kies(verf), 5, 0.45, soort === 'boterbloem' ? 0.9 : 0.4);
    }
    for (const [x, z] of verspreid(7)) blad(x, z, 0.14 + r() * 0.2, 0.12, kies(GROEN));
  } else if (soort === 'margriet') {
    for (const [x, z] of verspreid(7)) {
      const h = 0.3 + r() * 0.3,
        dx = (r() - 0.5) * 0.12,
        dz = (r() - 0.5) * 0.12;
      steel(x, z, dx, dz, h, 0.006, kies(GROEN));
      rond(x + dx, h, z + dz, 0.05 + r() * 0.015, BLOEI ? kies(BLOEI) : new T.Color(0xf6f1e6), 7, 0.1, 0.95);
      rond(x + dx, h + 0.012, z + dz, 0.019, new T.Color(0xeab21c), 4, -0.1, 1.1);
    }
    for (const [x, z] of verspreid(6)) blad(x, z, 0.12 + r() * 0.16, 0.1, kies(GROEN));
  } else if (soort === 'scherm') {
    // fluitenkruid: witte schermen op lange stelen
    for (const [x, z] of verspreid(3)) {
      const h = 0.75 + r() * 0.35,
        dx = (r() - 0.5) * 0.1,
        dz = (r() - 0.5) * 0.1;
      steel(x, z, dx, dz, h, 0.01, kies(GROEN));
      for (let i = 0; i < 6; i++) {
        const a = (i * TAU) / 6 + r(),
          d = i ? 0.1 + r() * 0.05 : 0;
        rond(
          x + dx + Math.cos(a) * d,
          h - d * 0.3 + 0.02,
          z + dz + Math.sin(a) * d,
          0.045 + r() * 0.012,
          BLOEI ? kies(BLOEI) : new T.Color(0xf4f0dd),
          4,
          0.12,
          0.85
        );
      }
      for (let i = 0; i < 4; i++) blad(x, z, 0.2 + r() * 0.3, 0.24, kies(GROEN));
    }
  } else {
    // pluimgras: lange halmen met een lichte pluim
    for (const [x, z] of verspreid(12)) {
      const h = 0.62 + r() * 0.5,
        a = r() * TAU,
        l = 0.1 + r() * 0.2,
        dx = Math.cos(a) * l,
        dz = Math.sin(a) * l;
      steel(x, z, dx, dz, h, 0.008, kies([0x9a9248, 0x8b8a3e, 0xb0a052]));
      const k = kies(BLOEI || [0xd8c080, 0xc9ad68, 0xe2cf98]),
        s = 0.018 + r() * 0.012;
      vlak(
        [x + dx * 0.72 - dz * s * 4, h * 0.76, z + dz * 0.72 + dx * s * 4],
        [x + dx * 0.72 + dz * s * 4, h * 0.76, z + dz * 0.72 - dx * s * 4],
        [x + dx * 1.18, h * 1.1, z + dz * 1.18],
        k,
        [0.8, 0.8, 1.2]
      );
    }
    for (const [x, z] of verspreid(8))
      blad(x, z, 0.35 + r() * 0.3, 0.18, kies(eigen ? GROEN : [0x7c8436, 0x8f8f42, 0x6a7a30]));
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new T.Float32BufferAttribute(rgb, 3));
  g.setAttribute(
    'normal',
    new T.Float32BufferAttribute(
      pos.map((_, i) => (i % 3 === 1 ? 1 : 0)),
      3
    )
  );
  return g;
}
// Welke bloemen staan bij elkaar? [kans, dichtheid, soorten met aandeel]
const VLEKKEN = {
  lente: [
    [0.3, 1, { scherm: 5, boterbloem: 3, pluim: 1 }],
    [0.25, 0.9, { boterbloem: 5, margriet: 3 }],
    [0.1, 0.8, { aarpaars: 4, margriet: 2 }],
    [0.35, 0.5, { pluim: 5, boterbloem: 1 }],
  ],
  // vooral gras met margriet, boterbloem en schermbloemen; lupines en wilgenroosjes zijn een uitzondering (15.5)
  zomer: [
    [0.05, 0.8, { aarrood: 4, pluim: 3 }],
    [0.03, 0.8, { aarpaars: 4, margriet: 2 }],
    [0.12, 0.8, { klaproos: 5, margriet: 3, korenbloem: 2, pluim: 2 }],
    [0.18, 0.8, { margriet: 6, boterbloem: 3, pluim: 2 }],
    [0.2, 0.8, { scherm: 5, pluim: 3 }],
    [0.42, 0.6, { pluim: 6, boterbloem: 2, margriet: 1 }],
  ],
  herfst: [
    [0.7, 0.7, { pluim: 1 }],
    [0.3, 0.3, { pluim: 5, margriet: 1 }],
  ],
  winter: [[1, 0.25, { pluim: 1 }]],
};
const SOORTEN = ['aarrood', 'aarpaars', 'klaproos', 'korenbloem', 'boterbloem', 'margriet', 'scherm', 'pluim'],
  PLEK = 34; // plekken per soort en strook
const vlekken = new Map();
function vlekkenVan(streek, seizoen) {
  if (!vlekken.has(streek)) vlekken.set(streek, {});
  return (vlekken.get(streek)[seizoen] ||= bermVlekken(streek, seizoen));
}
const kiesUit = (lijst, q) => {
  let som = 0;
  for (const rij of lijst) if (q < (som += rij[0])) return rij;
  return lijst.at(-1);
};

// ------------------------------------------------------------------ hek
const VAK = 3, // m tussen twee palen
  VAKKEN = (STROOK / VAK) * 2; // links en rechts
function balk(delen) {
  const g = [];
  for (const [w, h, d, x, y, z, kleur] of delen) {
    const b = new T.BoxGeometry(w, h, d).translate(x, y, z).toNonIndexed(),
      c = new T.Color(kleur),
      n = b.attributes.position.count,
      a = new Float32Array(n * 3);
    for (let i = 0; i < n; i++)
      a.set(
        [c.r, c.g, c.b].map(v => v * (0.86 + 0.28 * ((i * 7) % 5) * 0.25)),
        i * 3
      );
    b.setAttribute('color', new T.BufferAttribute(a, 3));
    b.deleteAttribute('uv');
    g.push(b);
  }
  const uit = new T.BufferGeometry();
  for (const k of ['position', 'normal', 'color'])
    uit.setAttribute(
      k,
      new T.Float32BufferAttribute(
        g.flatMap(b => [...b.attributes[k].array]),
        3
      )
    );
  return uit;
}

/**
 * Maakt de bloemenberm en het hek langs de weg. `update(d, omgeving)` legt ze rond de fietser; alles heeft een vaste
 * plek langs de route en verspringt dus niet.
 */
export function wildeBerm(scene, buigzaam) {
  const groep = new T.Group();
  groep.name = 'Wilde berm';
  const maak = (geo, mat, per, schaduw) => {
    const m = new T.InstancedMesh(geo, mat, N * per);
    m.frustumCulled = false;
    m.receiveShadow = true;
    m.castShadow = schaduw;
    m.layers.set(MIDDEN);
    m.instanceMatrix.array.fill(0);
    groep.add(m);
    return m;
  };
  const verf = buigzaam(new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide })),
    hout = new T.MeshLambertMaterial({ vertexColors: true });
  // Per wereld staan alleen de planten van die streek aan. Een eenmaal gemaakte plant blijft klaarstaan.
  const bloem = {},
    maat = {},
    GEWOON = {
      aarrood: 0.93,
      aarpaars: 0.93,
      klaproos: 0.5,
      korenbloem: 0.5,
      boterbloem: 0.5,
      margriet: 0.46,
      scherm: 0.94,
    };
  let actief = SOORTEN;
  function planten(W) {
    const rijen = strekenVan(W).flatMap(s => s.berm);
    actief = rijen.length ? [...new Set(rijen.map(p => p[0]))] : SOORTEN;
    for (const [naam, , vorm, , laag, hoog, blad, bloei] of rijen) {
      if (bloem[naam]) continue;
      bloem[naam] = maak(plant(vorm, [blad, bloei]), verf, PLEK, false);
      maat[naam] = Math.min(1.7, Math.max(0.36, (laag + hoog) / 2 / (GEWOON[vorm] || 0.95)));
    }
    if (!rijen.length) for (const s of SOORTEN) bloem[s] ||= maak(plant(s), verf, PLEK, false);
    for (const [k, m] of Object.entries(bloem)) m.visible = actief.includes(k);
  }
  const hek = {
    paal: maak(balk([[0.13, 1.3, 0.13, 0, 0.5, 0, 0x6e5440]]), hout, VAKKEN, true),
    lat: maak(
      balk([
        [1, 0.1, 0.055, 0.5, 0.92, 0.07, 0x7c6048],
        [1, 0.1, 0.055, 0.5, 0.5, 0.07, 0x745942],
      ]),
      hout,
      VAKKEN,
      true
    ),
    stok: maak(balk([[0.075, 1.2, 0.075, 0, 0.45, 0, 0x857563]]), hout, VAKKEN, true),
    draad: maak(
      balk([
        [1, 0.012, 0.012, 0.5, 0.96, 0.04, 0x9a958c],
        [1, 0.012, 0.012, 0.5, 0.68, 0.04, 0x9a958c],
        [1, 0.012, 0.012, 0.5, 0.4, 0.04, 0x9a958c],
      ]),
      hout,
      VAKKEN,
      false
    ),
  };
  scene.add(groep);
  const slots = new Int32Array(N).fill(-1e9),
    gaten = new Uint8Array(N),
    o = new T.Object3D(),
    op = new T.Vector3(0, 1, 0),
    n3 = new T.Vector3(),
    q3 = new T.Quaternion();
  let wereld = null,
    tegels = -1,
    hoeveel = -1,
    totaal = 0;
  const tel = new Int32Array(N);

  function strook(slot, s, env) {
    const { W, posAt, widthAt, heightAt, onRoad, onSideRoad, season, amount } = env,
      stad = d => W.road.urban?.[Math.min(W.road.urban.length - 1, Math.max(0, Math.floor(d / 20)))] === 1,
      streek = streekOp(W, (s * STROOK) / W.length, posAt(Math.min(W.length, Math.max(0, s * STROOK))).y),
      lijst = streek ? vlekkenVan(streek, season) : VLEKKEN[season] || VLEKKEN.zomer;
    const gezet = Object.fromEntries([...actief, ...Object.keys(hek)].map(k => [k, 0]));
    gaten[slot] = 0;
    const zet = (mesh, soort, per) => {
      if (gezet[soort] >= per) return;
      o.updateMatrix();
      mesh.setMatrixAt(slot * per + gezet[soort]++, o.matrix);
    };
    const r = toeval(Math.imul(s, 73856093) ^ 0x51ed27);
    const pogingen = Math.round(150 * amount);
    for (let i = 0; i < pogingen; i++) {
      const dd = s * STROOK + r() * STROOK,
        kant = r() < 0.5 ? -1 : 1,
        q = r(),
        r1 = r(),
        r2 = r(),
        r3 = r();
      if (dd < 0 || dd > W.length || stad(dd)) continue;
      // vlek: een stuk van 9 tot 13 m aan één kant van de weg met zijn eigen bloemen; de grens loopt schuin
      const vr = toeval(Math.imul(Math.floor((dd + 2.5 * Math.sin(q * 5)) / 11), 19349663) ^ (kant * 7919)),
        [, dicht, mengsel] = kiesUit(lijst, vr());
      if (r1 > dicht) continue;
      const p = posAt(dd),
        uit = 0.45 + Math.pow(q, 1.35) * (5.5 + 3 * vr()),
        lat = kant * (widthAt(W, dd) / 2 + uit),
        x = p.x + Math.cos(p.h) * lat,
        z = p.z + Math.sin(p.h) * lat,
        h = heightAt(x, z);
      if (!h) gaten[slot] = 1;
      if (!h?.green || h.wood || h.g - h.r > 0.235 || onRoad(x, z, 0.35) || onSideRoad(x, z, 0.45)) continue;
      // binnen de vlek pollen en open plekken
      if (Math.sin(x * 0.9 + z * 0.55) + Math.sin(z * 1.3 - x * 0.7) < -0.55) continue;
      const som = Object.values(mengsel).reduce((a, b) => a + b, 0);
      let t = r2 * som,
        soort = streek ? Object.keys(mengsel)[0] : 'pluim';
      for (const [k, v] of Object.entries(mengsel))
        if ((t -= v) < 0) {
          soort = k;
          break;
        }
      const m = (0.72 + 0.5 * r3) * (uit < 0.9 ? 0.7 : 1) * (maat[soort] || 1);
      o.position.set(x, h.y, z);
      n3.set(h.nx, 1.6, h.nz).normalize();
      o.quaternion.setFromUnitVectors(op, n3).multiply(q3.setFromAxisAngle(op, r1 * 40));
      const br = 1.1 * Math.max(m, 0.55); // een laag plantje is niet ook nog smal
      o.scale.set(br, m, br);
      zet(bloem[soort], soort, PLEK);
    }
    // hek: stukken van 96 m, aan één kant tegelijk, op 4,6 m van de weg. Nooit in het bos, het dorp of over een zijweg
    for (const kant of [-1, 1])
      for (let v = 0; v < STROOK / VAK; v++) {
        const d0 = s * STROOK + v * VAK,
          deel = Math.floor((d0 + kant * 41) / 96),
          hr = toeval(Math.imul(deel, 83492791) ^ (kant * 104729)),
          welk = hr();
        if (d0 < 0 || d0 + VAK > W.length || welk > 0.46 || stad(d0) || stad(d0 + VAK)) continue;
        const hoek = d => {
          const p = posAt(d),
            lat = kant * (widthAt(W, d) / 2 + 4.6),
            x = p.x + Math.cos(p.h) * lat,
            z = p.z + Math.sin(p.h) * lat,
            h = heightAt(x, z);
          if (!h) gaten[slot] = 1;
          if (h && Math.abs(h.y - p.y) > 1.3) return null; // onder aan een muur of hoog op een talud staat geen hek langs de weg
          return h && h.green && !h.wood && h.g - h.r < 0.235 && !onRoad(x, z, 2) && !onSideRoad(x, z, 1.4)
            ? [x, h.y, z]
            : null;
        };
        const a = hoek(d0),
          b = hoek(d0 + VAK);
        if (!a) continue;
        const [paal, lat] = welk < 0.3 ? ['paal', 'lat'] : ['stok', 'draad'];
        o.position.set(...a);
        o.rotation.set((hr() - 0.5) * 0.05, b ? Math.atan2(-(b[2] - a[2]), b[0] - a[0]) : 0, 0, 'YXZ');
        o.scale.setScalar(1);
        zet(hek[paal], paal, VAKKEN);
        if (!b) continue;
        const lang = Math.hypot(b[0] - a[0], b[2] - a[2]);
        if (lang < 1 || lang > 5 || Math.abs(b[1] - a[1]) > 0.35 * lang) continue;
        o.rotation.set(0, Math.atan2(-(b[2] - a[2]), b[0] - a[0]), Math.atan2(b[1] - a[1], lang), 'YXZ');
        o.scale.set(Math.hypot(lang, b[1] - a[1]), 1, 1);
        zet(hek[lat], lat, VAKKEN);
      }
    // wat over is van de vorige strook wissen, en alleen dit stukje versturen
    let som = 0;
    for (const [namen, bron, per] of [
      [actief, bloem, PLEK],
      [Object.keys(hek), hek, VAKKEN],
    ])
      for (const k of namen) {
        const a = bron[k].instanceMatrix,
          van = slot * per * 16;
        a.array.fill(0, van + gezet[k] * 16, van + per * 16);
        a.addUpdateRange(van, per * 16);
        a.needsUpdate = true;
        som += gezet[k];
      }
    totaal += som - tel[slot];
    tel[slot] = som;
  }
  return {
    groep,
    vergeet(d) {
      for (let i = 0; i < N; i++) if ((slots[i] + 1) * STROOK > d) slots[i] = -1e9;
    },
    update(d, env) {
      const nu = Math.floor(d / STROOK);
      if (wereld !== env.W || hoeveel !== env.amount) {
        slots.fill(-1e9);
        if (wereld !== env.W) planten(env.W);
        wereld = env.W;
        hoeveel = env.amount;
      } else if (tegels !== env.tiles) for (let i = 0; i < N; i++) if (gaten[i]) slots[i] = -1e9;
      tegels = env.tiles;
      let werk = 0;
      for (let s = nu - ACHTER; s < nu + VOOR; s++) {
        const slot = ((s % N) + N) % N;
        if (slots[slot] === s) continue;
        // hooguit één verre strook per beeld; vlak voor de fietser meteen
        if (s > nu + 5 && werk) break;
        strook(slot, s, env);
        slots[slot] = s;
        werk++;
      }
    },
    stand: () => totaal,
  };
}
