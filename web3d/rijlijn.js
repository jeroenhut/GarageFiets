// De lijn die de fietser rijdt (15.3): rechts van het midden, met vloeiende bochten. De route zelf bestaat uit punten om de
// 2 m; wie die precies volgt, draait per punt een schokje. Hier wordt daar één keer een gladde lijn van gemaakt, met op elke
// plek de rijrichting en de kromming. Fietser, stuur, hellen en camera gebruiken allemaal deze ene lijn.
const STAP = 1; // m

/** Maakt een rij getallen glad (Gauss, `sigma` in punten) zonder dat begin en eind verschuiven. */
function glad(a, sigma) {
  const w = Math.ceil(sigma * 3),
    kern = Array.from({ length: w + 1 }, (_, i) => Math.exp(-0.5 * (i / sigma) ** 2)),
    som = kern.reduce((s, k, i) => s + (i ? 2 * k : k), 0),
    n = a.length,
    // voorbij begin en eind rechtdoor denken, dan blijven de uiteinden op hun plek
    op = i =>
      i < 0 ? 2 * a[0] - a[Math.min(n - 1, -i)] : i >= n ? 2 * a[n - 1] - a[Math.max(0, 2 * n - 2 - i)] : a[i];
  const uit = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    let s = kern[0] * a[i];
    for (let k = 1; k <= w; k++) s += kern[k] * (op(i - k) + op(i + k));
    uit[i] = s / som;
  }
  return uit;
}
/** Rijrichting per punt, zonder sprong van 360 graden. */
function richting(x, z) {
  const n = x.length,
    h = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.max(0, i - 1),
      b = Math.min(n - 1, i + 1),
      dx = x[b] - x[a],
      dz = z[b] - z[a];
    let q = Math.hypot(dx, dz) < 1e-4 ? (i ? h[i - 1] : 0) : Math.atan2(dx, -dz);
    if (i) q += 2 * Math.PI * Math.round((h[i - 1] - q) / (2 * Math.PI)); // doorlopend, geen sprong bij het noorden
    h[i] = q;
  }
  return h;
}

/** route: { x, z, step }, lengte in m, breedte(d) = wegbreedte. */
export function maakRijlijn(route, lengte, breedte) {
  const n = Math.max(3, Math.floor(lengte / STAP) + 1),
    mx = new Float64Array(n),
    mz = new Float64Array(n),
    opzij = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const f = Math.min(route.x.length - 1.001, (i * STAP) / route.step),
      j = Math.floor(f),
      t = f - j;
    mx[i] = route.x[j] + (route.x[j + 1] - route.x[j]) * t;
    mz[i] = route.z[j] + (route.z[j + 1] - route.z[j]) * t;
    opzij[i] = Math.min(1.2, breedte(i * STAP) / 4);
  }
  const naast = glad(opzij, 18), // de wegbreedte springt bij een kruising; daar niet op reageren
    cx = glad(mx, 1.6),
    cz = glad(mz, 1.6),
    h0 = glad(richting(cx, cz), 2);
  const rx = cx.map((v, i) => v + Math.cos(h0[i]) * naast[i]),
    rz = cz.map((v, i) => v + Math.sin(h0[i]) * naast[i]);
  // een fietser neemt een bocht ruimer dan het midden van de weg, maar blijft op zijn eigen weghelft
  const gx = glad(rx, 4.5),
    gz = glad(rz, 4.5);
  for (let i = 0; i < n; i++) {
    const dx = gx[i] - rx[i],
      dz = gz[i] - rz[i],
      d = Math.hypot(dx, dz),
      ruim = Math.max(0.35, Math.min(1, breedte(i * STAP) / 2 - naast[i] - 0.4)),
      k = 1 / Math.sqrt(1 + (d / ruim) ** 2);
    gx[i] = rx[i] + dx * k;
    gz[i] = rz[i] + dz * k;
  }
  const x = glad(gx, 1.2),
    z = glad(gz, 1.2),
    h = glad(richting(x, z), 1.5),
    krom = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.max(0, i - 2),
      b = Math.min(n - 1, i + 2);
    krom[i] = (h[b] - h[a]) / ((b - a) * STAP);
  }
  const k = glad(krom, 2);
  /** Plek op de lijn. Voor het begin en na het einde gaat hij rechtdoor. h = kompasrichting, k = kromming (1/m), rechts is plus. */
  return d => {
    const f = Math.max(0, Math.min(n - 1.0001, d / STAP)),
      i = Math.floor(f),
      t = f - i,
      m = (a, b) => a + (b - a) * t,
      uit = { x: m(x[i], x[i + 1]), z: m(z[i], z[i + 1]), h: m(h[i], h[i + 1]), k: m(k[i], k[i + 1]), naast: naast[i] };
    const over = d < 0 ? d : Math.max(0, d - (n - 1) * STAP);
    if (over) {
      uit.x += Math.sin(uit.h) * over;
      uit.z -= Math.cos(uit.h) * over;
    }
    return uit;
  };
}

/** Kritisch gedempte veer: volgt een doel zonder schok en zonder doorschieten. s = { p, v }. */
export function veer(s, doel, snel, dt) {
  const e = Math.exp(-snel * dt),
    a = s.p - doel,
    b = (s.v + snel * a) * dt;
  s.p = doel + (a + b) * e;
  s.v = (s.v - snel * b) * e;
  return s.p;
}

/** Afstand voor het beeld. De metingen komen tien keer per seconde en niet precies op tijd; daartussen gelijkmatig door. */
export function maakAfstand() {
  let nu = null,
    v = 0;
  return (doel, snelheid, dt) => {
    if (nu === null || Math.abs(doel - nu) > 6) {
      nu = doel;
      v = snelheid;
      return nu;
    }
    v += (snelheid - v) * (1 - Math.exp(-6 * dt));
    const fout = doel - nu - v * dt;
    nu += Math.max(0, v * dt + fout * (1 - Math.exp(-(snelheid < 0.1 ? 8 : 1.6) * dt)));
    return nu;
  };
}
