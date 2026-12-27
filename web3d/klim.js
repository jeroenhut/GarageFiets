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
    const n = Math.max(12, Math.min(60, Math.round((k.tot - k.van) / 25))),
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
  klok = s => `${Math.floor(s / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`,
  STAPPEN = [25, 50, 100, 200, 250, 500, 1000, 2000];
/** Vakken met een ronde maat (50 m, 100 m, ...), hooguit tien: [{ van, tot, pct }]. */
export function vakken(k) {
  const L = k.tot - k.van,
    stap = STAPPEN.find(q => L / q <= 10.4) || 5000,
    h = d => {
      const f = Math.max(0, Math.min(1, (d - k.van) / L)) * k.deel.length,
        i = Math.min(k.deel.length - 1, Math.floor(f));
      return k.h[i] + (k.h[i + 1] - k.h[i]) * (f - i);
    },
    uit = [];
  for (let a = k.van; a < k.tot - 0.01; a += stap) {
    let b = Math.min(k.tot, a + stap);
    if (k.tot - b < 0.45 * stap) b = k.tot; // geen snipper aan het eind
    uit.push({ van: a, tot: b, pct: (h(b) - h(a)) / (b - a), h0: h(a), h1: h(b) });
    if (b === k.tot) break;
  }
  return uit;
}
/** Klim als vloeiende lijn met een gekleurd vlak eronder, zoals klimsites hem tekenen. */
function tekenKlim(k, breed, hoog, dpr) {
  const c = document.createElement('canvas');
  c.width = breed;
  c.height = hoog;
  const x = c.getContext('2d'),
    links = 40 * dpr,
    rechts = breed - 40 * dpr,
    boven = 26 * dpr,
    onder = hoog - 2 * dpr,
    laag = Math.min(...k.h),
    span = Math.max(8, Math.max(...k.h) - laag),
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
  const V = vakken(k);
  // kleur loopt van vak naar vak in elkaar over, net als de helling
  const verloop = x.createLinearGradient(links, 0, rechts, 0);
  V.forEach(v => verloop.addColorStop(((v.van + v.tot) / 2 - k.van) / (k.tot - k.van), hellingKleur(v.pct)));
  x.save();
  x.clip(vlak);
  x.globalAlpha = 0.86;
  V.forEach(v => {
    x.fillStyle = hellingKleur(v.pct);
    x.fillRect(X(v.van), 0, X(v.tot) - X(v.van) + 1, hoog);
  });
  const naarOnder = x.createLinearGradient(0, boven, 0, onder);
  naarOnder.addColorStop(0, 'rgba(255,255,255,0)');
  naarOnder.addColorStop(1, 'rgba(255,248,232,0.42)');
  x.globalAlpha = 1;
  x.fillStyle = naarOnder;
  x.fillRect(0, 0, breed, hoog);
  x.fillStyle = 'rgba(255,255,255,0.85)';
  V.slice(1).forEach(v => x.fillRect(X(v.van) - dpr, 0, 2 * dpr, hoog));
  x.restore();
  x.beginPath();
  lijn(x);
  x.lineWidth = 4 * dpr;
  x.lineJoin = x.lineCap = 'round';
  x.strokeStyle = verloop;
  x.stroke();
  // percentage in elk vak
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  V.forEach(v => {
    const b = X(v.tot) - X(v.van),
      m = Math.min(16 * dpr, b * 0.55);
    if (b < 15 * dpr) return;
    x.font = `800 ${m}px Overpass, sans-serif`;
    const y = Math.min(onder - 11 * dpr, (Y(v.h0) + Y(v.h1)) / 2 + 20 * dpr);
    x.lineWidth = 3 * dpr;
    x.strokeStyle = 'rgba(30,22,40,0.55)';
    const t = Math.round(v.pct * 100) + '';
    x.strokeText(t, (X(v.van) + X(v.tot)) / 2, y);
    x.fillStyle = '#fff';
    x.fillText(t, (X(v.van) + X(v.tot)) / 2, y);
  });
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
  vlag(P[0][0], P[0][1], Math.round(k.h[0]) + ' m', -1);
  vlag(P.at(-1)[0], P.at(-1)[1], Math.round(k.h.at(-1)) + ' m', 1);
  return { c, X, Y };
}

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
    f = ((hier - k.van) / (k.tot - k.van)) * k.deel.length,
    i = Math.min(k.deel.length - 1, Math.floor(f)),
    h = k.h[i] + (k.h[i + 1] - k.h[i]) * Math.min(1, f - i),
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
  if (!plaat || plaat.B !== B || plaat.H !== H) {
    plaat = { ...tekenKlim(k, B, H, dpr), B, H };
    c.width = B;
    c.height = H;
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
    x.fillRect(plaat.X(k.van), 0, px - plaat.X(k.van), H);
    x.globalCompositeOperation = 'source-over';
  }
  x.strokeStyle = 'rgba(251,240,218,0.9)';
  x.lineWidth = 2 * dpr;
  x.beginPath();
  x.moveTo(px, py);
  x.lineTo(px, H);
  x.stroke();
  x.beginPath();
  x.arc(px, py, 7 * dpr, 0, 7);
  x.fillStyle = '#e3a92f';
  x.fill();
  x.lineWidth = 3 * dpr;
  x.strokeStyle = '#fff';
  x.stroke();
}
