// Ronde minimap rechtsboven (toets K: dichtbij / hele route / uit; inzoomen en uitzoomen met de knoppen, scrollen of , en .).
// Tekent de kaartlaag map2d.json (gemaakt door app3d/kaart.py uit de gebouwde wereld) op een 2D-canvas:
// wegen, gebouwen, bos en water, daarboven de route (blauw, gereden deel oranje), plaatsnamen en een pijl.
// Losgemaakt uit world3d.js; heeft geen three.js nodig.

let mapMode = (() => {
    try {
      return localStorage.getItem('gf3d.map') || 'near';
    } catch {
      return 'near';
    }
  })(),
  mapT = 0;
// zoveel meter past er in de cirkel; voorbij de laatste stap komt de hele route in beeld
const BREED = [200, 300, 420, 600, 900, 1400, 2200, 3500, 6000];
let breed = (() => {
  try {
    const v = +localStorage.getItem('gf3d.mapbreed');
    return BREED.includes(v) ? v : 600;
  } catch {
    return 600;
  }
})();
const bewaar = () => {
  try {
    localStorage.setItem('gf3d.map', mapMode);
    localStorage.setItem('gf3d.mapbreed', breed);
  } catch {}
};
export function cycleMap() {
  mapMode = { near: 'route', route: 'off', off: 'near' }[mapMode] || 'near';
  bewaar();
  return mapMode;
}
/** Minimap een stap uitzoomen (kant > 0) of inzoomen (kant < 0). */
export function zoomKaart(kant) {
  if (mapMode === 'off' || !kant) return;
  const i = BREED.indexOf(breed);
  if (mapMode === 'route') {
    if (kant > 0) return;
    mapMode = 'near';
  } else if (kant > 0 && i === BREED.length - 1) mapMode = 'route';
  else breed = BREED[Math.max(0, i + Math.sign(kant))];
  mapT = 0;
  bewaar();
}
// Eén bos of wegennet kan de hele kaart beslaan, met duizenden gaten. Dichtbij tekenen we daarom vakken van 200 m, waar elke
// veelhoek vooraf in is geknipt (15.13). Eerst werd zo'n veelhoek tien keer per seconde helemaal getekend: dat haperde.
const VAK = 200,
  OVER = 4; // m: vakken overlappen iets, anders zie je naden
/** Ring afknippen op één lijn: punten met waarde[as] kant de goede kant op blijven (Sutherland-Hodgman). */
function knip(r, as, grens, kant) {
  const uit = [],
    n = r.length;
  let px = r[n - 2],
    pz = r[n - 1],
    pb = ((as ? pz : px) - grens) * kant <= 0;
  for (let i = 0; i < n; i += 2) {
    const x = r[i],
      z = r[i + 1],
      b = ((as ? z : x) - grens) * kant <= 0;
    if (b !== pb) {
      const f = (grens - (as ? pz : px)) / ((as ? z : x) - (as ? pz : px));
      uit.push(as ? px + (x - px) * f : grens, as ? grens : pz + (z - pz) * f);
    }
    if (b) uit.push(x, z);
    px = x;
    pz = z;
    pb = b;
  }
  return uit;
}
/** Ringen verdelen over vakken a0..a1 bij b0..b1: steeds de langste kant halveren. */
function verdeel(rings, a0, a1, b0, b1, klaar) {
  if (!rings.length) return;
  if (a0 === a1 && b0 === b1) return klaar(a0, b0, rings);
  const as = b1 - b0 > a1 - a0 ? 1 : 0,
    lo = as ? b0 : a0,
    hi = as ? b1 : a1,
    m = (lo + hi) >> 1,
    lijn = (m + 1) * VAK;
  const deel = kant => {
    const uit = [];
    for (const r of rings) {
      let mn = Infinity,
        mx = -Infinity;
      for (let i = as; i < r.length; i += 2) {
        if (r[i] < mn) mn = r[i];
        if (r[i] > mx) mx = r[i];
      }
      const g = lijn + OVER * kant;
      if (kant > 0 ? mx <= g : mn >= g) uit.push(r);
      else if (kant > 0 ? mn < g : mx > g) {
        const k = knip(r, as, g, kant);
        if (k.length >= 6) uit.push(k);
      }
    }
    return uit;
  };
  if (as) {
    verdeel(deel(1), a0, a1, b0, m, klaar);
    verdeel(deel(-1), a0, a1, m + 1, b1, klaar);
  } else {
    verdeel(deel(1), a0, m, b0, b1, klaar);
    verdeel(deel(-1), m + 1, a1, b0, b1, klaar);
  }
}
/** Verdeelt de kaart in vakken, zodat we alleen tekenen wat in beeld is. */
export function indexMap(m) {
  const grid = new Map(),
    feats = [];
  const vak = (a, b) => {
    const k = a + ',' + b;
    return grid.get(k) || grid.set(k, { vlak: {}, lijn: {}, pad: {} }).get(k);
  };
  // een lijn in stukken per vak; dicht: ook van het laatste punt terug naar het eerste
  const lijnen = (soort, r, dicht) => {
    let nu = null,
      sleutel = '';
    const n = r.length / 2;
    for (let i = 0; i < (dicht ? n : n - 1); i++) {
      const j = (i + 1) % n,
        a = Math.floor((r[2 * i] + r[2 * j]) / 2 / VAK),
        b = Math.floor((r[2 * i + 1] + r[2 * j + 1]) / 2 / VAK);
      if (!nu || sleutel !== a + ',' + b) {
        sleutel = a + ',' + b;
        nu = [r[2 * i], r[2 * i + 1]];
        (vak(a, b).lijn[soort] ||= []).push(nu);
      }
      nu.push(r[2 * j], r[2 * j + 1]);
    }
  };
  const add = (kind, rings) => {
    feats.push({ kind, rings });
    if (kind[0] === 'l') return lijnen(kind, rings[0], false);
    let x0 = Infinity,
      x1 = -Infinity,
      z0 = Infinity,
      z1 = -Infinity;
    const r = rings[0];
    for (let i = 0; i < r.length; i += 2) {
      x0 = Math.min(x0, r[i]);
      x1 = Math.max(x1, r[i]);
      z0 = Math.min(z0, r[i + 1]);
      z1 = Math.max(z1, r[i + 1]);
    }
    const f = q => Math.floor(q / VAK);
    verdeel(rings, f(x0), f(x1), f(z0), f(z1), (a, b, rs) => (vak(a, b).vlak[kind] ||= []).push(rs));
    if (kind === 'r') for (const q of rings) lijnen('rand', q, true);
  };
  for (const [k, rings] of m.areas || []) add(k, rings);
  for (const r of m.buildings || []) add('b', [r]);
  for (const rings of m.roads || []) add('r', rings);
  for (const [cls, pts] of m.lines || []) add('l' + cls, [pts]);
  const labels = (m.labels || []).map(([x, z, name, kind, ang]) => ({ x, z, name, kind, ang }));
  labels.sort((a, b) => (a.kind === 'street') - (b.kind === 'street') || (RANK[a.kind] ?? 9) - (RANK[b.kind] ?? 9));
  return { CELL: VAK, grid, feats, labels };
}
const MAP_COL = { w: '#9cc9e6', g: '#b5d69c', b: '#bdbcb7', r: '#ffffff' },
  MAP_ORDER = ['w', 'g', 'b', 'r'];
// hoofdwegen uit OpenStreetMap als lijn, zoals Google Maps: geel/oranje met donkere rand
const LW = { l1: [7, '#f2b33d', '#fcd669'], l2: [6, '#e3c35a', '#fde293'], l3: [5, '#d5d3cc', '#ffffff'] };
/** Het tekenpad van één soort in één vak. Bewaard, want het verandert nooit. */
function pad(vak, soort) {
  if (vak.pad[soort] !== undefined) return vak.pad[soort];
  const vlak = vak.vlak[soort],
    lijn = vak.lijn[soort];
  if (!vlak && !lijn) return (vak.pad[soort] = null);
  const p = new Path2D();
  const zet = r => {
    p.moveTo(r[0], r[1]);
    for (let i = 2; i < r.length; i += 2) p.lineTo(r[i], r[i + 1]);
  };
  for (const rs of vlak || [])
    for (const r of rs) {
      zet(r);
      p.closePath();
    }
  for (const r of lijn || []) zet(r);
  return (vak.pad[soort] = p);
}
/** Zelfde kaart als mapLayers, maar uit de geknipte vakken; ctx staat al in wereldmeters (sc = beeldpunten per meter). */
export function vakLayers(ctx, vakken, sc, lw, huizen = true) {
  ctx.lineJoin = ctx.lineCap = 'round';
  const trek = (soort, kleur, breed) => {
    ctx.strokeStyle = kleur;
    ctx.lineWidth = breed / sc;
    for (const v of vakken) {
      const p = pad(v, soort);
      if (p) ctx.stroke(p);
    }
  };
  for (const soort of MAP_ORDER) {
    if (soort === 'b' && !huizen) continue;
    if (soort === 'r') trek('rand', '#a3a39f', lw);
    ctx.fillStyle = MAP_COL[soort];
    for (const v of vakken) {
      const p = pad(v, soort);
      if (p) ctx.fill(p, 'evenodd');
    }
  }
  for (const soort of ['l3', 'l2', 'l1']) {
    const [w, rand, vul] = LW[soort];
    trek(soort, rand, ((w + 2) * lw) / 2.2);
    trek(soort, vul, (w * lw) / 2.2);
  }
}
/** Tekent de lagen van de kaart in de goede volgorde: eerst land, dan water, wegen en huizen. */
export function mapLayers(ctx, list, tx, lw) {
  ctx.lineJoin = 'round';
  for (const kind of MAP_ORDER) {
    ctx.beginPath();
    let any = false;
    for (const f of list) {
      if (f.kind !== kind) continue;
      any = true;
      for (const r of f.rings) {
        for (let i = 0; i < r.length; i += 2) {
          const [u, v] = tx(r[i], r[i + 1]);
          i ? ctx.lineTo(u, v) : ctx.moveTo(u, v);
        }
        ctx.closePath();
      }
    }
    if (!any) continue;
    if (kind === 'r') {
      ctx.strokeStyle = '#a3a39f';
      ctx.lineWidth = lw;
      ctx.stroke();
    }
    ctx.fillStyle = MAP_COL[kind];
    ctx.fill('evenodd');
  }
  for (const kind of ['l3', 'l2', 'l1'])
    for (const pass of [1, 2]) {
      ctx.beginPath();
      let any = false;
      for (const f of list) {
        if (f.kind !== kind) continue;
        any = true;
        const r = f.rings[0];
        for (let i = 0; i < r.length; i += 2) {
          const [u, v] = tx(r[i], r[i + 1]);
          i ? ctx.lineTo(u, v) : ctx.moveTo(u, v);
        }
      }
      if (!any) continue;
      const [w, edge, fill] = LW[kind];
      ctx.lineCap = 'round';
      ctx.strokeStyle = pass === 1 ? edge : fill;
      ctx.lineWidth = ((pass === 1 ? w + 2 : w) * lw) / 2.2;
      ctx.stroke();
    }
}
// namen: plaatsen groot en vet, straten klein langs de weg; altijd leesbaar rechtop, met witte rand
export function mapLabels(ctx, M2, tx, rot, near, Wd, H) {
  if (!M2?.labels?.length) return;
  const placed = [];
  const free = (x0, y0, x1, y1) => !placed.some(b => x0 < b[2] && x1 > b[0] && y0 < b[3] && y1 > b[1]);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  for (const l of M2.labels) {
    // staat al op volgorde (indexMap)
    if (l.kind === 'street' && !near) continue;
    if (!near && (RANK[l.kind] ?? 9) > 4) continue;
    const [u, v] = tx(l.x, l.z);
    if (u < -40 || v < -20 || u > Wd + 40 || v > H + 20) continue;
    const big = l.kind === 'city' || l.kind === 'town',
      street = l.kind === 'street';
    ctx.font = street
      ? '500 11px system-ui,sans-serif'
      : `${big ? 800 : 700} ${big ? 16 : l.kind === 'village' ? 14 : 12}px system-ui,sans-serif`;
    const w = (l.breed ||= ctx.measureText(l.name).width + 6),
      h = street ? 12 : 17;
    let a = street ? l.ang + rot : 0;
    a = ((a + Math.PI * 1.5) % Math.PI) - Math.PI / 2; // nooit op zijn kop
    const ex = (Math.abs(Math.cos(a)) * w) / 2 + (Math.abs(Math.sin(a)) * h) / 2,
      ey = (Math.abs(Math.sin(a)) * w) / 2 + (Math.abs(Math.cos(a)) * h) / 2;
    if (!free(u - ex, v - ey, u + ex, v + ey)) continue;
    placed.push([u - ex, v - ey, u + ex, v + ey]);
    ctx.save();
    ctx.translate(u, v);
    ctx.rotate(a);
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = 'rgba(255,255,255,.92)';
    ctx.strokeText(l.name, 0, 0);
    ctx.fillStyle = street ? '#5f6368' : '#202124';
    ctx.fillText(l.name, 0, 0);
    ctx.restore();
  }
}
const RANK = { city: 0, town: 1, village: 2, suburb: 3, hamlet: 4, neighbourhood: 5, locality: 6 };
let routeMap = null; // hele route: eenmalig getekend
// De kaart rond de fietser (noorden boven, ruimer dan de cirkel) wordt pas opnieuw getekend als je bijna aan de rand bent;
// tussendoor hoeft hij alleen te draaien en te schuiven. Zo kost uitzoomen niets extra.
const RUIM = 0.85; // halve breedte van die kaart, in delen van de cirkel; je ziet tot 0,6 ver
let rondom = null;
/**
 * Kaart rond de fietser, iets groter getekend dan nodig. Pas als je bij de rand komt, wordt hij opnieuw gemaakt.
 */
function rondomKaart(R, M2, p, Wd, step) {
  const o = rondom;
  if (
    o &&
    o.R === R &&
    o.M2 === M2 &&
    o.breed === breed &&
    o.Wd === Wd &&
    Math.hypot(p.x - o.x, p.z - o.z) < (RUIM - 0.62) * breed
  )
    return o;
  const maat = Math.round(2 * RUIM * Wd),
    c = o?.c || document.createElement('canvas'),
    sc = Wd / breed,
    half = RUIM * breed;
  c.width = c.height = maat;
  const x = c.getContext('2d');
  x.setTransform(sc, 0, 0, sc, maat / 2 - p.x * sc, maat / 2 - p.z * sc);
  if (M2) {
    const vakken = [],
      f = q => Math.floor(q / VAK);
    for (let a = f(p.x - half); a <= f(p.x + half); a++)
      for (let b = f(p.z - half); b <= f(p.z + half); b++) {
        const v = M2.grid.get(a + ',' + b);
        if (v) vakken.push(v);
      }
    vakLayers(x, vakken, sc, Math.max(1, Math.min(2.6, sc * 3.7)), breed <= 1500);
  }
  // de hele route voor zover hij in dit vak ligt
  const pad = new Path2D(),
    n = R.x.length,
    hap = Math.max(1, Math.round(breed / 400 / step));
  let los = true;
  for (let i = 0; i < n; i += hap) {
    const u = R.x[i],
      v = R.z[i];
    if (Math.abs(u - p.x) > half + 40 || Math.abs(v - p.z) > half + 40) los = true;
    else {
      if (los) pad.moveTo(u, v);
      else pad.lineTo(u, v);
      los = false;
    }
  }
  x.lineJoin = x.lineCap = 'round';
  for (const [kleur, dik] of [
    ['#ffffff', 9],
    ['#2f7fe0', 5.5],
  ]) {
    x.strokeStyle = kleur;
    x.lineWidth = dik / sc;
    x.stroke(pad);
  }
  return (rondom = { R, M2, breed, Wd, x: p.x, z: p.z, c });
}
/** Tekent de minimap: kaart, route, je plek en het noorden. */
export function drawMinimap(now, W, d, posAt) {
  const c = document.getElementById('minimap');
  if (!c || !W) return;
  c.hidden = mapMode === 'off';
  const knoppen = document.getElementById('kaartZoom');
  if (knoppen) {
    knoppen.hidden = c.hidden;
    document.getElementById('kaartUit').disabled = mapMode === 'route';
    document.getElementById('kaartIn').disabled = mapMode === 'near' && breed === BREED[0];
  }
  if (c.hidden || now - mapT < 100) return;
  mapT = now;
  const ctx = c.getContext('2d'),
    Wd = c.width,
    H = c.height,
    R = W.route,
    n = R.x.length,
    M2 = W.map2d;
  const p = posAt(d),
    q = posAt(Math.min(d + 8, (n - 1) * R.step));
  const ang = Math.atan2(q.x - p.x, -(q.z - p.z)); // rijrichting (0 = noord/-z)
  const near = mapMode === 'near',
    rad = Wd / 2 - 4;
  ctx.clearRect(0, 0, Wd, H);
  ctx.save();
  ctx.beginPath();
  ctx.arc(Wd / 2, H / 2, rad, 0, Math.PI * 2);
  ctx.closePath();
  ctx.fillStyle = '#e6e6e2';
  ctx.fill();
  ctx.clip(); // rond, licht, zoals een navigatiekaart
  let sc, tx;
  if (near) {
    // rijrichting naar boven
    sc = Wd / breed;
    const ca = Math.cos(-ang),
      sa = Math.sin(-ang);
    tx = (x, z) => {
      const dx = (x - p.x) * sc,
        dz = (z - p.z) * sc;
      return [Wd / 2 + dx * ca - dz * sa, H * 0.6 + dx * sa + dz * ca];
    };
    const K = rondomKaart(R, M2, p, Wd, R.step);
    ctx.save();
    ctx.translate(Wd / 2, H * 0.6);
    ctx.rotate(-ang);
    ctx.drawImage(K.c, (K.x - p.x) * sc - K.c.width / 2, (K.z - p.z) * sc - K.c.height / 2);
    ctx.restore();
  } else {
    // hele route, noorden boven
    if (!routeMap || routeMap.route !== W.route || routeMap.M2 !== M2 || routeMap.size !== Wd) {
      let x0 = Infinity,
        x1 = -Infinity,
        z0 = Infinity,
        z1 = -Infinity;
      for (let i = 0; i < n; i += 4) {
        x0 = Math.min(x0, R.x[i]);
        x1 = Math.max(x1, R.x[i]);
        z0 = Math.min(z0, R.z[i]);
        z1 = Math.max(z1, R.z[i]);
      }
      const s2 = Math.min((Wd - 56) / Math.max(x1 - x0, 1), (H - 56) / Math.max(z1 - z0, 1));
      const ox = (Wd - (x1 - x0) * s2) / 2,
        oz = (H - (z1 - z0) * s2) / 2;
      const t2 = (x, z) => [ox + (x - x0) * s2, oz + (z - z0) * s2];
      const off = document.createElement('canvas');
      off.width = Wd;
      off.height = H;
      const o = off.getContext('2d');
      o.fillStyle = '#e6e6e2';
      o.fillRect(0, 0, Wd, H);
      if (M2)
        mapLayers(
          o,
          M2.feats.filter(f => f.kind !== 'b'),
          t2,
          0.8
        );
      routeMap = { route: W.route, M2, size: Wd, canvas: off, sc: s2, tx: t2 };
    }
    ctx.drawImage(routeMap.canvas, 0, 0);
    sc = routeMap.sc;
    tx = routeMap.tx;
  }
  // de route: nog te rijden blauw met witte rand, gereden oranje
  const cur = Math.floor(d / R.step),
    every = near ? Math.max(1, Math.round(breed / 400 / R.step)) : 3;
  const line = (a, b, col, w) => {
    ctx.strokeStyle = col;
    ctx.lineWidth = w;
    ctx.lineJoin = ctx.lineCap = 'round';
    ctx.beginPath();
    for (let i = a; i <= b; i += every) {
      const [u, v] = tx(R.x[i], R.z[i]);
      i === a ? ctx.moveTo(u, v) : ctx.lineTo(u, v);
    }
    ctx.stroke();
  };
  if (!near) {
    line(0, n - 1, '#ffffff', 6);
    line(0, n - 1, '#2f7fe0', 3.5);
  }
  const a = near ? Math.max(0, cur - Math.ceil((1.2 * breed) / R.step)) : 0;
  if (cur > a) line(a, Math.min(cur, n - 1), '#ff8a1f', near ? 5.5 : 3.5);
  mapLabels(ctx, M2, tx, near ? -ang : 0, near && breed <= 900, Wd, H);
  ctx.restore();
  ctx.beginPath();
  ctx.arc(Wd / 2, H / 2, rad, 0, Math.PI * 2);
  ctx.lineWidth = 6;
  ctx.strokeStyle = 'rgba(40,44,50,.85)';
  ctx.stroke();
  const [u, v] = tx(p.x, p.z); // pijl = jij
  ctx.save();
  ctx.translate(u, v);
  ctx.rotate(near ? 0 : ang);
  ctx.fillStyle = '#ff9f1c';
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, -11);
  ctx.lineTo(8, 8);
  ctx.lineTo(0, 3);
  ctx.lineTo(-8, 8);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.restore();
  if (near) {
    // noordknop op de rand
    const r = rad - 12,
      an = -ang;
    ctx.save();
    ctx.translate(Wd / 2 + Math.sin(an) * r, H / 2 - Math.cos(an) * r);
    ctx.fillStyle = '#2b2f35';
    ctx.beginPath();
    ctx.arc(0, 0, 10, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#fff';
    ctx.font = 'bold 12px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('N', 0, 1);
    ctx.restore();
  }
}
