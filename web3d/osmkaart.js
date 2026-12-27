// OpenStreetMap als ondergrond op een gewoon canvas (15.14): de grote kaart onderweg (routekaart.js) en de kaart van een
// voorgestelde rit (ritkaart.js). Zonder internet komt er niets, en dan tekent de aanroeper zijn eigen kaart.
// Regels van OpenStreetMap: bron vermelden (BRON) en alleen ophalen wat in beeld is.
export const BRON = '© OpenStreetMap-bijdragers';
const tegels = new Map(), // 'z/x/y' -> { beeld } of { wacht } of { fout }
  MAX = 420,
  WIJD = 40075016.686;
let gelukt = 0,
  mislukt = 0;
/** Pas opgeven als er na een paar pogingen nog geen enkel stuk binnen is. */
export const zonderInternet = () => !gelukt && mislukt >= 3;
export const nogEens = () => (mislukt = 0);

/** Iets grijzer en lichter dan het origineel, zodat de route eruit springt. */
function rustig(img) {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const x = c.getContext('2d');
  x.filter = 'saturate(.62) brightness(1.03) contrast(.94)';
  x.drawImage(img, 0, 0, 256, 256);
  return c;
}
/** Haalt een kaarttegel op en vraagt om opnieuw te tekenen als hij er is. */
function haal(sleutel, klaar) {
  const t = { wacht: true };
  tegels.set(sleutel, t);
  if (tegels.size > MAX) tegels.delete(tegels.keys().next().value);
  const img = new Image();
  img.crossOrigin = 'anonymous';
  img.onload = () => {
    gelukt++;
    t.wacht = false;
    t.beeld = rustig(img);
    klaar();
  };
  img.onerror = () => {
    mislukt++;
    t.wacht = false;
    t.fout = performance.now();
    klaar();
  };
  img.src = `https://tile.openstreetmap.org/${sleutel}.png`;
}
const kolom = (lon, n) => ((lon + 180) / 360) * n,
  rij = (lat, n) => (0.5 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / TWEEPI) * n,
  TWEEPI = Math.PI * 2;
const west = (x, n) => (x / n) * 360 - 180,
  noord = (y, n) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / n))) * 180) / Math.PI;

/**
 * Teken de kaart over het hele canvas (B x H beeldpunten). naar(lat, lon) -> [u, v] op het canvas; hoeken = { n, z, w, o } in
 * graden; dpr = beeldpunten per css-punt; opnieuw() wordt geroepen als er een stuk bij is. Geeft terug of er al iets staat.
 */
export function tekenOsm(x, B, H, { naar, hoeken, dpr = 1, opnieuw }) {
  const lat = (hoeken.n + hoeken.z) / 2,
    mpp = ((hoeken.o - hoeken.w) * WIJD * Math.cos((lat * Math.PI) / 180)) / 360 / B, // meters per beeldpunt
    fijn = Math.log2((WIJD * Math.cos((lat * Math.PI) / 180)) / (mpp * 256 * dpr)),
    z = Math.max(3, Math.min(18, Math.round(fijn + 0.1))),
    n = 2 ** z,
    x0 = Math.floor(kolom(hoeken.w, n)),
    x1 = Math.floor(kolom(hoeken.o, n)),
    y0 = Math.max(0, Math.floor(rij(hoeken.n, n))),
    y1 = Math.min(n - 1, Math.floor(rij(hoeken.z, n)));
  if ((x1 - x0 + 1) * (y1 - y0 + 1) > 140) return false;
  let iets = false;
  x.imageSmoothingQuality = 'high';
  const lijst = [];
  for (let i = x0; i <= x1; i++) for (let j = y0; j <= y1; j++) lijst.push([i, j]);
  // vanuit het midden naar buiten ophalen
  const mx = (x0 + x1) / 2,
    my = (y0 + y1) / 2;
  lijst.sort((a, b) => Math.hypot(a[0] - mx, a[1] - my) - Math.hypot(b[0] - mx, b[1] - my));
  for (const [i, j] of lijst) {
    const [u0, v0] = naar(noord(j, n), west(i, n)),
      [u1, v1] = naar(noord(j + 1, n), west(i + 1, n)),
      sleutel = `${z}/${((i % n) + n) % n}/${j}`;
    let t = tegels.get(sleutel);
    if (!t || (t.fout && performance.now() - t.fout > 30000)) {
      if (!zonderInternet() || !t) haal(sleutel, opnieuw);
      t = tegels.get(sleutel);
    }
    const vak = [Math.floor(u0), Math.floor(v0), Math.ceil(u1) - Math.floor(u0), Math.ceil(v1) - Math.floor(v0)];
    if (t?.beeld) {
      x.drawImage(t.beeld, ...vak);
      iets = true;
      continue;
    }
    // nog niet binnen: zolang het overeenkomstige stuk van een grovere kaart
    for (let k = 1; k <= 4; k++) {
      const f = 2 ** k,
        g = tegels.get(`${z - k}/${Math.floor(i / f)}/${Math.floor(j / f)}`);
      if (!g?.beeld) continue;
      const d = 256 / f;
      x.drawImage(g.beeld, (i % f) * d, (j % f) * d, d, d, ...vak);
      iets = true;
      break;
    }
  }
  return iets;
}
/** Bronvermelding rechtsonder. */
export function bron(x, B, H, dpr) {
  x.font = `600 ${11.5 * dpr}px Overpass, sans-serif`;
  const b = x.measureText(BRON).width + 14 * dpr;
  x.fillStyle = 'rgba(255,255,255,.86)';
  x.fillRect(B - b, H - 20 * dpr, b, 20 * dpr);
  x.fillStyle = '#3a3040';
  x.textAlign = 'left';
  x.textBaseline = 'middle';
  x.fillText(BRON, B - b + 7 * dpr, H - 9 * dpr);
}
