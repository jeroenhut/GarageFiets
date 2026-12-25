// Sfeer langs de route (15.0): luchtballonnen, zwermen vogels, een kudde achter het hek, rook uit schoorstenen, en publiek
// met dranghekken, spandoeken en tekst op de weg bij de toppen en de finish. Hoort bij docs/STIJL.md, stap 6.
// Alles ontstaat in de speler. Alleen de schoorstenen (inst.rook) komen uit een nieuw gebouwde wereld. Namen en teksten
// zijn van onszelf; er staan geen merken op.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { levenStand, laadModellen, Soort } from './leven.js';
import { Bundel } from './bundel.js';
import { vindKlimmen } from './klim.js';
import { MIDDEN } from './lagen.js';

const TAU = Math.PI * 2,
  pack = new URL('./packs/europa/models/', import.meta.url).href;
function toeval(zaad) {
  let a = zaad | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const o = new T.Object3D(),
  NUL = new T.Matrix4().makeScale(0, 0, 0),
  kleurig = () => new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide });

// ------------------------------------------------------------------ ballonnen
const DOEK = [
  [0xd8452e, 0xf6efe0, 0xe3a92f],
  [0x2f6fae, 0xf6efe0, 0x9dab45],
  [0xe3a92f, 0xb8432f, 0x33263f],
];
function ballon([a, b, c]) {
  // omwenteling van een druppelvorm in twaalf banen, met een band om het midden; mand eronder
  const vorm = [
    [0.0, 1.0],
    [0.28, 0.97],
    [0.55, 0.86],
    [0.74, 0.68],
    [0.8, 0.48],
    [0.72, 0.27],
    [0.52, 0.1],
    [0.3, -0.06],
    [0.16, -0.16],
  ];
  const p = [],
    k = [],
    banen = 12,
    stap = 2,
    K = [a, b, c].map(h => new T.Color(h));
  for (let s = 0; s < banen * stap; s++)
    for (let i = 0; i < vorm.length - 1; i++) {
      const h0 = (s / (banen * stap)) * TAU,
        h1 = ((s + 1) / (banen * stap)) * TAU,
        q = ([r, y], h) => [Math.cos(h) * r * 11, y * 13, Math.sin(h) * r * 11];
      const kl = i === 3 ? K[2] : K[Math.floor(s / stap) % 2];
      for (const v of [
        q(vorm[i], h0),
        q(vorm[i + 1], h0),
        q(vorm[i + 1], h1),
        q(vorm[i], h0),
        q(vorm[i + 1], h1),
        q(vorm[i], h1),
      ]) {
        p.push(...v);
        k.push(kl.r, kl.g, kl.b);
      }
    }
  const doos = (w, h, d, x, y, z, hex) => {
    const g = new T.BoxGeometry(w, h, d).toNonIndexed(),
      kl = new T.Color(hex);
    for (let i = 0; i < g.attributes.position.count; i++) {
      p.push(g.attributes.position.getX(i) + x, g.attributes.position.getY(i) + y, g.attributes.position.getZ(i) + z);
      k.push(kl.r, kl.g, kl.b);
    }
  };
  doos(1.5, 1.1, 1.5, 0, -6.4, 0, 0x7a5230);
  for (const x of [-0.7, 0.7]) for (const z of [-0.7, 0.7]) doos(0.05, 3.9, 0.05, x * 1.4, -4, z * 1.4, 0x3a3029);
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  g.setAttribute('color', new T.Float32BufferAttribute(k, 3));
  g.computeVertexNormals();
  return g;
}

// ------------------------------------------------------------------ teksten op doek en asfalt
function doekTekst(tekst, achter, voor, w = 768, h = 160, verf = false) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const x = c.getContext('2d');
  if (!verf) {
    x.fillStyle = achter;
    x.fillRect(0, 0, w, h);
    x.fillStyle = voor;
    x.fillRect(0, h - 12, w, 12);
  }
  x.fillStyle = voor;
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  let maat = h * (verf ? 0.92 : 0.66);
  x.font = `800 ${maat}px Overpass, sans-serif`;
  const breed = x.measureText(tekst).width;
  if (breed > w * 0.94) x.font = `800 ${(maat *= (w * 0.94) / breed)}px Overpass, sans-serif`;
  x.fillText(tekst, w / 2, h / 2 + maat * 0.06);
  if (verf) {
    // met de roller op ruw asfalt: gaatjes en rafels
    x.globalCompositeOperation = 'destination-out';
    const r = toeval(tekst.length * 71);
    for (let i = 0; i < 2600; i++) {
      x.globalAlpha = 0.25 + r() * 0.6;
      x.fillRect(r() * w, r() * h, 1 + r() * 5, 1 + r() * 3);
    }
  }
  const t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
const SPANDOEK = [
  ['KOM OP!', '#b8432f', '#fbf0da'],
  ['GARAGEFIETS', '#33263f', '#e3a92f'],
  ['NOG EVEN', '#e3a92f', '#23170a'],
  ['TOPPER', '#35735c', '#fbf0da'],
];
const VERF = ['HUP HUP', 'BIJNA', 'TRAPPEN!', 'HOP HOP', 'NIET LOSSEN'];

// Waar staat publiek? Op de top van de zwaarste klimmen (of van de intervallen bij een training) en bij de finish.
function plekken(W) {
  const uit = [],
    R = W.route,
    s = R.step,
    n = R.y.length;
  if (W.rit) {
    const gezien = new Set();
    for (const b of W.rit.blokken)
      if (b.soort === 'interval' && !gezien.has(b.naam) && gezien.size < 4) {
        gezien.add(b.naam);
        uit.push({ d: b.tot, zwaar: true });
      }
  } else {
    // dezelfde klimmen als op het klimbord; hooguit drie, de zwaarste eerst
    const dist = [],
      ele = [];
    for (let i = 0; i < n; i += Math.max(1, Math.round(10 / s))) (dist.push(i * s), ele.push(R.y[i]));
    vindKlimmen({ dist, ele }, W)
      .sort((a, b) => b.hoogte ** 2 / (b.tot - b.van) - a.hoogte ** 2 / (a.tot - a.van))
      .slice(0, 3)
      .forEach(k => uit.push({ d: k.tot, zwaar: true }));
  }
  const eind = W.length - 4;
  if (W.length > 900 && uit.every(u => Math.abs(u.d - eind) > 160)) uit.push({ d: eind, finish: true });
  else uit.forEach(u => Math.abs(u.d - eind) <= 160 && (u.finish = true));
  return uit;
}

let sfeer = null;
export function ruimSfeer(scene) {
  if (!sfeer) return;
  scene.remove(sfeer.groep);
  sfeer.bundel?.weg();
  sfeer.groep.traverse(q => {
    if (q.isInstancedMesh) q.dispose();
    else if (q.isMesh) {
      q.geometry.dispose();
      q.dispatchEvent({ type: 'dispose' });
    }
  });
  sfeer = null;
}
export async function zetSfeer(scene, W, env) {
  ruimSfeer(scene);
  if (levenStand() === 'uit') return;
  const groep = new T.Group();
  groep.name = 'sfeer';
  const mijn = (sfeer = { groep, W, t: 0, rook: [], rookAt: 0 });
  scene.add(groep);
  const vast = (geo, mat, n, schaduw = false) => {
    const m = new T.InstancedMesh(geo, mat, n);
    m.frustumCulled = false;
    m.castShadow = schaduw;
    m.receiveShadow = true;
    m.layers.set(MIDDEN);
    for (let i = 0; i < n; i++) m.setMatrixAt(i, NUL);
    groep.add(m);
    return m;
  };
  // --- ballonnen: één per twee kilometer route, schuin naast de weg
  mijn.ballon = DOEK.map((d, i) => {
    const m = new T.Mesh(ballon(d), kleurig());
    m.visible = false;
    m.userData.fase = i * 2.1;
    groep.add(m);
    return m;
  });
  // --- vogels: per vleugel een InstancedMesh, twee zwermen
  const veer = new T.BufferGeometry();
  veer.setAttribute(
    'position',
    new T.Float32BufferAttribute(
      [0, 0, 0.16, 0, 0, -0.14, 0.46, 0.02, 0.02, 0, 0, 0.16, 0.46, 0.02, 0.02, 0, 0, 0.4],
      3
    )
  );
  veer.computeVertexNormals();
  const zwart = new T.MeshBasicMaterial({ color: 0x2b2633, side: T.DoubleSide });
  mijn.vogels = Array.from({ length: 26 }, (_, i) => {
    const r = toeval(i * 91 + 5);
    return { zwerm: i % 2, x: r() * 9 - 4.5, y: r() * 4, z: r() * 9 - 4.5, f: r() * TAU, v: 7 + r() * 2.4 };
  });
  mijn.vleugel = [vast(veer, zwart, 26), vast(veer, zwart, 26)];
  // --- rook: zachte bolletjes, altijd naar de camera gekeerd
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d'),
    g = x.createRadialGradient(32, 32, 2, 32, 32, 31);
  g.addColorStop(0, 'rgba(255,255,255,.55)');
  g.addColorStop(0.5, 'rgba(255,255,255,.24)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 64, 64);
  mijn.rookMat = new T.MeshBasicMaterial({
    map: new T.CanvasTexture(c),
    transparent: true,
    depthWrite: false,
    color: 0xd9cfcf,
    opacity: 0.85,
  });
  mijn.pluim = vast(new T.PlaneGeometry(1, 1), mijn.rookMat, 72);
  mijn.pluim.receiveShadow = false;
  // --- publiek: plekken, hekken, doeken en tekst op de weg
  mijn.plek = plekken(W).map((p, i) => ({ ...p, i, klaar: false }));
  const n = mijn.plek.length;
  if (n) {
    const buis = [];
    const staaf = (w, h, d, px, py, pz) => buis.push(new T.BoxGeometry(w, h, d).translate(px, py, pz).toNonIndexed());
    staaf(2.2, 0.045, 0.045, 0, 1.06, 0);
    staaf(2.2, 0.045, 0.045, 0, 0.18, 0);
    for (const u of [-1.08, 1.08]) staaf(0.045, 1.08, 0.045, u, 0.54, 0);
    for (const u of [-0.8, 0.8]) staaf(0.05, 0.04, 0.62, u, 0.03, 0);
    for (let k = 0; k < 11; k++) staaf(0.018, 0.88, 0.018, -0.9 + k * 0.18, 0.62, 0);
    const hek = new T.BufferGeometry();
    for (const key of ['position', 'normal'])
      hek.setAttribute(
        key,
        new T.Float32BufferAttribute(
          buis.flatMap(b => [...b.attributes[key].array]),
          3
        )
      );
    const per = (mijn.per = 30); // hekken per plek (twee kanten van 15)
    mijn.hek = vast(hek, new T.MeshLambertMaterial({ color: 0x9aa0a6 }), n * per, true);
    mijn.doek = SPANDOEK.map(([t, a, b]) =>
      vast(
        new T.PlaneGeometry(2.16, 0.78),
        new T.MeshLambertMaterial({ map: doekTekst(t, a, b, 512, 184), side: T.FrontSide }),
        n * per
      )
    );
    mijn.verf = VERF.map(t => {
      const geo = new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
      return vast(
        geo,
        new T.MeshLambertMaterial({
          map: doekTekst(t, '', '#f3efe6', 768, 200, true),
          transparent: true,
          polygonOffset: true,
          polygonOffsetFactor: -7,
          polygonOffsetUnits: -7,
          depthWrite: false,
        }),
        n * 2
      );
    });
    mijn.boog = mijn.plek
      .filter(p => p.finish)
      .map(p => {
        const q = new T.Group(),
          b = Math.max(5, env.widthAt(W, p.d)) + 2.4,
          kl = new T.MeshLambertMaterial({ color: 0xb8432f });
        for (const u of [-1, 1]) {
          const m = new T.Mesh(new T.CylinderGeometry(0.34, 0.42, 5.4, 12).translate((u * b) / 2, 2.7, 0), kl);
          m.castShadow = true;
          q.add(m);
        }
        const balk = new T.Mesh(new T.BoxGeometry(b + 0.8, 1.25, 0.55).translate(0, 5.4, 0), kl),
          vlag = doekTekst('FINISH', '#b8432f', '#fbf0da', 1024, 148);
        balk.castShadow = true;
        q.add(balk);
        for (const s of [1, -1]) {
          const m = new T.Mesh(new T.PlaneGeometry(b + 0.7, 1.12), new T.MeshLambertMaterial({ map: vlag }));
          m.position.set(0, 5.4, s * 0.285);
          if (s < 0) m.rotation.y = Math.PI;
          q.add(m);
        }
        const at = env.posAt(p.d);
        q.position.set(at.x, at.y, at.z);
        q.rotation.y = -at.h;
        groep.add(q);
        return q;
      });
  }
  // --- modellen die uit een bestand komen
  const lader = new GLTFLoader();
  const [M, schaap, koe] = await Promise.all([
    n ? laadModellen() : null,
    lader.loadAsync(pack + 'schaap.glb'),
    lader.loadAsync(pack + 'koe.glb'),
  ]);
  if (sfeer !== mijn) return; // intussen een andere route
  mijn.kudde = [
    [schaap, 11],
    [koe, 7],
  ].map(([b, k]) => {
    const m = vast(b.scene.children[0].geometry, kleurig(), k, true);
    m.userData.dier = Array.from({ length: k }, (_, i) => ({ i, f: i * 1.3 }));
    return m;
  });
  if (n) {
    const namen = [
        'vrouw_geel',
        'man_blauw',
        'vrouw_rood',
        'man_groen',
        'kind',
        'oudere',
        'vrouw_rok',
        'man_donker',
      ].slice(0, env.licht ? 4 : 8),
      per = env.licht ? 3 : 6;
    mijn.bundel = new Bundel(groep);
    mijn.mensen = namen.map((naam, k) => ({ s: new Soort(naam, M[naam], per, mijn.bundel), per, k }));
    mijn.bundel.maak();
  }
}
/** Ligt dit stuk weg tussen de dranghekken? */
/** Na een andere route: het publiek staat op dezelfde plek in de wereld, maar op een andere afstand. waar: d -> d of null. */
export function sfeerOpnieuw(waar) {
  for (const p of sfeer?.plek || []) p.d = waar(p.d) ?? 1e9;
}
export const bijPubliek = d => !!sfeer?.plek?.some(p => d > p.d - 75 && d < p.d + 40);
/** Schoorstenen van een geladen tegel erbij; zie loadTile. */
export function rookBij(lijst) {
  if (sfeer) sfeer.rook = lijst;
}

const mat = new T.Matrix4();
/** Elk beeld. dt in seconden, d = afstand van de fietser. weer: { nacht, grijs, goud } */
export function beweegSfeer(dt, d, env, weer) {
  const S = sfeer;
  if (!S || S.W !== env.wereld()) return;
  S.t += dt;
  const t = S.t,
    W = S.W,
    hier = env.posAt(d),
    cam = env.camera;
  // ballonnen drijven langzaam weg; bij mist, regenwolken of nacht blijven ze aan de grond
  const vlieg = weer.nacht < 0.3 && weer.grijs < 0.5;
  S.ballon.forEach((m, i) => {
    const deel = Math.floor(d / 1900) + i - 1,
      r = toeval(deel * 7919 + 13),
      at = env.posAt(Math.max(0, Math.min(W.length, (deel + 0.35 + 0.5 * r()) * 1900))),
      kant = r() < 0.5 ? -1 : 1,
      ver = 170 + r() * 330;
    m.visible = vlieg && r() < 0.8;
    if (!m.visible) return;
    const drift = Math.sin(t * 0.012 + i) * 46;
    m.position.set(
      at.x + Math.cos(at.h) * ver * kant + drift,
      at.y + 75 + r() * 75 + Math.sin(t * 0.07 + m.userData.fase) * 5,
      at.z + Math.sin(at.h) * ver * kant + drift * 0.6
    );
    m.rotation.y = t * 0.03 + i;
  });
  // vogels cirkelen voor de fietser uit
  if (vlieg)
    for (let i = 0; i < S.vogels.length; i++) {
      const v = S.vogels[i],
        deel = Math.floor((d + v.zwerm * 260) / 520),
        r = toeval(deel * 311 + v.zwerm * 97),
        at = env.posAt(Math.min(W.length, deel * 520 + 330 - v.zwerm * 130)),
        R = 34 + r() * 26,
        w = t * 0.17 * (v.zwerm ? -1 : 1) + r() * TAU,
        x = at.x + Math.cos(w) * R + v.x,
        z = at.z + Math.sin(w) * R + v.z,
        y = at.y + 22 + r() * 16 + v.y + Math.sin(t * 0.6 + v.f) * 1.2,
        slag = Math.sin(t * v.v + v.f) * (Math.sin(t * 0.8 + v.f) > -0.3 ? 0.75 : 0.12),
        kijk = Math.atan2(-Math.sin(w), Math.cos(w)) * (v.zwerm ? -1 : 1) + (v.zwerm ? Math.PI : 0);
      for (const k of [0, 1]) {
        o.position.set(x, y, z);
        o.rotation.set(0, kijk + (k ? Math.PI : 0), k ? slag : slag, 'YXZ');
        o.scale.set(1.5, 1.5, k ? -1.5 : 1.5);
        o.updateMatrix();
        S.vleugel[k].setMatrixAt(i, o.matrix);
        S.vleugel[k].userData.midden = [x, y, z].map(Math.round);
      }
    }
  for (const m of S.vleugel) {
    m.visible = vlieg;
    m.instanceMatrix.needsUpdate = vlieg;
  }
  // kudde: grazen en af en toe een paar stappen, in de wei achter het hek
  S.kudde?.forEach((m, soort) => {
    const vak = Math.floor((d + 90) / 640),
      at = weiVoor(S, vak * 2 + soort, vak * 640 + 40 + soort * 320, d, env);
    m.visible = !!at;
    if (!at) return;
    for (const a of m.userData.dier) {
      const q = toeval(at.zaad * 31 + a.i * 17),
        loop = t * 0.045 + a.f,
        langs = at.d + (q() - 0.5) * 34 + Math.sin(loop) * 3.2,
        opzij = at.lat + at.kant * ((q() - 0.5) * 15 + Math.cos(loop * 0.8) * 2.4),
        p = env.posAt(Math.max(0, Math.min(W.length, langs))),
        x = p.x + Math.cos(p.h) * opzij,
        z = p.z + Math.sin(p.h) * opzij,
        h = env.heightAt(x, z);
      if (!h?.green || env.opWeg(x, z)) {
        m.setMatrixAt(a.i, NUL);
        continue;
      }
      const stap = Math.abs(Math.cos(loop)) > 0.5 ? Math.abs(Math.sin(t * 3.1 + a.f)) * 0.025 : 0;
      o.position.set(x, h.y + stap, z);
      o.rotation.set(0, q() * TAU + Math.sin(loop) * 0.8, 0);
      o.scale.setScalar(0.9 + q() * 0.22);
      o.updateMatrix();
      m.setMatrixAt(a.i, o.matrix);
      m.userData.midden = [x, h.y, z].map(Math.round);
    }
    m.instanceMatrix.needsUpdate = true;
  });
  // rook uit de twaalf dichtstbijzijnde schoorstenen
  if (t - S.rookAt > 1.5 || S.rookAt === 0) {
    S.rookAt = t || 0.01;
    S.dichtbij = S.rook
      .map(q => [(q[0] - hier.x) ** 2 + (q[2] - hier.z) ** 2, q])
      .filter(q => q[0] < 260 * 260)
      .sort((a, b) => a[0] - b[0])
      .slice(0, 12)
      .map(q => q[1]);
  }
  const pluimen = S.dichtbij || [];
  S.pluim.visible = pluimen.length > 0;
  if (pluimen.length) {
    for (let i = 0; i < 12; i++)
      for (let k = 0; k < 6; k++) {
        const q = pluimen[i];
        if (!q) {
          S.pluim.setMatrixAt(i * 6 + k, NUL);
          continue;
        }
        const f = (t * 0.085 + k / 6 + i * 0.37) % 1,
          s = (0.5 + f * 2.6) * Math.min(1, f * 7) * (1 - Math.max(0, f - 0.72) * 3.4);
        o.position.set(q[0] + f * f * 5.5 + Math.sin(t * 0.7 + i + k) * 0.18, q[1] + 0.3 + f * 5.2, q[2] + f * f * 2.4);
        o.quaternion.copy(cam.quaternion);
        o.scale.setScalar(Math.max(0.001, s));
        o.updateMatrix();
        S.pluim.setMatrixAt(i * 6 + k, o.matrix);
      }
    S.pluim.instanceMatrix.needsUpdate = true;
  }
  publiek(S, d, t, env);
}
// Een wei voor de kudde: open gras zonder graan, bos, weg of dorp. Tien plekken proberen; het antwoord blijft bewaard.
function weiVoor(S, zaad, van, d, env) {
  S.wei ||= new Map();
  if (S.wei.has(zaad)) {
    const w = S.wei.get(zaad);
    return w && Math.abs(w.d - d) < 260 ? w : null;
  }
  if (van - d > 200) return null;
  const r = toeval(zaad * 613 + 7);
  let geladen = true;
  for (let i = 0; i < 10; i++) {
    const kant = r() < 0.5 ? -1 : 1,
      dd = van + r() * 280,
      p = env.posAt(Math.max(0, dd)),
      lat = kant * (env.widthAt(S.W, Math.max(0, Math.min(S.W.length, dd))) / 2 + 15 + r() * 7);
    if (dd > S.W.length || dd < 5 || env.urban(dd)) continue;
    const goed = [
      [0, 0],
      [-16, 0],
      [16, 0],
      [0, -7],
      [0, 7],
    ].every(([langs, opzij]) => {
      const x = p.x + Math.cos(p.h) * (lat + opzij) + Math.sin(p.h) * langs,
        z = p.z + Math.sin(p.h) * (lat + opzij) - Math.cos(p.h) * langs,
        h = env.heightAt(x, z);
      if (!h) geladen = false;
      return h?.green && !h.wood && !env.akker(x, z) && !env.opWeg(x, z) && Math.hypot(h.nx, h.nz) < 0.45;
    });
    if (goed) {
      const w = { d: dd, lat, kant, zaad };
      S.wei.set(zaad, w);
      return w;
    }
  }
  if (geladen) S.wei.set(zaad, null);
  return null;
}
function publiek(S, d, t, env) {
  if (!S.plek?.length) return;
  const nabij = S.plek.some(p => Math.abs(p.d - d) < 420);
  for (const m of [S.hek, ...S.doek, ...S.verf]) m.visible = nabij;
  if (!nabij && !S.mensen?.some(m => m.s.aan)) return;
  const W = S.W,
    juich = (p, u, kant) => {
      // plek van iemand achter het hek: u = meters voor de top
      const dd = p.d - u,
        q = env.posAt(Math.max(1, Math.min(W.length - 1, dd))),
        lat = kant * (env.widthAt(W, Math.max(1, dd)) / 2 + 1.55);
      return [q.x + Math.cos(q.h) * lat, q.y, q.z + Math.sin(q.h) * lat, q.h];
    };
  for (const p of S.plek) {
    if (p.klaar || Math.abs(p.d - d) > 420) continue;
    p.klaar = true;
    const r = toeval(p.i * 991 + 3);
    let k = 0;
    for (const kant of [-1, 1])
      for (let v = 0; v < S.per / 2; v++, k++) {
        const u = 4 + v * 2.28,
          dd = p.d - u,
          at = p.i * S.per + k;
        for (const m of [S.hek, ...S.doek]) m.setMatrixAt(at, NUL);
        if (dd < 5 || r() < 0.06) continue;
        const q = env.posAt(dd),
          lat = kant * (env.widthAt(W, dd) / 2 + 0.72),
          x = q.x + Math.cos(q.h) * lat,
          z = q.z + Math.sin(q.h) * lat;
        if (env.opAnder(x, z, dd) || env.opZij(x, z)) continue;
        const hel = Math.atan2(env.posAt(dd + 2).y - env.posAt(dd - 2).y, 4);
        o.position.set(x, q.y, z);
        o.rotation.set(0, -q.h + Math.PI / 2, 0, 'YXZ');
        o.rotation.z = hel;
        o.scale.setScalar(1);
        o.updateMatrix();
        S.hek.setMatrixAt(at, o.matrix);
        // doek aan de kant van de weg
        o.position.x -= Math.cos(q.h) * kant * 0.05;
        o.position.z -= Math.sin(q.h) * kant * 0.05;
        o.position.y += 0.6;
        o.rotation.set(0, -q.h - (kant * Math.PI) / 2, 0, 'YXZ');
        o.rotation.z = -hel * kant;
        o.updateMatrix();
        S.doek[Math.floor(v / 2 + (kant > 0 ? 1 : 3)) % S.doek.length].setMatrixAt(at, o.matrix);
      }
    if (p.zwaar)
      for (let v = 0; v < 6; v++) {
        const dd = p.d - 18 - v * 34;
        if (dd < 40) break;
        const q = env.posAt(dd),
          b = Math.min(4.2, env.widthAt(W, dd) * 0.72);
        o.position.set(q.x, q.y + 0.062, q.z);
        o.rotation.set(Math.atan2(env.posAt(dd + 2).y - env.posAt(dd - 2).y, 4), -q.h, 0, 'YXZ');
        o.scale.set(b, 1, 3.1);
        o.updateMatrix();
        S.verf[(v + p.i) % S.verf.length].setMatrixAt(p.i * 2 + (v >= S.verf.length ? 1 : 0), o.matrix);
      }
    for (const m of [S.hek, ...S.doek, ...S.verf]) m.instanceMatrix.needsUpdate = true;
  }
  // mensen: alleen bij de dichtstbijzijnde plek
  const p = S.plek.reduce((a, b) => (Math.abs(a.d - d) < Math.abs(b.d - d) ? a : b)),
    dichtbij = p.d - d < 210 && p.d - d > -60;
  if (!S.mensen) return;
  for (const { s, per, k } of S.mensen)
    if (dichtbij) {
      for (let i = 0; i < per; i++) {
        const nr = i * S.mensen.length + k,
          r = toeval(nr * 57 + p.i),
          kant = nr % 2 ? 1 : -1,
          [x, y, z, h] = juich(p, 5 + Math.floor(nr / 2) * 1.32 + r() * 0.6, kant);
        if (env.opAnder(x, z, p.d) || env.opZij(x, z)) {
          s.weg(i);
          continue;
        }
        // kijkt naar de weg, een beetje naar de fietser toe
        const naar = kant > 0 ? -h - Math.PI / 2 : -h + Math.PI / 2,
          m = (s.model.schaal || 1) * (0.95 + r() * 0.1);
        o.position.set(x, y, z);
        o.rotation.set(0, naar + (r() - 0.5) * 0.7, 0);
        o.scale.setScalar(m);
        o.updateMatrix();
        mat.copy(o.matrix);
        s.zet(i, mat, t * (5.5 + r() * 2.5) + r() * 9, 0, 0.35 + r() * 0.65);
      }
    } else if (s.aan) for (let i = 0; i < per; i++) s.weg(i);
  for (const { s } of S.mensen) s.aan = dichtbij;
}
export const sfeerStand = () =>
  sfeer && {
    plekken: sfeer.plek?.map(p => Math.round(p.d)),
    schoorstenen: sfeer.rook.length,
    ballonnen: sfeer.ballon.filter(b => b.visible).map(b => b.position.toArray().map(Math.round)),
    kudde: sfeer.kudde?.map(m => m.visible && m.userData.midden),
    vogels: sfeer.vleugel?.[0].visible && sfeer.vleugel[0].userData.midden,
    rook: (sfeer.dichtbij || []).slice(0, 4),
  };
