// Klimmen onderweg (15.0): waar begint en eindigt een klim, hoe heet hij, en het bord midden boven in beeld met de naam, de
// resterende meters, de geschatte tijd en het profiel als lijn. Op een trainingsrit komen de klimmen uit de rit zelf (W.rit), anders uit het
// hoogteprofiel. De naam is de straatnaam uit OpenStreetMap (road.names, werelden vanaf 15.0) of anders een volgnummer.

const KLEUR = [
  [0.1, '#c4302b'],
  [0.07, '#dd5a2e'],
  [0.045, '#e88a2c'],
  [0.02, '#e3b02f'],
  [-0.02, '#9dab45'],
  [-9, '#6f9a8f'],
];
/** Kleur van een helling (deel, dus 0,07 = 7%): in het menu, het profiel onderin en het klimbord. */
export const hellingKleur = g => KLEUR.find(([v]) => g >= v)[1];

/** Dezelfde kleuren, lichter: voor cijfers los in beeld, tegen lucht en bos (rechtsonder). */
const LICHT = {
  '#c4302b': '#ff6a5c',
  '#dd5a2e': '#ff8a55',
  '#e88a2c': '#ffab4a',
  '#e3b02f': '#ffd45e',
  '#9dab45': '#ffffff',
  '#6f9a8f': '#a9e3d2',
};
export const hellingLicht = g => LICHT[hellingKleur(g)];

// op het klimbord loopt de kleur zonder sprongen mee met de helling; boven 14% wordt hij nog donkerder
const VERLOOP = [
  [-0.05, 0x6f, 0x9a, 0x8f],
  [0, 0x9d, 0xab, 0x45],
  [0.033, 0xe3, 0xb0, 0x2f],
  [0.058, 0xe8, 0x8a, 0x2c],
  [0.085, 0xdd, 0x5a, 0x2e],
  [0.115, 0xc4, 0x30, 0x2b],
  [0.17, 0x7c, 0x1a, 0x3c],
];
/** Kleur zonder sprongen, voor het klimbord en de hellingmeter. */
export function vloeiend(g) {
  const i = Math.max(
      1,
      Math.min(VERLOOP.length - 1, g >= 0.17 ? VERLOOP.length - 1 : VERLOOP.findIndex(v => v[0] > g))
    ),
    a = VERLOOP[i - 1],
    b = VERLOOP[i],
    f = Math.max(0, Math.min(1, (g - a[0]) / (b[0] - a[0])));
  return `rgb(${[1, 2, 3].map(q => Math.round(a[q] + (b[q] - a[q]) * f)).join()})`;
}

const MIN_HOOGTE = 12, // m
  MIN_HELLING = 0.028,
  AANLOOP = 150; // zoveel meter voor de voet verschijnt het bord al

/** prof: { dist, ele }. Geeft [{ van, tot, hoogte, naam, nr, n }]. */
export function vindKlimmen(prof, W) {
  const rit = W?.rit?.klimmen?.length
    ? W.rit.klimmen // een bekende ronde door een trainingsgebied: de klimmen met hun echte naam
    : (W?.rit?.blokken || []).filter(b => b.soort === 'interval');
  const hoogteBij = d => {
    const { dist, ele } = prof;
    let i = Math.min(dist.length - 1, Math.max(1, Math.ceil((d / (dist.at(-1) || 1)) * (dist.length - 1))));
    while (i > 1 && dist[i - 1] > d) i--;
    while (i < dist.length - 1 && dist[i] < d) i++;
    const f = Math.max(0, Math.min(1, (d - dist[i - 1]) / Math.max(0.01, dist[i] - dist[i - 1])));
    return ele[i - 1] + (ele[i] - ele[i - 1]) * f;
  };
  let uit = rit.map(b => ({ van: b.van, tot: b.tot, naam: b.naam }));
  if (!uit.length) {
    // c = hoogte min 2% van de afstand: loopt op zolang het steiler is dan 2%. Een klim loopt van een dal in c naar de top
    // erna, en is voorbij als c 6 m zakt (300 m vlak, of een stuk naar beneden); bij een lange klim iets meer.
    const { dist, ele } = prof,
      c = ele.map((y, i) => y - 0.02 * dist[i]);
    let voet = 0,
      top = 0;
    const klaar = () => {
      const op = ele[top] - ele[voet];
      if (op >= MIN_HOOGTE && op / (dist[top] - dist[voet]) >= MIN_HELLING)
        uit.push({ van: dist[voet], tot: dist[top] });
    };
    for (let i = 1; i < c.length; i++) {
      if (c[i] > c[top]) top = i;
      if (c[top] - c[i] > Math.max(6, 0.12 * (ele[top] - ele[voet]))) {
        klaar();
        voet = top = i;
      } else if (c[i] < c[voet]) voet = top = i;
    }
    klaar();
  }
  const namen = W?.road?.names || [];
  uit = uit.map((k, i) => {
    const n = Math.max(12, Math.min(400, Math.round((k.tot - k.van) / 10))), // om de 10 m, zo fijn is het hoogteprofiel zelf
      stap = (k.tot - k.van) / n,
      h = Array.from({ length: n + 1 }, (_, j) => hoogteBij(k.van + j * stap)),
      deel = h.slice(1).map((y, j) => (y - h[j]) / stap);
    return { ...k, naam: k.naam || straat(namen, k), nr: i + 1, n: uit.length, hoogte: h[n] - h[0], h, deel };
  });
  return uit;
}
// de straat waar het grootste deel van de klim op ligt
function straat(namen, k) {
  const m = {};
  namen.forEach(([d, naam], i) => {
    const lang = Math.min(k.tot, namen[i + 1]?.[0] ?? 1e9) - Math.max(k.van, d);
    if (naam && lang > 0) m[naam] = (m[naam] || 0) + lang;
  });
  const beste = Object.entries(m).sort((a, b) => b[1] - a[1])[0];
  return beste && beste[1] > 0.3 * (k.tot - k.van) ? beste[0] : null;
}

// ------------------------------------------------------------------ het bord
const el = id => document.getElementById(id),
  meters = m => (m >= 1000 ? (m / 1000).toFixed(1).replace('.', ',') + ' km' : Math.max(0, Math.round(m)) + ' m'),
  klok = s => `${Math.floor(s / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`;
/** Helling om elk punt van de klim, gemeten over ongeveer `over` meter. */
export function fijn(k, over = 50) {
  const stap = (k.tot - k.van) / k.deel.length,
    w = Math.max(1, Math.round(over / stap / 2)),
    n = k.h.length - 1;
  return k.h.map((_, i) => {
    const a = Math.max(0, i - w),
      b = Math.min(n, i + w);
    return (k.h[b] - k.h[a]) / ((b - a) * stap);
  });
}
/** Hoogte op `d` meter van de route, binnen de klim. */
function hoogteOp(k, d) {
  const f = Math.max(0, Math.min(1, (d - k.van) / (k.tot - k.van))) * k.deel.length,
    i = Math.min(k.deel.length - 1, Math.floor(f));
  return k.h[i] + (k.h[i + 1] - k.h[i]) * (f - i);
}
/** Vakken van `stap` meter met hun gemiddelde helling: [{ van, tot, pct, h0, h1 }]. */
export function vakken(k, stap = 100) {
  const uit = [];
  for (let a = k.van; a < k.tot - 0.01; a += stap) {
    let b = Math.min(k.tot, a + stap);
    if (k.tot - b < 0.45 * stap) b = k.tot; // geen snipper aan het eind
    const h0 = hoogteOp(k, a),
      h1 = hoogteOp(k, b);
    uit.push({ van: a, tot: b, pct: (h1 - h0) / (b - a), h0, h1 });
    if (b === k.tot) break;
  }
  return uit;
}
/**
 * Welk stuk van de klim staat op het bord? Er passen `max` vakken naast elkaar. Een korte klim past in vakken van 50 meter,
 * een langere in vakken van 100 meter. Past ook dat niet, dan schuift het bord per vak met je mee en staat de hele klim als
 * smalle balk eronder.
 */
export function venster(k, d, max) {
  const L = k.tot - k.van;
  // de hele klim in beeld is prettiger dan schuiven: vakken van 100 meter mogen daar iets smaller voor zijn
  if (L / 50 <= max + 0.45) return { van: k.van, tot: k.tot, stap: 50, heel: true };
  if (L / 100 <= max * 1.25) return { van: k.van, tot: k.tot, stap: 100, heel: true };
  const vak = Math.floor((d - k.van) / 100 - 0.12 * max),
    van = k.van + 100 * Math.max(0, Math.min(vak, Math.ceil(L / 100 - 0.45) - max));
  return { van, tot: k.tot - van < (max + 0.45) * 100 ? k.tot : van + max * 100, stap: 100, heel: false };
}
/** Het stuk van de klim binnen het venster, met om de 10 meter een hoogte. */
function uitsnede(k, w) {
  if (w.heel) return k;
  const n = Math.max(2, Math.round((w.tot - w.van) / 10)),
    stap = (w.tot - w.van) / n,
    h = Array.from({ length: n + 1 }, (_, j) => hoogteOp(k, w.van + j * stap));
  return { van: w.van, tot: w.tot, h, deel: h.slice(1).map((y, j) => (y - h[j]) / stap) };
}
/**
 * Klim als vloeiende lijn met een gekleurd vlak eronder, zoals klimsites hem tekenen. `w` zegt welk stuk (zie venster).
 */
function tekenKlim(heel, w, breed, hoog, dpr) {
  const c = document.createElement('canvas'),
    k = uitsnede(heel, w);
  c.width = breed;
  c.height = hoog;
  const x = c.getContext('2d'),
    links = 40 * dpr,
    rechts = breed - 40 * dpr,
    boven = 26 * dpr,
    onder = hoog - (w.heel ? 2 : BALK + 5) * dpr,
    laag = Math.min(...k.h),
    span = Math.max(w.heel ? 8 : 30, Math.max(...k.h) - laag),
    X = d => links + ((rechts - links) * (d - k.van)) / (k.tot - k.van),
    Y = h => onder - 10 * dpr - ((onder - 10 * dpr - boven) * (h - laag)) / span,
    P = k.h.map((h, i) => [X(k.van + ((k.tot - k.van) * i) / (k.h.length - 1)), Y(h)]);
  // vloeiend door de punten (Catmull-Rom)
  const lijn = q => {
    q.moveTo(...P[0]);
    for (let i = 0; i < P.length - 1; i++) {
      const a = P[Math.max(0, i - 1)],
        b = P[i],
        e = P[i + 1],
        f = P[Math.min(P.length - 1, i + 2)];
      q.bezierCurveTo(
        b[0] + (e[0] - a[0]) / 6,
        b[1] + (e[1] - a[1]) / 6,
        e[0] - (f[0] - b[0]) / 6,
        e[1] - (f[1] - b[1]) / 6,
        ...e
      );
    }
  };
  const vlak = new Path2D();
  lijn(vlak);
  vlak.lineTo(P.at(-1)[0], onder);
  vlak.lineTo(P[0][0], onder);
  vlak.closePath();
  const V = vakken(k, w.stap),
    G = fijn(k),
    n = G.length - 1;
  // het vlak onder de lijn: elke 10 m zijn eigen kleur
  x.save();
  x.clip(vlak);
  for (let i = 0; i < n; i++) {
    x.fillStyle = vloeiend((G[i] + G[i + 1]) / 2);
    const u = Math.floor(P[i][0]);
    x.fillRect(u, 0, Math.floor(P[i + 1][0]) - u, hoog);
  }
  const naarOnder = x.createLinearGradient(0, boven, 0, onder);
  naarOnder.addColorStop(0, 'rgba(255,255,255,0)');
  naarOnder.addColorStop(1, 'rgba(255,248,232,0.3)');
  x.fillStyle = naarOnder;
  x.fillRect(0, 0, breed, onder);
  // hoogtelijnen op ronde hoogtes en een streep op elke ronde afstand
  x.fillStyle = 'rgba(255,255,255,0.28)';
  const om = [5, 10, 20, 25, 50, 100, 200].find(q => span / q <= 5.5) || 500;
  for (let h = Math.ceil((laag + 1) / om) * om; h < laag + span; h += om) x.fillRect(0, Y(h), breed, Math.max(1, dpr));
  x.fillStyle = 'rgba(255,255,255,0.6)';
  V.slice(1).forEach(v => x.fillRect(X(v.van) - 0.5 * dpr, 0, dpr, hoog));
  x.restore();
  // de weg zelf
  x.beginPath();
  lijn(x);
  x.lineWidth = 3.5 * dpr;
  x.lineJoin = x.lineCap = 'round';
  x.strokeStyle = '#fbf0da';
  x.stroke();
  // percentage in elk vak
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  V.forEach(v => {
    const b = X(v.tot) - X(v.van),
      m = Math.min(15 * dpr, b * 0.44);
    if (b < 18 * dpr) return;
    x.font = `800 ${m}px Overpass, sans-serif`;
    const y = Math.min(onder - 11 * dpr, (Y(v.h0) + Y(v.h1)) / 2 + 20 * dpr);
    x.lineWidth = 3 * dpr;
    x.strokeStyle = 'rgba(30,22,40,0.55)';
    const t = b > 22 * dpr ? (v.pct * 100).toFixed(1).replace('.', ',') : Math.round(v.pct * 100) + '';
    x.strokeText(t, (X(v.van) + X(v.tot)) / 2, y);
    x.fillStyle = '#fff';
    x.fillText(t, (X(v.van) + X(v.tot)) / 2, y);
  });
  // de steilste 50 meter
  const top = G.reduce((m, g, i) => (g > G[m] ? i : m), 0),
    [tx, ty] = P[top];
  if (G[top] > 0.045 && tx > links + 62 * dpr && tx < rechts - 62 * dpr) {
    x.font = `800 ${12.5 * dpr}px Overpass, sans-serif`;
    x.lineWidth = 3.5 * dpr;
    x.strokeStyle = 'rgba(30,22,40,0.75)';
    const tekst = `max ${Math.round(G[top] * 100)}%`,
      y = Math.max(8 * dpr, ty - 15 * dpr);
    x.strokeText(tekst, tx, y);
    x.fillStyle = '#ffd45e';
    x.fillText(tekst, tx, y);
  }
  // hoogte aan de voet en op de top
  const vlag = (px, py, tekst, kant) => {
    x.font = `800 ${12.5 * dpr}px Overpass, sans-serif`;
    const w = x.measureText(tekst).width + 12 * dpr,
      h = 19 * dpr,
      vx = Math.max(0, Math.min(breed - w, px - w / 2 + kant * 8 * dpr)),
      vy = Math.max(0, py - 32 * dpr);
    x.strokeStyle = x.fillStyle = '#fbf0da';
    x.lineWidth = 1.5 * dpr;
    x.beginPath();
    x.moveTo(px, py);
    x.lineTo(px, vy + h);
    x.stroke();
    x.beginPath();
    x.roundRect(vx, vy, w, h, 5 * dpr);
    x.fill();
    x.fillStyle = '#33263f';
    x.fillText(tekst, vx + w / 2, vy + h / 2 + dpr);
  };
  if (k.van === heel.van) vlag(P[0][0], P[0][1], Math.round(k.h[0]) + ' m', -1);
  if (k.tot === heel.tot) vlag(P.at(-1)[0], P.at(-1)[1], Math.round(k.h.at(-1)) + ' m', 1);
  const XB = d => links + ((rechts - links) * (d - heel.van)) / (heel.tot - heel.van);
  if (!w.heel) {
    // de hele klim als balk, met een kader om het stuk dat erboven staat
    const top = hoog - (BALK - 2) * dpr;
    for (const v of vakken(heel, 100)) {
      x.fillStyle = vloeiend(v.pct);
      const u = Math.floor(XB(v.van));
      x.fillRect(u, top, Math.ceil(XB(v.tot)) - u, (BALK - 4) * dpr);
    }
    x.strokeStyle = '#fbf0da';
    x.lineWidth = 2 * dpr;
    x.strokeRect(XB(k.van), top - dpr, XB(k.tot) - XB(k.van), (BALK - 2) * dpr);
  }
  return { c, X, Y, XB, onder };
}

const BALK = 13; // px, de balk met de hele klim onder een lang bord
let nu = null,
  plaat = null;
/** Bij elke status van de rit: het bord bijwerken. tijdTot(van, tot) schat hoelang je daar nog over doet (s). */
export function toonKlim(klimmen, d, helling, tijdTot) {
  const bord = el('klim'),
    k = klimmen?.find(q => d > q.van - AANLOOP && d < q.tot);
  bord.hidden = !k;
  if (!k) return void (nu = null);
  if (nu !== k) {
    nu = k;
    plaat = null;
    el('klimNaam').textContent = k.naam || (k.n > 1 ? `Klim ${k.nr} van ${k.n}` : 'Klim');
  }
  const voor = k.van - d,
    hier = Math.max(d, k.van),
    h = hoogteOp(k, hier),
    top = k.h.at(-1),
    s = tijdTot?.(hier, k.tot);
  el('nuPct').textContent = (helling * 100).toFixed(1).replace('.', ',').replace('-', '−') + '%';
  el('nuPct').style.setProperty('--h', hellingKleur(helling));
  el('klimRest').textContent = voor > 0 ? `over ${meters(voor)}` : meters(k.tot - d);
  el('klimTijd').textContent = s > 0 && s < 5 * 3600 ? (voor > 0 ? 'duurt ' : 'nog ') + klok(s) : '';
  el('klimInfo').textContent = `nog ${Math.max(0, Math.round(top - h))} meter omhoog, gemiddeld ${(
    (100 * (top - h)) /
    Math.max(1, k.tot - hier)
  )
    .toFixed(1)
    .replace('.', ',')}%`;
  const c = el('klimLijn'),
    dpr = Math.min(2, window.devicePixelRatio || 1),
    B = Math.round(c.clientWidth * dpr),
    H = Math.round(c.clientHeight * dpr);
  if (!B || !H) return;
  const w = venster(k, hier, Math.max(8, Math.min(24, Math.floor((B / dpr - 80) / 29))));
  if (!plaat || plaat.B !== B || plaat.H !== H || plaat.van !== w.van) {
    plaat = { ...tekenKlim(k, w, B, H, dpr), B, H, van: w.van };
    if (c.width !== B) c.width = B;
    if (c.height !== H) c.height = H;
  }
  const x = c.getContext('2d'),
    px = plaat.X(hier),
    py = plaat.Y(h);
  x.clearRect(0, 0, B, H);
  x.drawImage(plaat.c, 0, 0);
  if (voor <= 0) {
    // wat je gehad hebt, wordt donker
    x.globalCompositeOperation = 'source-atop';
    x.fillStyle = 'rgba(30,22,40,0.55)';
    x.fillRect(plaat.X(w.van), 0, px - plaat.X(w.van), plaat.onder);
    if (!w.heel) x.fillRect(plaat.XB(k.van), plaat.onder, plaat.XB(hier) - plaat.XB(k.van), H);
    x.globalCompositeOperation = 'source-over';
  }
  x.strokeStyle = 'rgba(251,240,218,0.9)';
  x.lineWidth = 2 * dpr;
  x.beginPath();
  x.moveTo(px, py);
  x.lineTo(px, plaat.onder);
  x.stroke();
  x.beginPath();
  x.arc(px, py, 7 * dpr, 0, 7);
  x.fillStyle = '#e3a92f';
  x.fill();
  x.lineWidth = 3 * dpr;
  x.strokeStyle = '#fff';
  x.stroke();
}
