// De hele route op een grote kaart (15.4): vanuit het pauzemenu, met een klik op de minimap of met de toets J.
// Slepen en scrollen om te kijken, dubbelklik voor de hele route. Onderin het hoogteprofiel: wijs iets aan en je ziet waar het is.
import { mapLayers, mapLabels, vakLayers } from './minimap.js';
import { hellingKleur } from './klim.js';
import { bron, nogEens, tekenOsm, zonderInternet } from './osmkaart.js';

const el = id => document.getElementById(id);
let K = null; // { W, prof, klimmen, blokken, sc, ox, oz, d, wijs }

export function open(gegevens) {
  K = { ...gegevens, wijs: null };
  nogEens();
  el('routekaart').hidden = false;
  el('rkNaam').textContent = gegevens.naam;
  heel();
}
export function sluit() {
  el('routekaart').hidden = true;
  K = null;
}
export const isOpen = () => !!K;
/** De fietser is verder: de pijl schuift mee. */
export function schuif(d) {
  if (!K) return;
  const nu = performance.now();
  K.d = d;
  if (nu - (K.t || 0) < 200) return;
  K.t = nu;
  teken();
}

function maat() {
  const c = el('rkKaart'),
    dpr = Math.min(2, window.devicePixelRatio || 1),
    B = Math.round(c.clientWidth * dpr),
    H = Math.round(c.clientHeight * dpr);
  if (c.width !== B || c.height !== H) {
    c.width = B;
    c.height = H;
  }
  return { c, B, H, dpr };
}
/** Zet de hele route in beeld. */
function heel() {
  const { B, H } = maat(),
    { x, z } = K.W.route,
    kader = a => a.reduce(([l, h], v) => [Math.min(l, v), Math.max(h, v)], [Infinity, -Infinity]),
    [x0, x1] = kader(x),
    [z0, z1] = kader(z),
    marge = 0.24 * Math.min(B, H); // ruim: je wilt ook zien wat er naast de route ligt
  K.sc = Math.min((B - marge) / Math.max(200, x1 - x0), (H - marge) / Math.max(200, z1 - z0));
  K.ox = B / 2 - ((x0 + x1) / 2) * K.sc;
  K.oz = H / 2 - ((z0 + z1) / 2) * K.sc;
  teken();
}
const plek = d => {
  const { x, z, step } = K.W.route,
    f = Math.max(0, Math.min(x.length - 1.001, d / step)),
    i = Math.floor(f);
  return [x[i] + (x[i + 1] - x[i]) * (f - i), z[i] + (z[i + 1] - z[i]) * (f - i)];
};
const helling = d => {
  const { dist, grade } = K.prof;
  return grade[Math.max(0, Math.min(grade.length - 1, Math.round((d / dist.at(-1)) * (grade.length - 1))))];
};

/** Tekent de grote kaart: ondergrond, wegen, route, klimmen en je plek. */
function teken() {
  if (!K) return;
  const { c, B, H, dpr } = maat(),
    x = c.getContext('2d'),
    tx = (a, b) => [K.ox + a * K.sc, K.oz + b * K.sc],
    M = K.W.map2d,
    R = K.W.route,
    dichtbij = K.sc > 0.35 * dpr;
  x.fillStyle = '#e8e6df';
  x.fillRect(0, 0, B, H);
  const osm = ondergrond(x, B, H, dpr);
  // zonder internet, of in een verzonnen wereld: de kaart uit de wereld zelf, die alleen de strook langs de route kent
  if (M && !osm) {
    const lw = Math.max(0.8, Math.min(3, K.sc * 1.6));
    if (K.sc > 0.35) {
      // dichtbij: alleen de geknipte vakken die in beeld zijn (indexMap)
      const vakken = [];
      for (let a = Math.floor(-K.ox / K.sc / M.CELL); a <= (B - K.ox) / K.sc / M.CELL; a++)
        for (let b = Math.floor(-K.oz / K.sc / M.CELL); b <= (H - K.oz) / K.sc / M.CELL; b++) {
          const v = M.grid.get(a + ',' + b);
          if (v) vakken.push(v);
        }
      x.save();
      x.transform(K.sc, 0, 0, K.sc, K.ox, K.oz);
      vakLayers(x, vakken, K.sc, lw, dichtbij);
      x.restore();
    } else
      mapLayers(
        x,
        M.feats.filter(f => f.kind !== 'b'),
        tx,
        lw
      );
  }
  // de route, gekleurd naar helling
  const n = R.x.length,
    stap = Math.max(1, Math.round(6 / (K.sc * R.step))),
    dik = Math.max(4, Math.min(11, 3.4 * K.sc)) * dpr * 0.8;
  x.lineJoin = x.lineCap = 'round';
  const lijn = (van, tot, kleur, w) => {
    x.strokeStyle = kleur;
    x.lineWidth = w;
    x.beginPath();
    for (let i = van; ; i = Math.min(tot, i + stap)) {
      const [u, v] = tx(R.x[i], R.z[i]);
      i === van ? x.moveTo(u, v) : x.lineTo(u, v);
      if (i >= tot) break;
    }
    x.stroke();
  };
  lijn(0, n - 1, '#ffffff', dik + 4 * dpr);
  for (let i = 0; i < n - 1;) {
    const kleur = hellingKleur(helling(i * R.step));
    let j = i;
    while (j < n - 1 && hellingKleur(helling(j * R.step)) === kleur) j += stap;
    j = Math.min(n - 1, j);
    lijn(i, j, kleur, dik);
    i = j;
  }
  const cur = Math.min(n - 1, Math.floor((K.d || 0) / R.step));
  if (cur > 2) lijn(0, cur, 'rgba(30,22,40,0.62)', dik * 0.55);
  if (M && !osm) mapLabels(x, M, tx, 0, dichtbij, B, H);
  // genummerde klimmen of blokken
  const bol = (d, tekst, kleur, r = 11) => {
    const [u, v] = tx(...plek(d));
    x.beginPath();
    x.arc(u, v, r * dpr, 0, 7);
    x.fillStyle = kleur;
    x.fill();
    x.lineWidth = 2.5 * dpr;
    x.strokeStyle = '#fff';
    x.stroke();
    x.fillStyle = '#fff';
    x.font = `800 ${12 * dpr}px Overpass, sans-serif`;
    x.textAlign = 'center';
    x.textBaseline = 'middle';
    x.fillText(tekst, u, v + dpr);
  };
  bol(0, 'S', '#2f9e58');
  bol(K.W.length - 1, 'F', '#1e1628');
  const op = [];
  for (const [i, k] of (K.klimmen || []).entries()) {
    const [u, v] = plek((k.van + k.tot) / 2),
      zelfde = op.find(q => Math.hypot(q.u - u, q.v - v) < 40);
    if (zelfde) zelfde.nr.push(i + 1);
    else op.push({ u, v, d: (k.van + k.tot) / 2, nr: [i + 1] });
  }
  for (const q of op) bol(q.d, q.nr.length > 2 ? `${q.nr[0]}+` : q.nr.join(' '), '#b8432f', q.nr.length > 1 ? 15 : 11);
  // jij
  const pijl = (d, kleur) => {
    const [a, b] = plek(d),
      [e, f] = plek(d + 10),
      [u, v] = tx(a, b);
    x.save();
    x.translate(u, v);
    x.rotate(Math.atan2(e - a, -(f - b)));
    x.scale(dpr * 1.3, dpr * 1.3);
    x.beginPath();
    x.moveTo(0, -12);
    x.lineTo(9, 9);
    x.lineTo(0, 4);
    x.lineTo(-9, 9);
    x.closePath();
    x.fillStyle = kleur;
    x.strokeStyle = '#fff';
    x.lineWidth = 2.5;
    x.stroke();
    x.fill();
    x.restore();
  };
  pijl(K.d || 0, '#e3a92f');
  if (K.wijs !== null) bol(K.wijs, '', '#2f7fe0', 7);
  if (osm) bron(x, B, H, dpr);
  profiel(dpr);
}
// OpenStreetMap onder de route. x en z in de wereld zijn meters oost en zuid van W.origin (app/route.py, to_local_xy).
const GRAAD = (6371000 * Math.PI) / 180;
let straks = 0;
/** Legt OpenStreetMap onder de kaart. False zonder internet of bij een verzonnen wereld. */
function ondergrond(x, B, H, dpr) {
  const o = K.W.origin;
  if (!o || K.verzonnen || zonderInternet()) return false;
  const kx = GRAAD * Math.cos((o.lat * Math.PI) / 180),
    lat = v => o.lat - (v - K.oz) / K.sc / GRAAD,
    lon = u => o.lon + (u - K.ox) / K.sc / kx;
  return tekenOsm(x, B, H, {
    naar: (la, lo) => [K.ox + (lo - o.lon) * kx * K.sc, K.oz - (la - o.lat) * GRAAD * K.sc],
    hoeken: { n: lat(0), z: lat(H), w: lon(0), o: lon(B) },
    dpr,
    opnieuw: () => {
      cancelAnimationFrame(straks);
      straks = requestAnimationFrame(teken);
    },
  });
}

/** Hoogteprofiel onder de grote kaart. */
function profiel(dpr) {
  const c = el('rkProfiel'),
    B = (c.width = Math.round(c.clientWidth * dpr)),
    H = (c.height = Math.round(c.clientHeight * dpr)),
    x = c.getContext('2d'),
    { dist, ele, grade } = K.prof,
    L = dist.at(-1),
    laag = Math.min(...ele),
    span = Math.max(25, Math.max(...ele) - laag),
    X = d => (B * d) / L,
    Y = h => H - 4 * dpr - ((H - 26 * dpr) * (h - laag)) / span;
  for (let i = 1; i < dist.length; i++) {
    x.fillStyle = hellingKleur(grade[i]);
    x.beginPath();
    x.moveTo(X(dist[i - 1]), H);
    x.lineTo(X(dist[i - 1]), Y(ele[i - 1]));
    x.lineTo(X(dist[i]) + 0.6, Y(ele[i]));
    x.lineTo(X(dist[i]) + 0.6, H);
    x.fill();
  }
  const streep = (d, kleur, tekst) => {
    x.fillStyle = kleur;
    x.fillRect(X(d) - dpr, 0, 2 * dpr, H);
    if (!tekst) return;
    x.font = `700 ${13 * dpr}px Overpass, sans-serif`;
    const w = x.measureText(tekst).width;
    x.textAlign = 'left';
    x.textBaseline = 'top';
    x.fillText(tekst, Math.min(B - w - 4 * dpr, X(d) + 6 * dpr), 3 * dpr);
  };
  streep(K.d || 0, '#e3a92f');
  if (K.wijs !== null) {
    const i = Math.round((K.wijs / L) * (dist.length - 1));
    streep(
      K.wijs,
      '#fbf0da',
      `${(K.wijs / 1000).toFixed(1).replace('.', ',')} km, ${Math.round(ele[i])} m hoog, ${(grade[i] * 100).toFixed(0)}%`
    );
  }
}

/** Eén keer bij het starten van de app. */
export function maak() {
  const c = el('rkKaart'),
    p = el('rkProfiel');
  let sleep = null;
  const zoom = (f, u, v) => {
    f = Math.max(0.02 / K.sc, Math.min(12 / K.sc, f));
    K.ox = u - (u - K.ox) * f;
    K.oz = v - (v - K.oz) * f;
    K.sc *= f;
    teken();
  };
  c.addEventListener('pointerdown', e => {
    sleep = [e.clientX, e.clientY];
    c.setPointerCapture(e.pointerId);
  });
  c.addEventListener('pointermove', e => {
    if (!sleep || !K) return;
    const f = c.width / c.clientWidth;
    K.ox += (e.clientX - sleep[0]) * f;
    K.oz += (e.clientY - sleep[1]) * f;
    sleep = [e.clientX, e.clientY];
    teken();
  });
  c.addEventListener('pointerup', () => (sleep = null));
  c.addEventListener(
    'wheel',
    e => {
      if (!K) return;
      e.preventDefault();
      const f = c.width / c.clientWidth;
      zoom(Math.exp(-e.deltaY * 0.0014), e.offsetX * f, e.offsetY * f);
    },
    { passive: false }
  );
  c.addEventListener('dblclick', () => K && heel());
  p.addEventListener('pointermove', e => {
    if (!K) return;
    K.wijs = (e.offsetX / p.clientWidth) * K.prof.dist.at(-1);
    teken();
  });
  p.addEventListener('pointerleave', () => {
    if (!K) return;
    K.wijs = null;
    teken();
  });
  el('rkDicht').onclick = sluit;
  el('rkHeel').onclick = () => K && heel();
  el('rkMeer').onclick = () => K && zoom(1.5, c.width / 2, c.height / 2);
  el('rkMin').onclick = () => K && zoom(1 / 1.5, c.width / 2, c.height / 2);
  addEventListener('resize', () => K && teken());
}
