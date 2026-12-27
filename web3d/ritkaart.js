// Kaart van een voorgestelde trainingsrit, naast de beschrijving (15.14). Blokken in dezelfde kleur als in het profiel eronder.
// Wijs je iets aan op de kaart, dan loopt het profiel mee, en andersom.
import { bron, tekenOsm } from './osmkaart.js';

const merc = lat => Math.asinh(Math.tan((lat * Math.PI) / 180)) * (180 / Math.PI);
/** De route als één lijst punten met de afstand erbij: [{ la, lo, d, nr }] */
function punten(rit) {
  if (rit._punten) return rit._punten;
  const uit = [];
  let d = 0;
  for (const deel of rit.lijn)
    for (const [la, lo] of deel.p) {
      const v = uit.at(-1);
      if (v) d += Math.hypot((la - v.la) * 111320, (lo - v.lo) * 111320 * Math.cos((la * Math.PI) / 180));
      uit.push({ la, lo, d, blok: deel.blok });
    }
  const f = rit.lengte / Math.max(1, d); // de punten staan ver uit elkaar: iets korter dan de echte weg
  for (const p of uit) p.d *= f;
  Object.defineProperty(rit, '_punten', { value: uit });
  return uit;
}
/** Teken de rit op het canvas. kleur(blok) -> kleur of null (gewone weg); wijs = 0 tot 1 of null. */
export function teken(c, rit, { kleur, wijs = null }) {
  const dpr = Math.min(2, devicePixelRatio || 1),
    B = Math.round(c.clientWidth * dpr),
    H = Math.round(c.clientHeight * dpr);
  if (!B || !rit?.lijn) return;
  if (c.width !== B || c.height !== H) ((c.width = B), (c.height = H));
  const x = c.getContext('2d'),
    P = punten(rit),
    kader = f => P.reduce(([a, b], p) => [Math.min(a, f(p)), Math.max(b, f(p))], [Infinity, -Infinity]),
    [w, o] = kader(p => p.lo),
    [zz, nn] = kader(p => merc(p.la)),
    marge = 44 * dpr,
    sc = Math.min((B - marge) / Math.max(0.01, o - w), (H - marge) / Math.max(0.01, nn - zz)),
    ox = B / 2 - ((w + o) / 2) * sc,
    oy = H / 2 + ((zz + nn) / 2) * sc,
    naar = (la, lo) => [ox + lo * sc, oy - merc(la) * sc],
    graad = v => (Math.atan(Math.sinh(((oy - v) / sc) * (Math.PI / 180))) * 180) / Math.PI;
  x.fillStyle = '#e8e6df';
  x.fillRect(0, 0, B, H);
  const staat = () => c.isConnected && teken(c, rit, { kleur, wijs: c._wijs ?? null });
  c._wijs = wijs;
  const kaart = tekenOsm(x, B, H, {
    naar,
    hoeken: { n: graad(0), z: graad(H), w: -ox / sc, o: (B - ox) / sc },
    dpr,
    opnieuw: () => {
      cancelAnimationFrame(c._wacht);
      c._wacht = requestAnimationFrame(staat);
    },
  });
  x.lineJoin = x.lineCap = 'round';
  const lijn = (test, stijl, dik) => {
    x.strokeStyle = stijl;
    x.lineWidth = dik * dpr;
    x.beginPath();
    let pen = false;
    P.forEach((p, i) => {
      if (!test(p.blok)) return void (pen = false);
      const [u, v] = naar(p.la, p.lo);
      if (!pen && i && !test(P[i - 1].blok)) x.moveTo(...naar(P[i - 1].la, P[i - 1].lo));
      pen || !i ? x[i ? 'lineTo' : 'moveTo'](u, v) : i && !test(P[i - 1].blok) ? x.lineTo(u, v) : x.moveTo(u, v);
      pen = true;
    });
    x.stroke();
  };
  lijn(() => true, '#ffffff', 8);
  lijn(() => true, '#5b3f86', 4.2);
  for (const k of new Set(P.map(p => kleur(p.blok)).filter(Boolean))) {
    lijn(b => kleur(b) === k, '#2a1d33', 7.5);
    lijn(b => kleur(b) === k, k, 5);
  }
  // pijltjes: welke kant rijd je op?
  const L = P.at(-1).d,
    op = d => {
      let i = P.findIndex(p => p.d >= d);
      i = Math.max(1, i < 0 ? P.length - 1 : i);
      const a = P[i - 1],
        b = P[i],
        t = Math.max(0, Math.min(1, (d - a.d) / Math.max(1e-6, b.d - a.d)));
      return [...naar(a.la + (b.la - a.la) * t, a.lo + (b.lo - a.lo) * t), a, b];
    };
  for (let k = 1; k <= 9; k++) {
    const [u, v, a, b] = op((L * k) / 9.6),
      [e, f] = naar(a.la, a.lo),
      [g, h] = naar(b.la, b.lo);
    x.save();
    x.translate(u, v);
    x.rotate(Math.atan2(h - f, g - e));
    x.scale(dpr, dpr);
    x.beginPath();
    x.moveTo(-5, -7);
    x.lineTo(8, 0);
    x.lineTo(-5, 7);
    x.closePath();
    x.fillStyle = '#5b3f86';
    x.strokeStyle = '#fff';
    x.lineWidth = 3;
    x.stroke();
    x.fill();
    x.restore();
  }
  const bol = (d, straal, vul) => {
    const [u, v] = op(d);
    x.beginPath();
    x.arc(u, v, straal * dpr, 0, 7);
    x.fillStyle = vul;
    x.fill();
    x.lineWidth = 2.5 * dpr;
    x.strokeStyle = '#fff';
    x.stroke();
  };
  bol(0, 7.5, '#2f9e58');
  if (wijs !== null) bol(wijs * L, 7, '#e3a92f');
  if (kaart) bron(x, B, H, dpr);
  c._zoek = (u, v) => {
    // dichtstbijzijnde punt van de route, als deel van de rit
    let beste = (26 * dpr) ** 2,
      uit = null;
    for (const p of P) {
      const [a, b] = naar(p.la, p.lo),
        q = (a - u * dpr) ** 2 + (b - v * dpr) ** 2;
      if (q < beste) ((beste = q), (uit = p.d / L));
    }
    return uit;
  };
}
