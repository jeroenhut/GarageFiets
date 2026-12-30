// Beginscherm (15.3): vrij fietsen of een training. Daaronder het scherm Vrij fietsen (13.4): kies een route en stap op. Het landschap onderin is het hoogteprofiel van de gekozen route: de lijn is de
// weg, de kleur is de helling. Erachter staat een foto uit de wereld zelf (omslag); is die er nog niet, dan tekent decor()
// een avondlandschap met de heuvels van deze route. De rit zelf begint in app3d.js (openRide).
import { hellingKleur } from './klim.js';
import { STREKEN, erbij, stand as rondeStand, schets } from './rondes.js';
const $ = s => document.querySelector(s);
const nl = (x, n = 1) => (+x || 0).toLocaleString('nl-NL', { minimumFractionDigits: n, maximumFractionDigits: n });
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

let doe, // { api, openRide, toast }
  routes = [],
  gekozen = null,
  ritten = [],
  poll = null,
  muis = null, // plek van de aanwijzer op het profiel (0 tot 1)
  stap = 0;
const profielen = new Map();

/**
 * Koppelt alle knoppen van het beginscherm. `functies` = wat app3d.js uitleent, zodat dit bestand zelf niets van de
 * rit hoeft te weten.
 */
export function begin(functies) {
  doe = functies;
  $('#mFiets').onclick = fiets;
  $('#mBouw').onclick = bouw;
  $('#mOver').onclick = () => blad($('#mBlad').hidden);
  $('#mBladDicht').onclick = () => blad(false);
  $('#pickGpx').onclick = () => $('#gpxInput').click();
  $('#gpxInput').onchange = importeer;
  $('#mTrainer').onclick = trainer;
  for (const b of document.querySelectorAll('#start [data-naar]')) b.onclick = () => window.gfTab(b.dataset.naar);
  const p = $('#mProfiel');
  p.onpointermove = e => {
    muis = Math.max(0, Math.min(1, e.offsetX / p.clientWidth));
    teken();
  };
  p.onpointerleave = () => {
    muis = null;
    teken();
  };
  new ResizeObserver(() => teken(true)).observe($('#lib'));
  document.addEventListener('keydown', toets);
}

/** Lijst en gegevens ophalen. Zolang er ergens gebouwd wordt, elke paar seconden opnieuw. */
export async function laad() {
  clearTimeout(poll);
  const [alles, rondes] = await Promise.all([doe.api('/api3d/worlds'), doe.api('/api3d/rondes').catch(() => [])]);
  let onthouden = null;
  try {
    onthouden = localStorage.getItem('gf3d.route');
  } catch {}
  // gebieden en trainingsritten staan bij Training
  routes = erbij(
    alles.filter(r => !r.gebied && (!r.rit || r.ronde)),
    rondes
  );
  const eigen = routes.filter(r => !r.builtin && !r.nieuw);
  const wie =
    routes.find(r => r.slug === (gekozen?.slug || onthouden)) || eigen.find(r => r.ready) || eigen[0] || routes[0];
  lijst();
  kies(wie, false);
  begin2(alles.filter(r => r.rit && !r.ronde));
  if (routes.some(bezig)) poll = setTimeout(() => laad().catch(() => {}), 3000);
  doe
    .api('/gf/api/rides')
    .then(r => {
      ritten = r;
      cijfers();
    })
    .catch(() => {});
  sensoren();
}
/** Beginscherm: onder elke keuze meteen verder met de laatste route of training. */
function begin2(trainingen) {
  const zet = (knop, r) => {
    knop.hidden = !r;
    if (!r) return;
    knop.textContent = `Verder met ${r.name}`;
    knop.onclick = () => doe.openRide(r.slug, r.name);
  };
  let laatst = null;
  try {
    laatst = localStorage.getItem('gf3d.laatsteRit');
  } catch {}
  zet($('#sVrijVerder'), gekozen?.ready ? gekozen : null);
  const klaar = trainingen.filter(r => r.ready);
  zet($('#sTrainVerder'), klaar.find(r => r.slug === laatst) || klaar[0]);
}
export const heeftFoto = slug => {
  const r = routes.find(q => q.slug === slug);
  return !r || !!r.omslag || !!r.builtin;
};
const bezig = r => {
  if (r?.nieuw) return r.ronde.stand === 'bezig';
  const w = r?.world || {};
  return w.state === 'queued' || (w.state === 'building' && Date.now() / 1000 - (w.updated || 0) < 120);
};
const naam = r => r.name;

function stand(r) {
  if (r.nieuw) return rondeStand(r.ronde);
  const w = r.world || {};
  if (w.state === 'queued') return 'Wacht op de pc';
  if (bezig(r)) return `Bouwt: ${w.stage || 'bezig'}, ${w.pct ?? 0}%`;
  if (w.state === 'error') return 'Bouwen is mislukt';
  return r.ready ? '' : 'Nog geen wereld';
}
/** Tekent de lijst met routes, in groepen. */
function lijst() {
  const groep = (kop, rij) =>
    rij.length
      ? `<h2>${kop}</h2><ul>${rij
          .map(
            r =>
              `<li><button data-slug="${esc(r.slug)}"><span class="n">${esc(naam(r))}</span><span class="k">${r.nieuw ? nl(r.length / 1000, 0) : nl((r.length || 0) / 1000)} km</span>${
                stand(r) ? `<span class="s">${esc(stand(r))}</span>` : ''
              }</button></li>`
          )
          .join('')}</ul>`
      : '';
  const eigen = routes.filter(r => !r.builtin && !r.ronde);
  $('#mLijst').innerHTML =
    (eigen.length
      ? groep('Mijn routes', eigen)
      : '<h2>Mijn routes</h2><p>Nog geen eigen route. Voeg een GPX-bestand toe, of teken er een bij Route maken.</p>') +
    STREKEN.map(s =>
      groep(
        `Klimmen in ${s === 'Ardennen' ? 'de Ardennen' : s}`,
        routes.filter(r => r.ronde?.streek === s)
      )
    ).join('') +
    groep(
      'Proefritten',
      routes.filter(r => r.builtin)
    );
  for (const b of $('#mLijst').querySelectorAll('button')) {
    b.onclick = () => kies(routes.find(r => r.slug === b.dataset.slug));
    b.ondblclick = fiets;
  }
}

/** Kiest een route: foto, hoogteprofiel en knoppen volgen, en de keuze wordt onthouden. */
function kies(r, scroll = true) {
  if (!r) return;
  const anders = gekozen?.slug !== r.slug || !!gekozen.nieuw !== !!r.nieuw;
  gekozen = r;
  try {
    localStorage.setItem('gf3d.route', r.slug);
  } catch {}
  for (const b of $('#mLijst').querySelectorAll('button')) {
    const aan = b.dataset.slug === r.slug;
    b.setAttribute('aria-current', aan);
    if (aan && (scroll || anders)) b.scrollIntoView({ block: 'nearest' });
  }
  $('#mNaam').textContent = naam(r);
  $('#mKeuze').classList.toggle('lang', naam(r).length > 14);
  $('#mFiets').hidden = !r.ready;
  $('#mBouw').hidden = bezig(r) || (r.ready && !r.builtin) || r.builtin;
  const door = r.ronde?.gebied;
  $('#mBouw').textContent = door ? `${door} bouwen` : r.nieuw ? 'Ronde maken en bouwen' : 'Wereld bouwen';
  $('#mOver').hidden = !r.ready && r.world?.state !== 'error';
  if ($('#mOver').hidden) blad(false);
  const s = stand(r);
  $('#mStand').textContent =
    r.nieuw && !s
      ? door
        ? `Deze ronde loopt door het trainingsgebied ${door}. Dat bouwt de pc één keer; daarna zijn alle rondes en trainingen daar klaar.`
        : 'Eerst zoekt de app de route op de kaart, daarna bouwt de pc de wereld.'
      : r.world?.state === 'error'
        ? 'Bouwen is mislukt: ' + r.world.error
        : s && !r.ready
          ? s
          : '';
  const w = r.world || {};
  $('#mBalk').hidden = !(w.state === 'building' && bezig(r));
  $('#mBalk i').style.width = `${w.pct || 0}%`;
  cijfers();
  if (anders) {
    foto(r);
    if (!$('#mBlad').hidden) vulBlad();
  }
  if (anders || bezig(r)) {
    profiel(r).then(p => {
      if (gekozen === r || gekozen?.slug === r.slug) {
        if (anders) optrekken();
        else teken();
      }
      return p;
    });
  }
}
function cijfers() {
  const r = gekozen;
  if (!r) return;
  $('#mCijfers').textContent =
    `${r.nieuw ? 'Ongeveer ' : ''}${nl((r.length || 0) / 1000, r.nieuw ? 0 : 1)} kilometer${r.climb != null ? `, ${nl(r.climb, 0)} meter klimmen` : ''}`;
  const rit = ritten.find(q => String(q.id || '').endsWith('_' + r.slug) || q.slug === r.slug);
  const tekst = r.description || '';
  $('#mTekst').textContent = rit
    ? `Laatst gereden op ${new Date(rit.date * 1000).toLocaleDateString('nl-NL', { day: 'numeric', month: 'long' })}: ${nl(rit.seconds / 60, 0)} minuten, gemiddeld ${nl(rit.avg_power, 0)} watt.`
    : tekst && tekst.replace(/\.?$/, '.');
}

// ------------------------------------------------------------------ acties
function fiets() {
  if (!gekozen?.ready) return;
  blad(false);
  doe.openRide(gekozen.slug, naam(gekozen));
}
async function bouw() {
  try {
    await doe.api(gekozen.nieuw ? `/api3d/rondes/${gekozen.ronde.id}` : `/api3d/worlds/${gekozen.slug}/build`, {
      method: 'POST',
    });
    await laad();
  } catch (e) {
    doe.toast('Bouwen lukt niet: ' + e.message);
  }
}
/** Voegt een GPX-bestand toe en kiest die route meteen. */
async function importeer(e) {
  const file = e.target.files[0];
  if (!file) return;
  const status = $('#gpxStatus');
  $('#pickGpx').disabled = true;
  const data = new FormData();
  data.append('file', file);
  try {
    status.textContent = 'GPX inlezen…';
    const route = await doe.api('/gf/api/routes/import', { method: 'POST', headers: {}, body: data });
    gekozen = null;
    try {
      localStorage.setItem('gf3d.route', route.slug);
    } catch {}
    await laad();
    status.textContent = 'Toegevoegd. Bouw nu de wereld.';
  } catch (err) {
    status.textContent = 'Toevoegen is mislukt: ' + err.message;
  } finally {
    e.target.value = '';
    $('#pickGpx').disabled = false;
  }
}
async function sensoren() {
  try {
    const s = await doe.api('/gf/api/sensors');
    // De simulator staat klaar zolang er geen echte trainer is. Tot 15.10 telde die als verbonden en deed de knop niets.
    const goed = !s.sim && s.trainer.startsWith('verbonden');
    $('#mTrainer').textContent = goed ? 'Trainer ' + s.trainer : 'Trainer verbinden';
    $('#mTrainer').title = goed ? 'Klik om opnieuw te verbinden' : '';
    $('#mTrainer').classList.toggle('goed', goed);
  } catch {}
}
/** Verbindt met de trainer en laat zien of het gelukt is. */
async function trainer() {
  const b = $('#mTrainer');
  b.disabled = true;
  b.classList.remove('goed');
  b.textContent = 'Trainer zoeken…';
  try {
    const r = await doe.api('/gf/api/trainer/connect', { method: 'POST' });
    if (!r.ok) doe.toast('Trainer: ' + r.status);
  } catch (e) {
    doe.toast(e.message);
  }
  b.disabled = false;
  sensoren();
}
/** Pijltjes door de routelijst, Esc sluit het blad. */
function toets(e) {
  if (!$('#lib').classList.contains('on') || document.body.classList.contains('riding')) return;
  if (['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key === 'Escape') blad(false);
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  const volgorde = [...$('#mLijst').querySelectorAll('button')],
    i = volgorde.findIndex(b => b.dataset.slug === gekozen?.slug),
    b = volgorde[Math.max(0, Math.min(volgorde.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)))];
  e.preventDefault();
  b?.focus();
  b?.click();
}

// ------------------------------------------------------------------ foto achter het profiel
const VAST = r => (r.europe ? `/static3d/packs/europa/preview/${r.europe}.jpg` : null);
/** Zet de foto van de route op de achtergrond, pas als hij geladen is. */
function foto(r) {
  const url = r.omslag ? `/api3d/worlds/${r.slug}/omslag.jpg?v=${r.omslag}` : VAST(r);
  document.body.style.setProperty('--omslag', url ? `url("${url}")` : 'none');
  const oud = $('#mFoto .aan');
  if (!url) return void oud?.classList.remove('aan');
  const img = new Image();
  img.alt = '';
  img.onload = () => {
    if (gekozen?.slug !== r.slug) return;
    $('#mFoto').append(img);
    img.offsetWidth; // laat de overgang beginnen
    img.classList.add('aan');
    oud?.classList.remove('aan');
    setTimeout(() => oud?.remove(), 700);
  };
  img.src = url;
}

// ------------------------------------------------------------------ profiel als landschap
async function profiel(r) {
  const sleutel = r.nieuw ? r.slug + '?' : r.slug;
  if (profielen.has(sleutel)) return profielen.get(sleutel);
  const p = r.nieuw ? schets(r.ronde) : (await doe.api(`/api3d/routes/${r.slug}`)).profile;
  const n = 640,
    L = p.dist.at(-1),
    h = new Float32Array(n + 1);
  for (let i = 0, k = 0; i <= n; i++) {
    const d = (L * i) / n;
    while (k < p.dist.length - 2 && p.dist[k + 1] < d) k++;
    const t = (d - p.dist[k]) / Math.max(1e-6, p.dist[k + 1] - p.dist[k]);
    h[i] = p.ele[k] + (p.ele[k + 1] - p.ele[k]) * Math.max(0, Math.min(1, t));
  }
  // helling over een stukje weg, anders kleurt elke hobbel
  const w = Math.max(1, Math.round((n * 60) / L));
  const g = Array.from({ length: n + 1 }, (_, i) => {
    const a = Math.max(0, i - w),
      b = Math.min(n, i + w);
    return (h[b] - h[a]) / ((L * (b - a)) / n);
  });
  let laag = Infinity,
    hoog = -Infinity;
  for (const v of h) {
    laag = Math.min(laag, v);
    hoog = Math.max(hoog, v);
  }
  const uit = { L, h, g, n, laag, hoog, top: h.indexOf(hoog) };
  profielen.set(sleutel, uit);
  return uit;
}
/** Bij een andere route trekt het landschap in een halve seconde op tot de juiste hoogte. */
function optrekken() {
  cancelAnimationFrame(stap);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return teken(true);
  const t0 = performance.now();
  const f = () => {
    const t = Math.min(1, (performance.now() - t0) / 520);
    teken(true, 1 - (1 - t) ** 3);
    if (t < 1) stap = requestAnimationFrame(f);
  };
  f();
}
/** Maakt een canvas scherp op elk beeldscherm. -> [tekenvlak, breedte, hoogte] */
function doek(c) {
  const dpr = Math.min(2, devicePixelRatio || 1),
    w = c.clientWidth,
    h = c.clientHeight;
  if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) {
    c.width = Math.round(w * dpr);
    c.height = Math.round(h * dpr);
  }
  const x = c.getContext('2d');
  x.setTransform(dpr, 0, 0, dpr, 0, 0);
  x.clearRect(0, 0, w, h);
  return [x, w, h];
}
/**
 * Tekent het hoogteprofiel als landschap. `ook` = ook het decor opnieuw, `groei` = hoe ver de animatie is (0 tot 1).
 */
function teken(ook, groei = 1) {
  const r = gekozen,
    p = r && profielen.get(r.nieuw ? r.slug + '?' : r.slug);
  if (!p || !$('#lib').classList.contains('on')) return;
  if (ook) decor(p, groei);
  const [x, W, H] = doek($('#mProfiel'));
  if (!W) return;
  // hoogte: minstens 60 m bereik, anders wordt een vlakke polder een bergrit
  const bereik = Math.max(60, p.hoog - p.laag),
    voet = 58,
    ruimte = H - voet - 46;
  const X = i => (W * i) / p.n,
    Y = i => H - voet - (ruimte * groei * (p.h[i] - p.laag)) / bereik;
  // grond
  x.beginPath();
  x.moveTo(0, H);
  for (let i = 0; i <= p.n; i++) x.lineTo(X(i), Y(i));
  x.lineTo(W, H);
  x.closePath();
  const grond = x.createLinearGradient(0, H - voet - ruimte, 0, H);
  grond.addColorStop(0, '#2b2036');
  grond.addColorStop(1, '#17101d');
  x.fillStyle = grond;
  x.fill();
  // tijdens het bouwen loopt de grond van links naar rechts vol
  const pct = bezig(r) ? (r.world.pct || 0) / 100 : null;
  if (pct !== null) {
    x.save();
    x.clip();
    x.fillStyle = '#e3a92f33';
    x.fillRect(0, 0, W * pct, H);
    x.restore();
  }
  // de weg, gekleurd naar helling
  x.lineWidth = 6;
  x.lineCap = 'butt';
  x.lineJoin = 'round';
  for (let i = 0; i < p.n;) {
    const k = hellingKleur(p.g[i]);
    let j = i + 1;
    while (j < p.n && hellingKleur(p.g[j]) === k) j++;
    x.strokeStyle = k;
    x.globalAlpha = r.ready ? 1 : 0.45;
    x.beginPath();
    x.moveTo(X(i), Y(i));
    for (let q = i + 1; q <= j; q++) x.lineTo(X(q), Y(q));
    x.stroke();
    i = j;
  }
  x.globalAlpha = 1;
  // kilometers
  const km = p.L / 1000,
    stapKm = [0.25, 0.5, 1, 2, 5, 10, 20, 50].find(s => km / s <= Math.max(3, W / 170)) || 100;
  const letter = Math.max(14, Math.min(19, W / 136));
  x.font = `500 ${letter}px Overpass, sans-serif`;
  x.fillStyle = '#b9a9c4';
  x.textBaseline = 'alphabetic';
  for (let k = stapKm; k < km - stapKm * 0.35; k += stapKm) {
    const px = (W * k) / km;
    x.textAlign = 'center';
    x.fillText(nl(k, k % 1 ? ((k * 10) % 1 ? 2 : 1) : 0) + ' km', px, H - 16);
  }
  // hoogste punt
  if (p.hoog - p.laag > 12 && groei === 1 && muis === null) {
    const px = Math.max(40, Math.min(W - 40, X(p.top)));
    x.textAlign = 'center';
    x.font = `700 ${letter + 2}px Overpass, sans-serif`;
    x.lineWidth = 4;
    x.strokeStyle = '#1e1628cc';
    x.strokeText(`${Math.round(p.hoog)} m`, px, Y(p.top) - 16);
    x.fillStyle = '#fbf0da';
    x.fillText(`${Math.round(p.hoog)} m`, px, Y(p.top) - 16);
  }
  // fietser op de weg: aan het begin, of onder de aanwijzer
  const i = Math.round((muis ?? 0.018) * p.n);
  fietser(
    x,
    X(i),
    Y(i) - 3,
    Math.atan2(Y(Math.min(p.n, i + 3)) - Y(Math.max(0, i - 3)), X(6)),
    muis === null ? 1 : 1.15
  );
  const punt = $('#mPunt');
  punt.hidden = muis === null;
  if (muis !== null) {
    punt.textContent = `${nl((p.L * muis) / 1000)} km, ${Math.round(p.h[i])} m hoog, ${nl(p.g[i] * 100)}%`;
    punt.style.left = Math.max(110, Math.min(W - 110, X(i))) + 'px';
    punt.style.bottom = H - Y(i) + 52 + 'px';
  }
}
/** Klein fietsertje op het hoogteprofiel. */
function fietser(x, px, py, hoek, s) {
  x.save();
  x.translate(px, py);
  x.rotate(hoek);
  x.scale(s, s);
  x.strokeStyle = x.fillStyle = '#fbf0da';
  x.lineWidth = 2.4;
  x.lineCap = x.lineJoin = 'round';
  const lijn = (...q) => {
    x.beginPath();
    q.forEach(([a, b], k) => (k ? x.lineTo(a, b) : x.moveTo(a, b)));
    x.stroke();
  };
  for (const w of [-10, 11]) {
    x.beginPath();
    x.arc(w, -8, 7, 0, 7);
    x.stroke();
  }
  lijn([-10, -8], [-4, -19], [8, -19], [0, -8], [-10, -8]);
  lijn([11, -8], [8, -21], [13, -21]);
  lijn([0, -8], [2, -15], [-5, -21], [5, -31], [12, -22]); // been, rug, arm
  x.beginPath();
  x.arc(9, -36, 4.2, 0, 7);
  x.fill();
  x.restore();
}

// ------------------------------------------------------------------ avondlandschap zonder foto
function decor(p, groei) {
  const [x, W, H] = doek($('#mLand'));
  if (!W) return;
  const lucht = x.createLinearGradient(0, 0, 0, H);
  for (const [t, k] of [
    [0, '#6d86b8'],
    [0.34, '#b9b5cb'],
    [0.56, '#f0cfae'],
    [0.72, '#f3b878'],
    [1, '#d98a55'],
  ])
    lucht.addColorStop(t, k);
  x.fillStyle = lucht;
  x.fillRect(0, 0, W, H);
  const zx = W * 0.6,
    zy = H * 0.55,
    zon = x.createRadialGradient(zx, zy, 0, zx, zy, H * 0.6);
  zon.addColorStop(0, '#fff3d4');
  zon.addColorStop(0.045, '#fff0cc');
  zon.addColorStop(0.06, '#ffe6b1aa');
  zon.addColorStop(1, '#ffd9a000');
  x.fillStyle = zon;
  x.fillRect(0, 0, W, H);
  // drie rijen heuvels met de vorm van deze route, steeds dichterbij en donkerder, met bomen op de kam
  let zaad = 7;
  const toeval = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;
  const bereik = Math.max(60, p.hoog - p.laag);
  [
    ['#b98f8d', 0.6, 0.13, 0.35, 0],
    ['#8a6a7c', 0.68, 0.17, 0.62, 5],
    ['#5b4560', 0.77, 0.2, 0.12, 9],
  ].forEach(([kleur, basis, hoogte, schuif, boom]) => {
    const Y = px => {
      const t = ((px / W) * 0.8 + schuif) % 2, // heen en terug, zodat er geen sprong in de kam zit
        q = (t > 1 ? 2 - t : t) * (p.n - 0.001),
        i = Math.floor(q);
      const v = (p.h[i] * (1 - (q - i)) + p.h[Math.min(p.n, i + 1)] * (q - i) - p.laag) / bereik;
      return H * (basis - hoogte * v * groei) + Math.sin(px / 170 + schuif * 9) * 9 + Math.sin(px / 61) * 3;
    };
    x.fillStyle = kleur;
    x.beginPath();
    x.moveTo(0, H);
    for (let px = 0; px <= W + 8; px += 8) x.lineTo(px, Y(px));
    x.lineTo(W, H);
    x.fill();
    if (!boom) return;
    for (let px = 0; px < W; px += boom * (0.6 + toeval() * 5)) {
      const y = Y(px),
        s = boom * (0.7 + toeval() * 1.1),
        hoog = toeval() < 0.25 ? 2.4 : 1;
      x.beginPath();
      x.ellipse(px, y - s * hoog * 0.9, s * (hoog > 1 ? 0.55 : 1), s * hoog, 0, 0, 7);
      x.fill();
    }
  });
}

// ------------------------------------------------------------------ over deze wereld
function blad(open) {
  $('#mBlad').hidden = !open;
  $('#mOver').setAttribute('aria-expanded', open);
  if (open) {
    vulBlad();
    $('#mBladDicht').focus();
  }
}
const GEWAS = {
  wheat: 'Tarwe',
  barley: 'Gerst',
  maize: 'Maïs',
  roots: 'Bladgewassen',
  sunflower: 'Zonnebloemen',
  rape: 'Koolzaad',
  meadow: 'Weide',
  vine: 'Wijngaard',
  apple: 'Boomgaard',
  olive: 'Olijfgaard',
  forest: 'Bos',
  heather: 'Heide',
  reeds: 'Riet',
  fallow: 'Braakland',
};
/** Vult het blad met details over de gebouwde wereld. */
function vulBlad() {
  const r = gekozen,
    s = r.world?.stats || {},
    g = s.gebouwbronnen,
    eu = s.europa,
    regels = [];
  const regel = (k, v) => v && regels.push(`<dt>${k}</dt><dd>${v}</dd>`);
  if (r.world?.state === 'error') regel('Fout', esc(r.world.error));
  if (r.verouderd?.length) regel('Verouderd', `Opnieuw bouwen geeft deze wereld ${r.verouderd.map(esc).join(' en ')}.`);
  if (s.buildings != null)
    regel(
      'In deze wereld',
      `${nl(s.buildings, 0)} gebouwen, ${nl(s.trees || 0, 0)} bomen en ${nl(s.objects || 0, 0)} andere voorwerpen`
    );
  if (eu) regel('Streek', esc(eu.styles.join(', ')));
  regel('Hoogte', esc(s.hoogtebron || ''));
  if (g)
    regel(
      'Echte gebouwen',
      (g.bronnen || [])
        .map(
          b =>
            `${nl(b.aantal, 0)} ${b.soort === 'dak' ? 'met hun echte dak' : 'met gemeten hoogte'}<small>${esc(b.credit || b.naam)}</small>`
        )
        .join('') || 'Geen gevonden; alles komt uit OpenStreetMap'
    );
  for (const [k, v] of Object.entries(g?.fouten || {})) regel('Ging niet goed', `${esc(k)}: ${esc(v)}`);
  if (s.check)
    regel(
      'Vrij gemaakt voor de weg',
      `${nl(s.check.buildings_moved, 0)} huizen verschoven, ${nl(s.check.buildings_removed, 0)} weggelaten, ${nl(s.check.objects_moved + s.check.objects_removed, 0)} voorwerpen verplaatst of weggelaten`
    );
  regel('Kaartgegevens', `© OpenStreetMap contributors${s.ortho_tiles ? ', met luchtfoto als ondergrond' : ''}`);
  const modellen = r.europe || eu ? '/static3d/packs/europa/index.html' : '';
  $('#mBladInhoud').innerHTML = `<dl>${regels.join('')}</dl>
    <div class="row">${r.builtin ? '' : '<button class="b" id="mOpnieuw">Opnieuw bouwen</button>'}
    ${modellen ? `<a class="b" href="${modellen}" target="_blank" rel="noopener">3D-modellen bekijken</a>` : ''}
    <a class="b" href="/static3d/atelier.html" target="_blank" rel="noopener">Fiets en renner bekijken</a></div>
    ${eu && !r.europe ? '<details id="mKeuzes"><summary>Keuzes per gebouw en akker</summary><div></div></details>' : ''}`;
  const o = $('#mOpnieuw');
  if (o) {
    o.disabled = bezig(r);
    o.onclick = () => {
      blad(false);
      bouw();
    };
  }
  const k = $('#mKeuzes');
  if (k) k.ontoggle = () => k.open && keuzes(k, r);
}
/** Laat zien waarop de bouwer zijn keuzes baseerde (keuzes.json). Pas ophalen als iemand het openklapt. */
async function keuzes(el, r) {
  if (el.dataset.klaar) return;
  const root = el.querySelector('div');
  root.textContent = 'Ophalen…';
  try {
    const j = await doe.api('/worlds/' + encodeURIComponent(r.slug) + '/keuzes.json');
    const akkers = new Map();
    for (const f of j.fields) {
      const n = GEWAS[f.type] || f.type;
      akkers.set(n, (akkers.get(n) || 0) + 1);
    }
    const bron = b =>
      [
        b.tag ? 'kaart' : '',
        b.photo ? 'zijbeeld' : '',
        b.ortho ? 'luchtfoto' : '',
        b.heightSource && b.heightSource !== 'model' ? 'hoogte: ' + esc(b.heightSource) : '',
      ]
        .filter(Boolean)
        .join(', ') || 'streek en vorm';
    root.innerHTML = `<p>${[...akkers].map(([k, n]) => `${n} keer ${esc(k.toLowerCase())}`).join(', ')}.</p>
      <table><thead><tr><th>Plek</th><th>Model</th><th>Gevel en dak</th><th>Aanwijzing</th></tr></thead><tbody>${j.buildings
        .slice(0, 100)
        .map(
          b =>
            `<tr><td>${nl(b.m / 1000, 2)} km ${b.side === 'left' ? 'links' : 'rechts'}</td><td>${b.model === 'kerk' ? 'kerk' : `<a href="/static3d/packs/europa/index.html#${encodeURIComponent(b.model)}" target="_blank" rel="noopener">${esc(b.model.replace('_', ' '))}</a>`}</td><td>${esc(b.wall.replace('eu_', ''))}, ${esc(b.roof.replace('eu_', ''))}</td><td>${bron(b)}</td></tr>`
        )
        .join('')}</tbody></table>
      ${j.buildings.length > 100 ? '<p>Dit zijn de eerste 100 gebouwen.</p>' : ''}
      <p><a href="/worlds/${esc(r.slug)}/keuzes.json" target="_blank" rel="noopener">Alle keuzes als bestand (JSON)</a></p>`;
    el.dataset.klaar = '1';
  } catch (e) {
    root.textContent = 'Ophalen lukt niet: ' + e.message;
  }
}
