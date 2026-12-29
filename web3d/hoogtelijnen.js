// De twee hoogtelijnen in beeld naast het klimbord: het hele profiel onderin en de hellingmeter rechtsonder, met de weg vlak
// voor je. Beide tekenen tien keer per seconde; wat niet verandert staat klaar als plaatje (dat scheelt op een laptop).
import { hellingKleur, vloeiend } from './klim.js';

const maat = c => {
  const dpr = Math.min(2, window.devicePixelRatio || 1),
    B = Math.round(c.clientWidth * dpr),
    H = Math.round(c.clientHeight * dpr);
  if (c.width !== B) c.width = B;
  if (c.height !== H) c.height = H;
  return [B, H, dpr];
};

let plaat = null;
/** Het hele profiel met je plek op `d` meter. Wat je gehad hebt is vol van kleur, de rest lichter. */
export function tekenProfiel(c, p, blokken, d) {
  const [B, H, dpr] = maat(c);
  if (!B || !H) return;
  const X = v => 10 + ((B - 20) * v) / p.dist.at(-1);
  if (plaat?.p !== p || plaat.B !== B || plaat.H !== H) {
    const doek = document.createElement('canvas');
    Object.assign(doek, { width: B, height: H });
    const x = doek.getContext('2d'),
      laag = Math.min(...p.ele),
      span = Math.max(Math.max(...p.ele) - laag, 25),
      Y = e => H - 2 - (H * 0.8 * (e - laag)) / span;
    for (let i = 1; i < p.dist.length; i++) {
      x.fillStyle = hellingKleur(p.grade[i]);
      x.beginPath();
      x.moveTo(X(p.dist[i - 1]), H);
      x.lineTo(X(p.dist[i - 1]), Y(p.ele[i - 1]));
      x.lineTo(X(p.dist[i]), Y(p.ele[i]));
      x.lineTo(X(p.dist[i]), H);
      x.fill();
    }
    plaat = { p, B, H, doek };
  }
  const x = c.getContext('2d'),
    hier = Math.max(1, Math.min(B - 1, Math.round(X(d))));
  x.clearRect(0, 0, B, H);
  x.globalAlpha = 1;
  x.drawImage(plaat.doek, 0, 0, hier, H, 0, 0, hier, H);
  x.globalAlpha = 0.55;
  x.drawImage(plaat.doek, hier, 0, B - hier, H, hier, 0, B - hier, H);
  x.globalAlpha = 1;
  for (const b of blokken || []) {
    // trainingsrit: streep in de kleur van de training onder elke klim
    if (b.soort !== 'interval') continue;
    x.fillStyle = { maximaal: '#35b594', omslag: '#7d9dff' }[b.kracht] || '#c08bdc';
    x.fillRect(X(b.van), H - 5 * dpr, X(b.tot) - X(b.van), 5 * dpr);
  }
  x.fillStyle = '#fff';
  x.fillRect(X(d) - dpr, 0, 2 * dpr, H);
}

const ACHTER = 80, // m
  VOOR = 420;
/** Hoogte op `d` meter; ervoor en erna loopt de weg vlak door. */
function hoogteBij(p, d) {
  const n = p.dist.length - 1;
  if (d <= 0) return p.ele[0];
  if (d >= p.dist[n]) return p.ele[n];
  let i = Math.min(n - 1, Math.floor((d / p.dist[n]) * n));
  while (i > 0 && p.dist[i] > d) i--;
  while (i < n - 1 && p.dist[i + 1] <= d) i++;
  return p.ele[i] + ((p.ele[i + 1] - p.ele[i]) * (d - p.dist[i])) / Math.max(0.01, p.dist[i + 1] - p.dist[i]);
}
/**
 * Wat komt eraan? De eerste plek binnen het beeld waar het over 50 meter duidelijk steiler wordt dan nu: { over, pct },
 * of null.
 */
export function straks(p, d) {
  const nu = (hoogteBij(p, d + 25) - hoogteBij(p, d - 25)) / 50,
    eind = Math.min(VOOR, p.dist.at(-1) - d) - 50;
  let beste = null;
  for (let s = 20; s <= eind; s += 10) {
    const pct = (hoogteBij(p, d + s + 50) - hoogteBij(p, d + s)) / 50;
    if (pct > Math.max(0.03, nu + 0.02) && (!beste || pct > beste.pct + 0.005)) beste = { over: s, pct };
    else if (beste && s > beste.over + 60) break; // de eerste steile plek, niet een nog steilere verderop
  }
  return beste;
}
/** De weg van 80 meter achter je tot 420 meter voor je. De schaal ligt vast: 10% ziet er altijd even steil uit. */
export function tekenHelling(c, p, d) {
  const [B, H, dpr] = maat(c);
  if (!B || !H) return;
  const x = c.getContext('2d'),
    X = m => ((m + ACHTER) / (ACHTER + VOOR)) * B,
    punten = [];
  for (let m = Math.ceil((d - ACHTER) / 10) * 10; m <= d + VOOR + 10; m += 10) punten.push([m - d, hoogteBij(p, m)]);
  punten.unshift([-ACHTER, hoogteBij(p, d - ACHTER)]);
  const hier = hoogteBij(p, d),
    laag = Math.min(...punten.map(q => q[1])),
    hoog = Math.max(...punten.map(q => q[1])),
    // 40 m hoogteverschil past altijd; is het meer, dan krimpt het beeld mee
    span = Math.max(40, hoog - laag),
    bodem = laag - (span - (hoog - laag)) * 0.35,
    Y = h => H - 8 * dpr - ((H - 18 * dpr) * (h - bodem)) / span;
  x.clearRect(0, 0, B, H);
  const vlak = new Path2D();
  vlak.moveTo(X(punten[0][0]), H);
  punten.forEach(q => vlak.lineTo(X(q[0]), Y(q[1])));
  vlak.lineTo(X(punten.at(-1)[0]), H);
  x.save();
  x.clip(vlak);
  for (let i = 1; i < punten.length; i++) {
    const m = d + (punten[i - 1][0] + punten[i][0]) / 2,
      u = Math.floor(X(punten[i - 1][0]));
    x.globalAlpha = m < d ? 0.45 : 1;
    x.fillStyle = vloeiend((hoogteBij(p, m + 25) - hoogteBij(p, m - 25)) / 50);
    x.fillRect(u, 0, Math.floor(X(punten[i][0])) - u + (m < d ? 0 : 1), H);
  }
  x.globalAlpha = 1;
  // elke 100 meter weg een streep, die onder je door schuift
  x.fillStyle = 'rgba(255,255,255,0.55)';
  for (let m = Math.ceil((d - ACHTER) / 100) * 100; m < d + VOOR; m += 100) x.fillRect(X(m - d), 0, dpr, H);
  x.restore();
  x.beginPath();
  punten.forEach((q, i) => (i ? x.lineTo(X(q[0]), Y(q[1])) : x.moveTo(X(q[0]), Y(q[1]))));
  x.lineWidth = 3 * dpr;
  x.lineJoin = 'round';
  x.strokeStyle = '#fbf0da';
  x.stroke();
  x.beginPath();
  x.arc(X(0), Y(hier), 6 * dpr, 0, 7);
  x.fillStyle = '#e3a92f';
  x.fill();
  x.lineWidth = 2.5 * dpr;
  x.strokeStyle = '#fff';
  x.stroke();
}
