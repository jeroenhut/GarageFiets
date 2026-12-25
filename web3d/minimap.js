// Ronde minimap rechtsboven (toets K: dichtbij / hele route / uit).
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
export function cycleMap() {
  mapMode = { near: 'route', route: 'off', off: 'near' }[mapMode] || 'near';
  try {
    localStorage.setItem('gf3d.map', mapMode);
  } catch {}
  return mapMode;
}
// kaartlaag: veelhoeken per vak van 200 m, zodat dichtbij alleen de omgeving getekend wordt
export function indexMap(m) {
  const CELL = 200,
    grid = new Map(),
    feats = [];
  const add = (kind, rings) => {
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
    const f = { kind, rings, id: feats.length };
    feats.push(f);
    for (let a = Math.floor(x0 / CELL); a <= Math.floor(x1 / CELL); a++)
      for (let b = Math.floor(z0 / CELL); b <= Math.floor(z1 / CELL); b++) {
        const k = a + ',' + b;
        (grid.get(k) || grid.set(k, []).get(k)).push(f);
      }
  };
  for (const [k, rings] of m.areas || []) add(k, rings);
  for (const r of m.buildings || []) add('b', [r]);
  for (const rings of m.roads || []) add('r', rings);
  for (const [cls, pts] of m.lines || []) add('l' + cls, [pts]);
  const labels = (m.labels || []).map(([x, z, name, kind, ang]) => ({ x, z, name, kind, ang }));
  return { CELL, grid, feats, labels };
}
const MAP_COL = { w: '#9cc9e6', g: '#b5d69c', b: '#bdbcb7', r: '#ffffff' },
  MAP_ORDER = ['w', 'g', 'b', 'r'];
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
  // hoofdwegen uit OpenStreetMap als lijn, zoals Google Maps: geel/oranje met donkere rand
  const LW = { l1: [7, '#f2b33d', '#fcd669'], l2: [6, '#e3c35a', '#fde293'], l3: [5, '#d5d3cc', '#ffffff'] };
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
  const order = [...M2.labels].sort(
    (a, b) => (a.kind === 'street') - (b.kind === 'street') || (RANK[a.kind] ?? 9) - (RANK[b.kind] ?? 9)
  );
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  for (const l of order) {
    if (l.kind === 'street' && !near) continue;
    if (!near && (RANK[l.kind] ?? 9) > 4) continue;
    const [u, v] = tx(l.x, l.z);
    if (u < -40 || v < -20 || u > Wd + 40 || v > H + 20) continue;
    const big = l.kind === 'city' || l.kind === 'town',
      street = l.kind === 'street';
    ctx.font = street
      ? '500 11px system-ui,sans-serif'
      : `${big ? 800 : 700} ${big ? 16 : l.kind === 'village' ? 14 : 12}px system-ui,sans-serif`;
    const w = ctx.measureText(l.name).width + 6,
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
export function drawMinimap(now, W, d, posAt) {
  const c = document.getElementById('minimap');
  if (!c || !W) return;
  c.hidden = mapMode === 'off';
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
    // ± 420 m breed, rijrichting naar boven
    sc = Wd / 600;
    const ca = Math.cos(-ang),
      sa = Math.sin(-ang);
    tx = (x, z) => {
      const dx = (x - p.x) * sc,
        dz = (z - p.z) * sc;
      return [Wd / 2 + dx * ca - dz * sa, H * 0.6 + dx * sa + dz * ca];
    };
    if (M2) {
      const seen = new Set(),
        list = [],
        C = M2.CELL,
        r = 2;
      const a0 = Math.floor(p.x / C),
        b0 = Math.floor(p.z / C);
      for (let a = a0 - r; a <= a0 + r; a++)
        for (let b = b0 - r; b <= b0 + r; b++)
          for (const f of M2.grid.get(a + ',' + b) || [])
            if (!seen.has(f.id)) {
              seen.add(f.id);
              list.push(f);
            }
      mapLayers(ctx, list, tx, 2.2);
    }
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
    every = near ? 1 : 3;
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
  let a = 0,
    b = n - 1;
  if (near) {
    const k = Math.ceil(600 / R.step);
    a = Math.max(0, cur - k);
    b = Math.min(n - 1, cur + k);
  }
  line(a, b, '#ffffff', near ? 9 : 6);
  line(a, b, '#2f7fe0', near ? 5.5 : 3.5);
  if (cur > a) line(a, Math.min(cur, n - 1), '#ff8a1f', near ? 5.5 : 3.5);
  mapLabels(ctx, M2, tx, near ? -ang : 0, near, Wd, H);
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
