// Garagefiets 3D · rijscherm: routelijst, startscherm, HUD, pauzemenu, toetsen, demo (zelf rijdend) en de
// websocket naar de rit op de server (/gf/ws/ride/<slug>). De fysica van een echte rit draait op de server
// (app/server.py); de demo rekent zelf (steadyV, cornerCap). De 3D-scène zit in world3d.js.
import * as Logboek from './logboek.js'; // eerst: ziet dan ook fouten bij het opstarten
import { seasonSetting } from './daylight.js';
import { stops } from './larioStops.js';
import { runTour } from './controle.js';
import * as Opmerking from './opmerking.js';
import * as Menu from './menu.js';
import * as Bouwbalk from './bouwbalk.js';
import * as Trainen from './trainen.js';
import { hellingLicht, toonKlim, vindKlimmen } from './klim.js';
import { straks, tekenHelling, tekenProfiel } from './hoogtelijnen.js';
import { zoomKaart } from './minimap.js';
import * as Training from './trainingbeeld.js';
import * as Kaart from './routekaart.js';
import { computer, kiesProfiel } from './profiel.js';
import { tekenToetsen } from './toetsen.js';
import { Kijken } from './kijken.js';
import * as Testronde from './testronde.js';
const seasonMenu = document.querySelector('#season');
seasonMenu.value = seasonSetting();
seasonMenu.onchange = () => localStorage.setItem('gf3d.season', seasonMenu.value);
const World = await import('./world3d.js');

const $ = s => document.querySelector(s);
const weatherMenu = $('#weather');
weatherMenu.value = World.setWeather(localStorage.getItem('gf3d.weather'));
weatherMenu.onchange = () => localStorage.setItem('gf3d.weather', World.setWeather(weatherMenu.value));
const api = async (url, opt = {}) => {
  const r = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...opt });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.detail || r.statusText), { status: r.status });
  return j;
};
const mode = $('#apiMode');
mode.value = localStorage.getItem('gf3d.renderer') === 'gl' ? 'gl' : 'auto';
mode.onchange = () => {
  localStorage.setItem('gf3d.renderer', mode.value);
  location.reload();
};
// Soort computer en tempo (profiel.js). Geldt alleen voor deze computer: een desktop en een laptop kiezen elk voor zich.
const profielMode = $('#profielMode'),
  tempoMode = $('#tempoMode');
for (const [el, sleutel] of [
  [profielMode, 'gf3d.profiel'],
  [tempoMode, 'gf3d.tempo'],
]) {
  const bewaard = localStorage.getItem(sleutel);
  el.value = [...el.options].some(o => o.value === bewaard) ? bewaard : 'auto';
  el.onchange = () => {
    localStorage.setItem(sleutel, el.value);
    location.reload();
  };
}
setTimeout(async () => {
  const { soort, naam } = await computer(),
    nu = kiesProfiel(profielMode.value, soort),
    herkend = { laptop: 'Herkend als laptop', desktop: 'Herkend als desktop' }[soort] || 'Niet zeker herkend';
  $('#profielState').textContent =
    `${herkend}${naam ? ` (${naam})` : ''}. In gebruik: ${profielMode.querySelector(`[value=${nu}]`).textContent.split(',')[0].toLowerCase()}.` +
    (soort === 'onbekend' && profielMode.value === 'auto' ? ' Loopt het niet soepel, kies dan zelf Laptop.' : '');
  if (nu !== 'desktop' && !localStorage.getItem('gf3d.effecten')) effectMode.value = 'licht';
}, 1500);
const lookMode = $('#lookMode');
lookMode.value = ['nieuw', 'klassiek'].includes(localStorage.getItem('gf3d.look'))
  ? localStorage.getItem('gf3d.look')
  : 'auto';
lookMode.onchange = () => {
  localStorage.setItem('gf3d.look', lookMode.value);
  location.reload();
};
const randenMode = $('#randenMode');
randenMode.value = localStorage.getItem('gf3d.randen') || 'vloeiend';
randenMode.onchange = () => {
  localStorage.setItem('gf3d.randen', randenMode.value);
  location.reload();
};
const effectMode = $('#effectMode');
effectMode.value = localStorage.getItem('gf3d.effecten') || 'aan';
effectMode.onchange = () => {
  localStorage.setItem('gf3d.effecten', effectMode.value);
  location.reload();
};
const levenMode = $('#levenMode');
levenMode.value = localStorage.getItem('gf3d.leven') || 'rustig';
levenMode.onchange = () => {
  localStorage.setItem('gf3d.leven', levenMode.value);
  World.herzetLeven();
};
window.addEventListener('gf-renderer', e => {
  $('#apiRide').textContent = $('#apiState').textContent = e.detail;
});
const km2 = m => (m / 1000).toFixed(2);
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const fmt = s => {
  s = Math.round(s);
  const h = Math.floor(s / 3600),
    m = Math.floor((s % 3600) / 60),
    x = String(s % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`;
};
const ZC = ['--z1', '--z2', '--z3', '--z4', '--z5', '--z6', '--z7'].map(v =>
  getComputedStyle(document.documentElement).getPropertyValue(v).trim()
);
let CFG = null,
  ws = null,
  R = { state: 'idle' };
function toast(t) {
  const e = $('#toast');
  e.textContent = t;
  e.classList.add('on');
  clearTimeout(toast.h);
  toast.h = setTimeout(() => e.classList.remove('on'), Math.max(2500, t.length * 80));
}

// ------------------------------------------------------------------ bibliotheek
let saveRider = Promise.resolve();
for (const id of ['#riderType', '#pauseRider'])
  for (const option of ['shell', 'lens']) {
    $(id + option).onchange = e => {
      CFG.shared.avatar[option] = e.target.value;
      setRider(CFG.shared.avatar.rider);
    };
  }
/** Kiest een renner en past helm, bril en kleding aan in alle keuzelijsten en in de wereld. */
async function setRider(kind, save = true) {
  CFG.shared.avatar.rider = kind;
  $('#riderType').value = $('#pauseRider').value = kind;
  const { shell = 'vent', lens = 'ice' } = CFG.shared.avatar;
  for (const id of ['#riderType', '#pauseRider']) {
    $(id + 'shell').value = shell;
    $(id + 'lens').value = lens;
  }
  $('#viewCube').href = '/static3d/atelier.html?' + new URLSearchParams({ shell, lens }) + '#' + kind;
  if (save)
    saveRider = saveRider
      .then(() =>
        api('/gf/api/config', {
          method: 'POST',
          body: JSON.stringify({ shared: { avatar: { rider: kind, shell, lens } } }),
        })
      )
      .catch(() => toast('Fietser kon niet worden opgeslagen'));
  try {
    await World.chooseRider(CFG.shared.avatar);
  } catch (err) {
    console.error(err);
    toast('Fietser laden mislukt');
  }
}
for (const id of ['#riderType', '#pauseRider']) $(id).onchange = e => setRider(e.target.value);

/** Vraagt elke bron van echte gebouwen om één vakje en laat zien wat er terugkomt. */
async function testGebouwen() {
  const uit = $('#gebouwUitslag');
  uit.textContent = 'Bronnen testen, dit duurt hooguit een minuut…';
  try {
    const rij = await api('/api3d/gebouwen/test', { method: 'POST' });
    uit.innerHTML = rij
      .map(
        b =>
          `${b.ok ? '✓' : '✗'} <b>${esc(b.land)}</b> (${esc(b.naam)}): ${b.ok ? `${b.aantal} gebouwen in ${b.seconden} s` : esc(b.melding)}`
      )
      .join('<br>');
  } catch (e) {
    uit.textContent = 'Testen mislukt: ' + e.message;
  }
}
/** Haalt instellingen en routes op voor het startscherm. Draait opnieuw als je terugkomt uit een rit. */
async function loadList() {
  CFG = await api('/gf/api/config');
  $('#who').textContent = `${CFG.host} · ${CFG.library}`;
  const w3 = CFG.shared.world3d || {};
  $('#optOrtho').checked = w3.ortho !== false;
  $('#optOrtho').onchange = () =>
    api('/gf/api/config', {
      method: 'POST',
      body: JSON.stringify({ shared: { world3d: { ortho: $('#optOrtho').checked } } }),
    });
  $('#optGebouwen').checked = w3.gebouwen3d !== false;
  $('#optGebouwen').onchange = () =>
    api('/gf/api/config', {
      method: 'POST',
      body: JSON.stringify({ shared: { world3d: { gebouwen3d: $('#optGebouwen').checked } } }),
    });
  $('#testGebouwen').onclick = testGebouwen;
  $('#ionTok').value = w3.ion_token || (CFG.shared.unreal || {}).ion_token || '';
  await Menu.laad();
}
Menu.begin({
  api,
  toast,
  openRide: (slug, naam) =>
    openRide(slug, naam).catch(e => {
      leave();
      toast('Laden mislukt: ' + e.message);
      console.error(e);
    }),
});

Logboek.begin(() => ({ rit: R.slug, stand: R.state, d: World.state.d || 0, stats: World.stats() }));
for (const b of document.querySelectorAll('.logKnop'))
  b.onclick = () => Logboek.opslaan().then(() => toast('Het logboek staat bij je downloads'));
Bouwbalk.begin({ api, klaar: () => Menu.laad().catch(() => {}) });

Trainen.begin({
  api,
  toast,
  fiets: (slug, naam) =>
    openRide(slug, naam).catch(e => {
      leave();
      toast('Laden mislukt: ' + e.message);
      console.error(e);
    }),
});
window.GF3D_trainen = () => Trainen.laad().catch(e => toast(e.message));

// ------------------------------------------------------------------ rit openen
let vanaf = 'lib'; // het scherm waar je na de rit weer uitkomt
async function openRide(slug, naam) {
  vanaf = ['start', 'lib', 'train'].find(t => $('#' + t).classList.contains('on')) || 'lib';
  $('#' + vanaf).classList.remove('on');
  $('#ride').classList.add('on');
  document.body.classList.add('riding');
  $('#larioDemo').hidden = true;
  $('#fotoQ').checked = false;
  $('#autoQ').disabled = false;
  const progress = $('#larioLoad');
  $('#laadNaam').textContent = `${naam || 'Wereld'} laden`;
  laadStap('', 0);
  progress.hidden = false;
  let W;
  const t0 = performance.now();
  Logboek.noteer('rit', `openen: ${slug}`);
  try {
    W = await World.loadWorld(slug, $('#c3d'), laadStap);
    const s = World.stats();
    Logboek.noteer(
      'rit',
      `geladen in ${((performance.now() - t0) / 1000).toFixed(1)} s, ${s.backend}, ${s.beeld} beeld, ${s.gpu || ''}, stand ${s.profiel} (herkend: ${s.hardware}), tempo ${s.tempo || 'vrij'}`
    );
  } catch (e) {
    progress.hidden = true;
    throw e;
  }
  landschap(); // het laadscherm blijft staan tot het startscherm klaar is
  $('#larioDemo').hidden = !(W.lario || W.europa);
  $('#larioKm').innerHTML = larioChoices;
  if (W.europa) {
    const select = $('#larioKm');
    select.replaceChildren();
    const points = W.europa.demo
      ? [
          [0, 'Start'],
          [112, 'Dorpsstraat'],
          [390, 'Buiten het dorp'],
          [651, 'Boerderij'],
          [1020, 'Bos'],
          [1230, 'Vergezicht'],
          [1550, 'Laatste akkers'],
        ]
      : Array.from({ length: 10 }, (_, i) => [Math.round((i * W.length) / 10), 'Route ' + 10 * i + '%']);
    for (const [d, title] of points)
      select.append(new Option((d / 1000).toFixed(2).replace('.', ',') + ' km, ' + title.toLowerCase(), d));
  }
  const det = await api(`/api3d/routes/${slug}`);
  Object.assign(R, { slug, W, prof: det.profile, state: 'idle', pw: [], last: null });
  hoogtes();
  $('#rname').textContent = R.naam = det.name;
  $('#stTitle').textContent = det.name;
  $('#dT').textContent = km2(W.length) + ' km';
  $('#cT').textContent = Math.round(R.cum.at(-1)) + ' m';
  const atleet = CFG.shared.athlete;
  World.zetTraining(Training.begin({ rit: metPlan(W) ? W.rit : null, lengte: W.length, atleet, zonekleuren: ZC }));
  await setRider(CFG.shared.avatar.rider === 'vrouw' ? 'vrouw' : 'man', false);
  World.state.d = 0;
  $('#bike').innerHTML = (CFG.shared.bikes || []).map(b => `<option value="${b.id}">${esc(b.name)}</option>`).join('');
  $('#bike').value = CFG.shared.bike_id;
  try {
    const wl = await api('/gf/api/workouts');
    $('#woSel').innerHTML =
      '<option value="">Geen</option>' +
      wl.workouts
        .filter(w => !w.error)
        .map(
          w =>
            `<option value="${w.source}|${w.id}">${w.source === 'icu' ? '📅 ' + (w.date || '') + ' ' : '📄 '}${esc(w.name)}</option>`
        )
        .join('');
  } catch {}
  $('#woRij').hidden = metPlan(W);
  $('#sturingRij').hidden = $('#bijsturenRij').hidden = !metPlan(W);
  $('#bijsturen').value = localStorage.getItem('gf3d.bijsturen') === 'uit' ? 'uit' : 'aan';
  $('#sturing').value = localStorage.getItem('gf3d.sturing') === 'helling' ? 'helling' : 'vermogen';
  R.klim = [];
  R.lastLap = null;
  $('#windOn').checked = !!CFG.shared.wind?.enabled;
  $('#soundOn').checked = CFG.shared.sound?.enabled !== false;
  const s = await api('/gf/api/sensors');
  $('#sTr').textContent = s.trainer;
  $('#sHr').textContent = s.hr;
  progress.hidden = true;
  show('startCard');
  connect(slug);
  tekenProfiel($('#prof'), R.prof, R.W.rit?.blokken, 0);
  setLight(savedLight, true);
  if (!Menu.heeftFoto(slug)) eersteOmslag(slug);
}
/** Eén stap van het laden, op het laadscherm en in het logboek. De eerste helft van de balk; het landschap is de tweede. */
function laadStap(tekst, deel) {
  $('#laadStap').textContent = tekst;
  $('#laadBalk').style.width = `${55 * deel}%`;
  if (tekst) Logboek.noteer('rit', `laden: ${tekst}`);
}
/** Het landschap om je heen komt binnen terwijl het startscherm al open is. Je mag dan ook al vertrekken. */
let landKlok = null;
/** Laat zien hoeveel van het landschap geladen is, tot alles er staat. Meldt het als stukken blijven mislukken. */
function landschap() {
  clearInterval(landKlok);
  const vak = $('#landLaad'),
    t0 = performance.now();
  let gemeld = false;
  const kijk = () => {
    if (!document.body.classList.contains('riding')) return clearInterval(landKlok);
    const { klaar, nodig, mislukt } = World.landschap(),
      af = klaar >= nodig;
    vak.hidden = af && !mislukt;
    vak.querySelector('p').textContent = af
      ? mislukt
        ? `${mislukt} van ${nodig} stukken landschap laden nog niet. Ik blijf het proberen.`
        : ''
      : `Landschap laden: ${klaar} van ${nodig}`;
    vak.querySelector('i').style.width = `${(100 * klaar) / Math.max(1, nodig)}%`;
    if (!$('#larioLoad').hidden) {
      $('#laadStap').textContent = af ? 'Bijna klaar' : `Landschap, ${klaar} van ${nodig} stukken`;
      $('#laadBalk').style.width = `${50 + (50 * klaar) / Math.max(1, nodig)}%`;
    }
    if (!af || gemeld) {
      if (af && !mislukt) clearInterval(landKlok);
      return;
    }
    gemeld = true;
    if (!mislukt) clearInterval(landKlok);
    Logboek.noteer(
      'rit',
      `landschap binnen na ${((performance.now() - t0) / 1000).toFixed(1)} s, ${nodig} stukken, ${mislukt} mislukt`
    );
  };
  landKlok = setInterval(kijk, 400);
  kijk();
}
/** Alles wat uit het hoogteprofiel volgt. */
function hoogtes() {
  let acc = 0;
  const e = R.prof.ele;
  R.cum = e.map((h, i) => (acc += i ? Math.max(0, h - e[i - 1]) : 0));
  R.klimmen = vindKlimmen(R.prof, R.W);
}
/** De route is onderweg aangepast (app/bijsturen.py): zelfde training, andere weg naar de volgende klim. */
function nieuweRit({ rit, profile, tekst, vanaf }) {
  R.prof = profile;
  World.anderePlannen(rit, vanaf);
  hoogtes();
  $('#dT').textContent = km2(R.W.length) + ' km';
  $('#cT').textContent = Math.round(R.cum.at(-1)) + ' m';
  World.zetTraining(Training.bijgewerkt({ rit, lengte: R.W.length }));
  toast(tekst);
}
/** Hoort er een training bij deze weg? Een bekende ronde door een trainingsgebied is ook een rit (W.rit), maar zonder blokken. */
const metPlan = W => !!W?.rit?.blokken?.length;
/** De rit staat op de server en overleeft een weggevallen verbinding: met hetzelfde nummer rijd je verder. */
function connect(slug) {
  ws = new WebSocket(`ws://${location.host}/gf/ws/ride/${slug}${R.ritId ? '?rit=' + R.ritId : ''}`);
  ws.onopen = () => {
    Logboek.noteer('rit', 'verbonden met de server');
    send({ cmd: 'wind', value: $('#windOn').checked });
    send({ cmd: 'bike', id: $('#bike').value });
    if (metPlan(R.W)) {
      send({ cmd: 'sturing', value: $('#sturing').value });
      send({ cmd: 'bijsturen', value: $('#bijsturen').value === 'aan' });
    } else if (R.wo) send({ cmd: 'workout', ref: R.wo, begin: true });
  };
  ws.onmessage = e => onState(JSON.parse(e.data));
  ws.onclose = e => {
    Logboek.noteer('rit', `verbinding gesloten (${e.code}), stand ${R.state}`);
    if (R.slug !== slug || R.state === 'done' || !$('#ride').classList.contains('on')) return;
    if (R.state === 'riding' && !R.kwijt) {
      R.kwijt = true;
      toast('Verbinding met Garagefiets kwijt. Je rit pauzeert en ik probeer het opnieuw.');
    }
    setTimeout(() => R.slug === slug && connect(slug), R.opnieuw ? 100 : 2000);
    R.opnieuw = false;
  };
}
/** Weg bij deze rit: de server slaat hem meteen op in plaats van op je te wachten. */
function verbreek() {
  if (!ws) return;
  send({ cmd: 'weg' });
  ws.onclose = null;
  ws.close();
  ws = null;
  R.ritId = null;
  R.kwijt = R.opnieuw = false;
}
/** Eerste bericht na het verbinden: was er al een rit bezig? */
function verder({ d, herstart }, vorig) {
  const waar = km2(d).replace('.', ',') + ' km',
    reed = R.state === 'riding';
  R.kwijt = false;
  $('#verder').hidden = !d;
  if (d) $('#verderTxt').textContent = `Je rit staat nog klaar op ${waar}. Met de startknop ga je daar verder.`;
  if (reed && !herstart && d > vorig - 100) {
    send({ cmd: 'start' });
    if (d) toast(`Weer verbonden. Je gaat verder op ${waar}.`);
  } else if (reed || (herstart && R.state === 'paused')) {
    // het programma heeft uitgestaan: de trainer moet eerst weer verbonden worden
    Sound.pause();
    R.state = 'idle';
    document.body.classList.remove('idle');
    show('startCard');
    toast(d ? 'Garagefiets is opnieuw gestart. Verbind je trainer en rijd verder.' : 'Je rit tot hier is opgeslagen.');
  }
  if (d) Logboek.noteer('rit', `verder op ${waar}${herstart ? ', na een herstart' : ''}`);
}
$('#opnieuw').onclick = () => {
  R.ritId = null;
  R.opnieuw = true;
  $('#verder').hidden = true;
  send({ cmd: 'opnieuw' });
};
const send = o => ws?.readyState === 1 && ws.send(JSON.stringify(o));
function show(id) {
  $('#ov').hidden = !id;
  ['startCard', 'menuCard', 'toetsCard', 'pauzeCard', 'doneCard'].forEach(c => ($('#' + c).hidden = c !== id));
  // het menu staat tijdens het rijden opzij, zodat je de weg blijft zien
  $('#ov').classList.toggle('opzij', ['menuCard', 'toetsCard'].includes(id) && R.state === 'riding');
  zetPauzeKnop();
}
async function fs() {
  try {
    if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
    await navigator.keyboard?.lock?.(['Escape']);
  } catch {}
}
$('#go').onclick = async () => {
  Sound.resume();
  Sound.setEnabled($('#soundOn').checked);
  fs();
  show(null);
  const slug = R.slug;
  if ($('#verder').hidden) await vliegIn();
  if (R.slug !== slug) return; // intussen weggegaan
  send({ cmd: 'start' });
  R.state = 'riding';
};
const vluchtOn = $('#vluchtOn');
vluchtOn.checked = localStorage.getItem('gf3d.vlucht') !== 'uit';
vluchtOn.onchange = () => localStorage.setItem('gf3d.vlucht', vluchtOn.checked ? 'aan' : 'uit');
/** Openingsvlucht: eerst de streek, dan jij. Een toets of klik slaat hem over. */
async function vliegIn() {
  if (!vluchtOn.checked) return;
  const t = $('#titel');
  t.querySelector('b').textContent = R.naam;
  t.querySelector('span').textContent =
    `${(R.W.length / 1000).toFixed(1).replace('.', ',')} kilometer, ${Math.round(R.cum.at(-1))} meter omhoog`;
  document.body.classList.add('vlucht');
  t.classList.add('aan');
  const naamWeg = setTimeout(() => t.classList.remove('aan'), 5600);
  await World.openingsvlucht();
  clearTimeout(naamWeg);
  t.classList.remove('aan');
  document.body.classList.remove('vlucht');
}
const inVlucht = () => document.body.classList.contains('vlucht');
$('#c3d').addEventListener('pointerdown', () => inVlucht() && World.stopVlucht());
// Pauze en menu staan los van elkaar (15.15): met het menu open rijd je gewoon door.
function fietsVerder() {
  if (R.state !== 'paused') return;
  Sound.resume();
  if (!D.on) send({ cmd: 'start' });
  R.state = 'riding';
  D.last = performance.now();
}
function pauzeer() {
  if (R.state !== 'riding') return;
  Sound.pause();
  send({ cmd: 'pause' });
  R.state = 'paused';
  document.body.classList.remove('idle');
  if ($('#menuCard').hidden) show('pauzeCard');
  else openMenu();
}
function zetPauzeKnop() {
  const stil = R.state === 'paused';
  $('#pauzeBtn').textContent = stil ? 'VERDER' : 'PAUZE';
  $('#pauzeBtn').classList.toggle('stil', stil);
  $('#menuTitel').textContent = stil ? 'Gepauzeerd' : 'Menu';
  $('#resume').textContent = stil ? 'Verder fietsen' : 'Menu sluiten';
}
const menuOpen = () => !$('#ov').hidden && !$('#menuCard').hidden;
function openMenu() {
  if (R.state !== 'riding' && R.state !== 'paused') return;
  document.body.classList.remove('idle');
  show('menuCard');
}
const sluitMenu = () => show(R.state === 'paused' ? 'pauzeCard' : null);
// sneltoetsen: vanuit het menu of met ?, ook terwijl je doorrijdt
document.querySelectorAll('.toetsen').forEach(tekenToetsen);
const toetsenOpen = () => !$('#ov').hidden && !$('#toetsCard').hidden;
function toetsenAanUit() {
  if (toetsenOpen()) return sluitMenu();
  if (R.state !== 'riding' && R.state !== 'paused') return;
  document.body.classList.remove('idle');
  show('toetsCard');
}
$('#toetsKnop').onclick = $('#toetsDicht').onclick = e => {
  e.currentTarget.blur(); // anders drukt de spatiebalk de knop nog een keer in
  toetsenAanUit();
};
$('#resume').onclick = $('#pauzeVerder').onclick = () => {
  fs();
  fietsVerder();
  show(null);
};
$('#pauzeBtn').onclick = () => {
  $('#pauzeBtn').blur(); // anders drukt de spatiebalk de knop nog een keer in
  if (R.state === 'paused') $('#resume').click();
  else pauzeer();
};
$('#menuBtn').onclick = () => {
  $('#menuBtn').blur();
  if (menuOpen()) sluitMenu();
  else openMenu();
};
$('#stop').onclick = () => (D.on ? leave() : send({ cmd: 'stop' }));
$('#lapBtn').onclick = () => {
  const stil = R.state === 'paused';
  $('#resume').click();
  setTimeout(() => send({ cmd: 'lap' }), stil ? 300 : 0);
};
$('#shot').onclick = () => shot('handmatig');
/** Opent of sluit de grote routekaart tijdens het rijden. */
function kaartAanUit() {
  if (Kaart.isOpen()) return Kaart.sluit();
  if (!R.W || R.state === 'idle') return;
  Kaart.open({
    W: R.W,
    verzonnen: R.slug.startsWith('eu-'),
    prof: R.prof,
    klimmen: R.klimmen,
    naam: R.naam,
    d: D.on ? D.d : R.last?.d || 0,
  });
}
Kaart.maak();
$('#kaartKnop').onclick = $('#minimap').onclick = kaartAanUit;
/** Trainer houdt het vermogen vast (ERG), of volgt de helling. */
function zetErg(aan) {
  $('#sturing').value = aan ? 'vermogen' : 'helling';
  if (metPlan(R.W)) localStorage.setItem('gf3d.sturing', $('#sturing').value);
  D.erg = aan;
  send({ cmd: 'sturing', value: $('#sturing').value });
  toast(
    aan ? 'ERG aan: de trainer houdt je vermogen vast' : 'ERG uit: de trainer volgt de helling, jij stuurt op watt'
  );
}
$('#ergKnop').onclick = () => {
  zetErg($('#ergKnop').getAttribute('aria-pressed') !== 'true');
  $('#ergKnop').blur(); // anders zet de spatiebalk ERG om in plaats van te pauzeren
};
/** Is er een training bezig? Dan gelden E, + en − daarvoor, anders voor vast vermogen. */
const traint = () => !$('#wo').hidden && !R.last?.workout?.done;
/** Vermogen van de hele training 2% hoger of lager, zoals bij andere fietsapps. */
function kracht(kant) {
  if (!traint()) return R.last?.vast ? send({ cmd: 'vast', delta: 5 * kant }) : undefined;
  D.kracht = Math.round(Math.min(1.5, Math.max(0.5, (D.kracht || 1) + 0.02 * kant)) * 100) / 100;
  send({ cmd: 'intensity', delta: 0.02 * kant });
}
for (const [id, kant] of [
  ['#ergMin', -1],
  ['#ergPlus', 1],
])
  $(id).onclick = () => {
    kracht(kant);
    $(id).blur();
  };
// Vast vermogen zonder training: begint bij wat je nu trapt, of bij de vorige keer als je nog stil staat
function vastAanUit() {
  const s = R.last;
  if (D.on || !s || !['riding', 'paused'].includes(R.state)) return;
  if (traint()) return toast('Tijdens een training bepaalt de training het vermogen');
  if (s.vast) {
    send({ cmd: 'vast', value: null });
    return toast('Vast vermogen uit: de trainer volgt de helling');
  }
  const trap = R.pw.length ? R.pw.reduce((a, b) => a + b, 0) / R.pw.length : 0,
    w = Math.round((trap >= 60 ? trap : +localStorage.getItem('gf3d.vast') || 150) / 5) * 5;
  send({ cmd: 'vast', value: w });
  toast(`Vast vermogen: ${w} watt. Aanpassen met + en −, uit met E`);
}
function toonVast(w, los) {
  $('#vast').hidden = !w;
  $('#vastMenu').textContent = w ? 'Vast vermogen uit' : 'Vast vermogen';
  const tekst = `${w} W${los ? ', trap aan' : ''}`;
  if (!w || $('#vastKnop b').textContent === tekst) return;
  $('#vastKnop b').textContent = tekst;
  localStorage.setItem('gf3d.vast', w);
}
for (const [id, doe] of [
  ['#vastMin', () => kracht(-1)],
  ['#vastPlus', () => kracht(1)],
  ['#vastKnop', vastAanUit],
  ['#vastMenu', vastAanUit],
])
  $(id).onclick = () => {
    doe();
    $(id).blur();
  };
// geluidssterkte in procenten, alleen voor deze computer
let volume = +(localStorage.getItem('gf3d.volume') ?? 60);
function zetGeluid(v, meld) {
  volume = Math.max(0, Math.min(100, v));
  localStorage.setItem('gf3d.volume', volume);
  Sound.setVolume(volume / 100);
  $('#volume').value = volume;
  $('#volumeL').textContent = `${volume}%`;
  if (!meld) return;
  if (!$('#soundOn').checked && volume) {
    $('#soundOn').checked = true;
    Sound.setEnabled(true);
  }
  toast(`Geluid ${volume}%`);
}
zetGeluid(volume);
$('#volume').oninput = () => zetGeluid(+$('#volume').value);
// opzij en achterom kijken
const kijken = new Kijken(h => World.setLook(h));
document.addEventListener('keydown', e => {
  if (e.repeat || e.ctrlKey || e.metaKey || e.altKey || D.hold || inVlucht()) return;
  if (['riding', 'paused'].includes(R.state) && !['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName))
    kijken.neer(e.key.toLowerCase());
});
document.addEventListener('keyup', e => kijken.op(e.key.toLowerCase()));
window.addEventListener('blur', () => kijken.los());
(function kijkLus(nu, vorig = nu) {
  requestAnimationFrame(t => kijkLus(t, nu));
  if (nu) kijken.tik(Math.min(0.1, (nu - vorig) / 1000));
})(0);
// rit delen: logboek, opmerkingen en een samenvatting in één zip
$('#deelKnop').onclick = async () => {
  const knop = $('#deelKnop'),
    stand = $('#deelStand');
  knop.disabled = true;
  stand.textContent = 'Bezig met inpakken…';
  try {
    await Logboek.stuur();
    const r = await api('/api3d/delen', {
      method: 'POST',
      body: JSON.stringify({
        rid: R.deel.rid,
        run: R.deel.run || '',
        tekst: $('#deelTekst').value,
        cijfers: $('#deelCijfers').checked,
      }),
    });
    R.deel.run = r.run;
    const a = Object.assign(document.createElement('a'), { href: `/api3d/delen/${r.run}.zip`, download: '' });
    document.body.append(a);
    a.click();
    a.remove();
    stand.textContent = `garagefiets-${r.run}.zip staat bij je downloads (${String(r.mb).replace('.', ',')} MB). Sleep hem in je gesprek met Claude.`;
  } catch (e) {
    stand.textContent = `Inpakken lukt niet: ${e.message}`;
  } finally {
    knop.disabled = false;
  }
};
// minimap: knoppen, scrollen en de toetsen , en .
$('#kaartIn').onclick = () => zoomKaart(-1);
$('#kaartUit').onclick = () => zoomKaart(1);
$('#minimap').addEventListener('wheel', e => {
  e.preventDefault();
  zoomKaart(Math.sign(e.deltaY));
});
/** Terug van de rit naar het menu: alles stoppen wat tijdens het rijden loopt. */
function leave() {
  World.suspend();
  World.stopVlucht();
  document.body.classList.remove('vlucht');
  Kaart.sluit();
  if (World.photoActive()) photoQuality(false);
  stopDemo();
  document.body.classList.remove('idle', 'nohud');
  verbreek();
  R.state = 'idle';
  R.slug = null;
  document.body.classList.remove('riding');
  navigator.keyboard?.unlock?.();
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  $('#ride').classList.remove('on');
  window.gfTab(vanaf);
}
$('#leave').onclick = () => {
  if (R.last?.recording >= 60) send({ cmd: 'stop' });
  setTimeout(leave, 300);
};
$('#back').onclick = leave;
$('#doneBack').onclick = leave;
$('#cTr').onclick = async () => {
  $('#sTr').textContent = 'zoeken…';
  $('#sTr').textContent = (await api('/gf/api/trainer/connect', { method: 'POST' })).status;
};
$('#cSim').onclick = async () => {
  await api('/gf/api/trainer/connect?sim=true', { method: 'POST' });
  $('#sTr').textContent = 'simulator';
};
$('#cHr').onclick = async () => {
  $('#sHr').textContent = 'zoeken…';
  $('#sHr').textContent = (await api('/gf/api/hr/connect', { method: 'POST' })).status;
};
$('#bike').onchange = async () => {
  await api('/gf/api/config', { method: 'POST', body: JSON.stringify({ shared: { bike_id: $('#bike').value } }) });
  send({ cmd: 'bike', id: $('#bike').value });
};
$('#woSel').onchange = () => {
  const v = $('#woSel').value;
  R.wo = v ? { source: v.split('|')[0], id: v.split('|').slice(1).join('|') } : null;
  send({ cmd: 'workout', ref: R.wo });
};
$('#bijsturen').onchange = () => {
  localStorage.setItem('gf3d.bijsturen', $('#bijsturen').value);
  send({ cmd: 'bijsturen', value: $('#bijsturen').value === 'aan' });
};
$('#sturing').onchange = () => {
  localStorage.setItem('gf3d.sturing', $('#sturing').value);
  send({ cmd: 'sturing', value: $('#sturing').value });
};
$('#windOn').onchange = () => send({ cmd: 'wind', value: $('#windOn').checked });
$('#soundOn').onchange = () => Sound.setEnabled($('#soundOn').checked);
function photoQuality(on) {
  if (!(R.W?.lario || R.W?.europa)) return;
  World.setPhotoQuality(on);
  $('#fotoQ').checked = on;
  $('#autoQ').disabled = on;
  if (R.state === 'riding') toast('Fotostand ' + (on ? 'aan' : 'uit'));
}
$('#fotoQ').onchange = () => photoQuality($('#fotoQ').checked);
$('#autoQ').onchange = () => World.setAuto($('#autoQ').checked);
document.addEventListener('fullscreenchange', () => {
  // Esc verlaat het volledige scherm zonder dat de pagina de toets ziet: laat dan het menu zien, de rit loopt door
  if (!document.fullscreenElement && R.state === 'riding') openMenu();
});
document.addEventListener('keydown', e => {
  if (!$('#ride').classList.contains('on') || ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return;
  const k = e.key;
  if (inVlucht()) {
    e.preventDefault();
    return World.stopVlucht();
  }
  if (k === 'j' || k === 'J') return kaartAanUit();
  if (k === 'Escape' && Kaart.isOpen()) return Kaart.sluit();
  if (k === '?' || k === '/' || (k === 'Escape' && toetsenOpen())) {
    e.preventDefault();
    if (!e.repeat) toetsenAanUit();
    return;
  }
  if (k === 'e' || k === 'E') return e.repeat ? undefined : traint() ? $('#ergKnop').click() : vastAanUit();
  if (k === '9') zetGeluid(volume - 10, true);
  if (k === '0') zetGeluid(volume + 10, true);
  if (k === ' ') {
    e.preventDefault();
    if (R.state !== 'idle' && !e.repeat) $('#pauzeBtn').click();
  }
  if (k === 'Escape' || k === 'm' || k === 'M') {
    e.preventDefault();
    if (R.state !== 'idle') $('#menuBtn').click();
  }
  if ((k === 'l' || k === 'L') && R.state === 'riding') send({ cmd: 'lap' });
  if (k === '+' || k === '=') kracht(1);
  if (k === '-') kracht(-1);
  if (k === '.' || k === '>') zoomKaart(-1);
  if (k === ',' || k === '<') zoomKaart(1);
  if (!D.on && (k === 'n' || k === 'N')) send({ cmd: 'skip' });
  if (k === 's' || k === 'S') shot('handmatig');
  if ((k === 'o' || k === 'O') && !e.repeat) opmerking();
  if (k === 'g' || k === 'G') {
    $('#soundOn').checked = !$('#soundOn').checked;
    Sound.setEnabled($('#soundOn').checked);
  }
  if (k === 'f' || k === 'F') World.toggleFps();
  if (k === 'ArrowUp') send({ cmd: 'power', delta: 25 });
  if (k === 'ArrowDown') send({ cmd: 'power', delta: -25 });
  if (k === 'ArrowRight') send({ cmd: 'cadence', delta: 5 });
  if (k === 'ArrowLeft') send({ cmd: 'cadence', delta: -5 });
});

// ------------------------------------------------------------------ HUD
function zoneOf(v, ref, bounds) {
  if (!ref || v == null) return 0;
  const p = (v / ref) * 100,
    i = bounds.findIndex(b => p <= b);
  return i < 0 ? bounds.length : i;
}
/**
 * Verwerkt een bericht van de server: tien keer per seconde de stand van de rit. Alles op het scherm (HUD, rondes,
 * training, plek in de wereld) komt hiervandaan. De server is de baas; hier rekenen we niets na.
 */
function onState(s) {
  if (R.opnieuw) return; // laatste berichten van de rit die net is afgesloten
  if (s.nieuwe_rit) nieuweRit(s.nieuwe_rit);
  const vorig = R.ritId ? R.last?.d || 0 : 0;
  R.last = s;
  R.ritId = s.ride_id;
  if (s.verder) {
    R.lastLap = s.last_lap?.n ?? null;
    verder(s.verder, vorig);
  }
  R.lastT = performance.now();
  const a = CFG.shared.athlete;
  R.pw.push(s.power);
  if (R.pw.length > 30) R.pw.shift();
  const p3 = Math.round(R.pw.reduce((x, y) => x + y, 0) / R.pw.length);
  $('#pw').textContent = p3;
  $('#pwAvg').textContent = s.avg_power;
  const pz = zoneOf(p3, a.ftp, a.power_zones);
  $('#bolt').style.color = ZC[pz];
  const zb = $('#zbar'),
    t = s.zones.power,
    tot = t.reduce((x, y) => x + y, 0) || 1;
  if (zb.children.length !== t.length)
    zb.innerHTML = t.map((_, i) => `<div style="background:${ZC[i]}"><span></span></div>`).join('');
  [...zb.children].forEach((el, i) => {
    el.style.flexGrow = Math.max(t[i] / tot, 0.04);
    el.classList.toggle('cur', i === pz);
    el.firstChild.textContent = i === pz ? `Z${i + 1}` : '';
  });
  $('#spd').textContent = (s.v * 3.6).toFixed(1);
  $('#hr').textContent = s.hr ?? '--';
  $('#cad').textContent = s.cadence;
  $('#grade').textContent = (s.grade * 100).toFixed(1).replace('-0.0', '0.0').replace('.', ',').replace('-', '−');
  $('#grade').parentElement.style.setProperty('--h', hellingLicht(s.grade));
  $('#clock').textContent = (() => {
    const t = Math.round(s.elapsed),
      h = Math.floor(t / 3600),
      m = Math.floor((t % 3600) / 60);
    return `${h}:${String(m).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
  })();
  $('#rec').classList.toggle('on', s.running);
  $('#dD').textContent = km2(s.d) + ' km';
  $('#cD').textContent = Math.round(R.cum[Math.min(R.cum.length - 1, Math.round(s.d / 10))] || 0) + ' m';
  $('#lapN').textContent = s.lap.n;
  $('#lapT').textContent = fmt(s.lap.time);
  $('#lapW').textContent = s.lap.avg_power;
  $('#lapK').textContent = km2(s.lap.dist);
  $('#tW').textContent = s.avg_power;
  $('#tKj').textContent = s.kj;
  $('#tKmh').textContent = s.ride.avg_kmh.toFixed(1);
  $('#tVam').textContent = s.ride.vam;
  $('#brake').classList.toggle('on', !!s.braking);
  $('#surf').textContent = s.surface && s.surface.label !== 'asfalt' ? `wegdek: ${s.surface.label}` : '';
  const w = s.wind;
  $('#wind').hidden = !w.on || (w.error && !w.u10);
  if (w.on) {
    $('#windA').style.transform = `rotate(${w.rel + 180}deg)`;
    $('#windT').textContent =
      w.head > 0.5
        ? `Tegenwind ${Math.abs(w.head * 3.6).toFixed(0)} km/u`
        : w.head < -0.5
          ? `Rugwind ${Math.abs(w.head * 3.6).toFixed(0)} km/u`
          : `Zijwind ${(w.cross * 3.6).toFixed(0)} km/u`;
    $('#windW').textContent = (w.watts > 0 ? '+' : '') + w.watts + ' W';
    $('#windW').style.color = w.watts > 5 ? '#ff6b5e' : w.watts < -5 ? '#4cd964' : '#cfd6df';
  }
  const nieuweRonde = s.last_lap && R.lastLap !== s.last_lap.n ? s.last_lap : null;
  World.zetStraks(Training.bij(s, R.W.length, p3, nieuweRonde));
  if (s.last_lap && R.lastLap !== s.last_lap.n) {
    R.lastLap = s.last_lap.n;
    const L = s.last_lap;
    if (L.naam) {
      (R.klim ||= []).push(L);
      toast(`${L.naam}: ${fmt(L.time)}, ${L.avg_power} W, ${L.kj} kJ`);
    } else if (L.kind !== 'workout') toast(`Ronde ${L.n}: ${fmt(L.time)}, ${L.avg_power} W`);
  }
  try {
    if (!s.demo) Sound.update(s);
  } catch {}
  if (R.prof) {
    tekenProfiel($('#prof'), R.prof, R.W?.rit?.blokken, s.d);
    tekenHelling($('#hellingLijn'), R.prof, s.d);
    const st = straks(R.prof, s.d);
    $('#straks').textContent = st ? `${Math.round(st.pct * 100)}% over ${Math.round(st.over / 10) * 10} m` : '';
  }
  toonReserve(s.reserve);
  toonTrainer(s.sensors);
  toonVast(s.vast, s.erg_los);
  if (s.erg_los && !R.ergLos && s.elapsed > 10)
    toast('Weerstand losgelaten. Trap rustig aan, dan bouwt het vermogen vanzelf op');
  R.ergLos = s.erg_los;
  // op een blok telt het vermogen van de training, anders wat je de laatste drie seconden trapt
  const watt = (s.workout?.plan?.soort === 'interval' && s.workout.target) || Math.max(80, p3);
  toonKlim(R.klimmen, s.d, s.grade, (van, tot) => reistijd(watt, van, tot));
  Kaart.schuif(s.d);
  if (s.finished && R.state === 'riding') {
    R.state = 'finishing';
    shot('finish');
  }
  if (s.saved) {
    if (s.saved.error) toast(s.saved.error);
    else {
      R.state = 'done';
      $('#doneTxt').innerHTML =
        `${km2(s.saved.distance)} km · ${fmt(s.saved.seconds)} · gem ${Math.round(s.saved.avg_power)} W · NP ${Math.round(s.saved.np)} W${s.saved.tss ? ' · TSS ' + Math.round(s.saved.tss) : ''}<br>${s.saved.nog_hier ? 'De map met je ritten (NAS) is nu niet bereikbaar. Je rit staat veilig op deze computer en gaat er vanzelf heen' : 'FIT staat bij Ritten'}${CFG.shared.strava.auto_upload || CFG.shared.intervals.auto_upload ? ' en wordt automatisch geüpload' : ''}.`;
      $('#doneTxt').innerHTML += overReserve(s.saved.reserve);
      if (R.klim?.length)
        $('#doneTxt').innerHTML += `<table class="tTabel"><tbody>${R.klim
          .map(
            (k, i) =>
              `<tr><td>${i + 1}</td><td>${esc(k.naam)}</td><td><b>${fmt(k.time)}</b></td><td>${k.avg_power} W</td><td>${k.kj} kJ</td><td>${k.vam} m/u</td></tr>`
          )
          .join('')}</tbody></table>`;
      R.deel = { rid: s.saved.id };
      $('#deelTekst').value = '';
      $('#deelCijfers').checked = false;
      show('doneCard');
    }
  }
}
// afstand vloeiend vooruit rekenen tussen de berichten (10 per seconde) -> 60 fps beweging
(function tick() {
  requestAnimationFrame(tick);
  const s = R.last;
  if (!s || D.on) return;
  // blijven de berichten weg, dan rijdt het beeld nog hooguit een seconde door
  World.state.d = s.d + (s.running ? (s.v * Math.min(1000, performance.now() - R.lastT)) / 1000 : 0);
  World.state.v = s.v;
  World.state.cadence = s.cadence;
  World.state.power = s.power;
  World.state.running = s.running;
})();

/** De energiereserve onder het vermogen, en wat hij op dit moment betekent. */
function toonReserve(r) {
  $('#reserve').hidden = !r;
  if (!r) return;
  const waarschuw = (r.na ?? r.pct) < 20;
  $('#resBalk').style.width = r.pct + '%';
  $('#resNa').hidden = r.na == null || r.na >= r.pct;
  $('#resNa').style.left = (r.na ?? 0) + '%';
  $('#resPct').textContent = r.pct + '%';
  $('#reserve').dataset.stand = r.pct < 15 ? 'leeg' : r.pct < 40 ? 'laag' : 'goed';
  $('#resTxt').textContent =
    r.na != null ? `na dit blok ${r.na}%` : r.nog != null ? `nog ${fmt(r.nog)} op dit vermogen` : '';
  $('#resTxt').classList.toggle('let', waarschuw);
}
/** Op het eindscherm: hoe diep je ging. Alleen als je echt boven je FTP hebt gereden. */
function overReserve(r) {
  if (!r || r.boven_ftp_kj < 1) return '';
  const kj = v => String(v).replace('.', ',');
  return `<br>${kj(r.boven_ftp_kj)} kJ boven je FTP. Je reserve zakte tot ${r.laagste}%.${
    r.voorstel
      ? ` Je ging er zelfs onderdoor, dus hij is groter dan ${kj(r.w_kj)} kJ: zet hem bij Instellingen op ${kj(r.voorstel)}.`
      : ''
  }`;
}
/** Valt de trainer onderweg weg, dan zegt het scherm dat, tot hij terug is. De server verbindt vanzelf opnieuw. */
function toonTrainer(s) {
  // voor de start staat het al op de startkaart, met een knop om te verbinden
  const kwijt = R.state === 'riding' ? s?.trainer_kwijt || '' : '',
    e = $('#trainerWeg'),
    op = kwijt === 'opgegeven';
  if (kwijt === (R.trainerKwijt || '')) return;
  if (!kwijt && s && !s.trainer_kwijt && !s.sim) toast('Trainer is er weer');
  R.trainerKwijt = kwijt;
  e.hidden = !kwijt;
  e.querySelector('button').hidden = !op;
  e.querySelector('span').textContent = op
    ? 'Vanzelf verbinden lukte niet. Staat hij aan?'
    : 'Opnieuw verbinden gaat vanzelf. Trap even door, dan blijft hij wakker.';
}
$('#trainerWeg button').onclick = () => api('/gf/api/trainer/opnieuw', { method: 'POST' }).catch(e => toast(e.message));
/** Foto uit de wereld als achtergrond van het hoofdmenu. Vanzelf bij de eerste keer; met S kies je er zelf een. */
async function omslag(alleenNieuw) {
  const slug = R.slug;
  if (!slug) return;
  const bron = await createImageBitmap(await (await fetch(World.snapshot())).blob()),
    b = Math.min(1920, bron.width),
    c = new OffscreenCanvas(b, Math.round((b * bron.height) / bron.width));
  c.getContext('2d').drawImage(bron, 0, 0, c.width, c.height);
  const blob = await c.convertToBlob({ type: 'image/jpeg', quality: 0.86 });
  const data = await new Promise(ok => {
    const f = new FileReader();
    f.onload = () => ok(f.result);
    f.readAsDataURL(blob);
  });
  await api(`/api3d/worlds/${slug}/omslag`, {
    method: 'POST',
    body: JSON.stringify({ data, alleen_nieuw: alleenNieuw }),
  });
}
/** Wacht tot de wereld om je heen klaar is en maak dan de eerste omslag. */
async function eersteOmslag(slug) {
  for (let i = 0; i < 40; i++) {
    await new Promise(ok => setTimeout(ok, 1500));
    if (R.slug !== slug) return;
    const s = World.stats();
    if (i > 1 && s.ready && s.ready + s.mislukt === s.tiles && !s.pending) return omslag(true).catch(() => {});
  }
}
/** O: beeld, plek en metingen bewaren. Toelichten kan na de rit. */
async function opmerking() {
  if (!R.W || opmerking.bezig) return;
  opmerking.bezig = true;
  try {
    const d = D.on ? D.d : R.last?.d || 0,
      { gpu, backend, profiel, tempo, fps, schaal, cpu, calls, tris, leven, pending } = World.stats(),
      beeld = World.snapshot(),
      p = World.posAt(d);
    const n = await Opmerking.bewaar(beeld, {
      slug: R.slug,
      rit: D.on ? null : R.ritId, // hieraan ziet Rit delen bij welke rit hij hoort
      naam: R.naam,
      versie: APPV,
      km: +(d / 1000).toFixed(3),
      xyz: [p.x, p.y, p.z].map(v => +v.toFixed(1)),
      helling: +(gradeAt(d) * 100).toFixed(1),
      wereld: World.info(),
      meting: { gpu, backend, profiel, tempo, fps, schaal, cpu, calls, tris, leven, pending },
      demo: D.on,
    });
    toast(`Bewaard, ${n === 1 ? 'dit is de eerste opmerking' : `dat zijn er nu ${n}`}. Toelichten kan na de rit.`);
  } catch (e) {
    toast('Opmerking bewaren lukt niet: ' + e.message);
  } finally {
    opmerking.bezig = false;
  }
}
for (const b of document.querySelectorAll('.opmKnop'))
  b.onclick = () => Opmerking.toonOpen(toast).catch(e => toast(e.message));
/** Maakt een schermafbeelding. In de demo als download, tijdens een rit bewaart de server hem bij die rit. */
async function shot(label) {
  if (label === 'handmatig') omslag(false).catch(() => {});
  if (D.on) {
    // demo: foto direct downloaden
    const a = document.createElement('a');
    a.href = World.snapshot();
    a.download = `garagefiets3d-${R.slug || 'route'}-${(D.d / 1000).toFixed(2)}km.jpg`;
    a.click();
    toast('📸 Foto opgeslagen in Downloads');
    return;
  }
  if (!R.last) return;
  try {
    await api(`/gf/api/rides/${R.last.ride_id}/shot`, {
      method: 'POST',
      body: JSON.stringify({ data: World.snapshot(), label }),
    });
    if (label === 'handmatig') toast('📸 Screenshot bewaard');
  } catch {
    toast('Screenshot mislukt');
  }
}
// ------------------------------------------------------------------ camera-afstand (bewaard op deze computer)
const CAM_PRESETS = [0, 3.5, 7, 12, 18];
function camLabel(m) {
  return m < 0.5 ? 'eigen ogen' : `${m} m achter je`;
}
function setCam(m, quiet) {
  m = World.setCamera(m);
  document.querySelectorAll('.camR').forEach(r => (r.value = m));
  document.querySelectorAll('.camL').forEach(l => (l.textContent = camLabel(m)));
  try {
    localStorage.setItem('gf3d.cam', m);
  } catch {}
  if (!quiet) toast('🎥 Camera: ' + camLabel(m));
}
document.querySelectorAll('.camR').forEach(r => (r.oninput = () => setCam(+r.value, true)));
document.addEventListener('keydown', e => {
  if (!$('#ride').classList.contains('on') || ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return;
  const cur = +$('.camR').value;
  if (e.key === 'c' || e.key === 'C') setCam(CAM_PRESETS.find(p => p > cur + 0.01) ?? CAM_PRESETS[0]);
  if (e.key === ']') setCam(Math.min(20, cur + 1));
  if (e.key === '[') setCam(Math.max(0, cur - 1));
});
let saved = 7;
try {
  const v = localStorage.getItem('gf3d.cam');
  if (v !== null) saved = +v;
} catch {}
setCam(saved, true);
// ------------------------------------------------------------------ muis: alleen verbergen als hij stil staat tijdens het rijden
let idleT = null;
document.addEventListener('mousemove', () => {
  document.body.classList.remove('idle');
  clearTimeout(idleT);
  idleT = setTimeout(() => {
    if (R.state === 'riding' && $('#ov').hidden) document.body.classList.add('idle');
  }, 2500);
});

// ------------------------------------------------------------------ licht
function setLight(m, quiet) {
  m = World.setLight(m);
  $('#light').value = $('#mLicht').value = m;
  try {
    localStorage.setItem('gf3d.light', m);
  } catch {}
  if (!quiet) toast('☀️ Licht: ' + $('#light').selectedOptions[0].textContent);
}
$('#light').onchange = () => setLight($('#light').value, true);
let savedLight = 'laat'; // lange schaduwen: het mooiste licht van het nieuwe beeld
try {
  // eenmalig bij de overstap naar 13: wie nog op de oude standaard stond, krijgt het nieuwe licht te zien
  if (!localStorage.getItem('gf3d.v13')) {
    if (localStorage.getItem('gf3d.light') === 'middag') localStorage.setItem('gf3d.light', 'laat');
    localStorage.setItem('gf3d.v13', '1');
  }
  savedLight = localStorage.getItem('gf3d.light') || 'laat';
} catch {}
$('#mLicht').value = savedLight;
$('#mLicht').onchange = () => {
  savedLight = $('#mLicht').value;
  setLight(savedLight, true);
};

// ------------------------------------------------------------------ demo: de route rijdt vanzelf (voor foto's en testen)
const D = { on: false, w: 250, d: 0, t: 0, kj: 0, last: 0, zones: [0, 0, 0, 0, 0, 0, 0], ridden: 0, up: 0 };
/**
 * Snelheid (m/s) die je bij dit vermogen en deze helling vasthoudt, alleen voor de demo. Het echte model staat in
 * app/physics.py.
 */
function steadyV(P, grade) {
  const m = (CFG.shared.athlete?.weight || 77) + 8,
    crr = 0.004,
    cda = 0.32,
    rho = 1.2,
    g = 9.81;
  let lo = 0.5,
    hi = 25;
  for (let i = 0; i < 40; i++) {
    const v = (lo + hi) / 2;
    const need = v * (m * g * (grade + crr) + 0.5 * rho * cda * v * v);
    need > P ? (hi = v) : (lo = v);
  }
  return (lo + hi) / 2;
}
/** Geschatte tijd (s) van a tot b bij dit vermogen, met het echte profiel. */
function reistijd(P, a, b) {
  let t = 0;
  for (let d = a; d < b; d += 20) {
    const stuk = Math.min(20, b - d);
    t += stuk / Math.max(0.8, steadyV(P, gradeAt(d + stuk / 2)));
  }
  return t;
}
/** Helling op `d` meter, uit het hoogteprofiel van de wereld. */
function gradeAt(d) {
  const w = R.W;
  if (w?.profileV2) {
    const y = w.route.y,
      s = w.route.step,
      n = y.length - 1;
    const g = i =>
      (y[Math.min(i + 1, n)] - y[Math.max(i - 1, 0)]) /
      Math.max(0.001, Math.min(w.length, (i + 1) * s) - Math.max(0, (i - 1) * s));
    const i = Math.min(n - 1, Math.floor(d / s));
    return g(i) + ((g(i + 1) - g(i)) * (d - i * s)) / Math.max(0.001, Math.min(s, w.length - i * s));
  }
  return R.prof.grade[Math.round(d / 10)] || 0;
}
let beforeTour;
const stopGroup = document.createElement('optgroup');
stopGroup.label = '20 fotopunten · met licht en camera';
stops.forEach(({ title }, i) =>
  stopGroup.append(new Option(String(i + 1).padStart(2, '0') + ' · ' + title, 'shot' + i))
);
$('#larioKm').append(stopGroup);
const larioChoices = $('#larioKm').innerHTML;
/** Springt naar een vast fotopunt van Domaso, met het licht en de camera die erbij horen. */
function jumpToStop(i) {
  const shot = stops[i];
  if (!shot || !D.on || !R.W?.lario) return;
  beforeTour ||= { cam: +$('.camR').value, light: $('#light').value };
  D.d = shot.d;
  World.state.d = D.d;
  R.pw = [];
  World.setLight(shot.light);
  World.setCamera(shot.cam);
  $('#light').value = shot.light;
  document.querySelectorAll('.camR').forEach(r => (r.value = shot.cam));
  document.querySelectorAll('.camL').forEach(l => (l.textContent = camLabel(shot.cam)));
  toast(i + 1 + ' / 20 · ' + shot.title);
}
// toegestane snelheid per 10 m: bochtstraal uit drie punten (a_lat 3,5 m/s²), terugrekenen met remmen 3 m/s²
let capFor = null,
  capV = null;
/**
 * Hoogste snelheid op `d` meter met het oog op de bochten erna, alleen voor de demo. Zelfde regels als
 * `corner_profile` in app/physics.py; houd ze gelijk.
 */
function cornerCap(d) {
  const w = R.W;
  if (!w || CFG.shared.corners === false) return 99;
  if (capFor !== w) {
    capFor = w;
    const X = w.route.x,
      Z = w.route.z,
      s = w.route.step,
      k = Math.max(1, Math.round(10 / s)),
      n = Math.floor((X.length - 1) / k) + 1;
    capV = new Float32Array(n).fill(25);
    for (let i = 1; i < n - 1; i++) {
      const [x0, z0, x1, z1, x2, z2] = [
        X[(i - 1) * k],
        Z[(i - 1) * k],
        X[i * k],
        Z[i * k],
        X[Math.min(X.length - 1, (i + 1) * k)],
        Z[Math.min(X.length - 1, (i + 1) * k)],
      ];
      const a = Math.hypot(x1 - x0, z1 - z0),
        b = Math.hypot(x2 - x1, z2 - z1),
        c = Math.hypot(x2 - x0, z2 - z0);
      const ar = Math.abs((x1 - x0) * (z2 - z0) - (z1 - z0) * (x2 - x0));
      if (ar > 1e-6) capV[i] = Math.min(25, Math.sqrt(3.5 * Math.max(6, (a * b * c) / (2 * ar))));
    }
    for (let i = n - 2; i >= 0; i--) capV[i] = Math.min(capV[i], Math.sqrt(capV[i + 1] ** 2 + 2 * 1.7 * 10));
  }
  const f = d / 10,
    i = Math.min(capV.length - 2, Math.floor(f)),
    t = Math.min(1, f - i);
  return capV[i] + (capV[i + 1] - capV[i]) * t;
}
/** Start de demo: rijden zonder trainer en zonder iets te bewaren. */
function startDemo() {
  D.v = null;
  Object.assign(D, {
    on: true,
    d: 0,
    t: 0,
    kj: 0,
    leeg: 0,
    last: performance.now(),
    zones: [0, 0, 0, 0, 0, 0, 0],
    ridden: 0,
    up: 0,
    blok: null,
    ronde: null,
    kracht: 1,
  });
  R.lastLap = null;
  if (R.W.europa) D.d = Number($('#larioKm').value) || 0;
  if (R.W.lario) {
    const target = $('#larioKm').value;
    if (target.startsWith('shot')) jumpToStop(Number(target.slice(4)));
    else D.d = Number(target) || 0;
    $('#demoTag').textContent =
      'DEMO · ↑/↓ vermogen · PgDn/PgUp ±250 m · B weer · N/V fotopunt · P fotostand · H scherm leeg · S foto';
  } else $('#demoTag').textContent = 'DEMO · ↑/↓ vermogen · PgDn/PgUp ±250 m · B weer · H overzicht · S foto';
  R.pw = [];
  verbreek();
  $('#demoTag').hidden = false;
  $('#dbg').hidden = false;
  R.state = 'riding';
  show(null);
  fs();
  requestAnimationFrame(demoTick);
}
let APPV = '?';
fetch('/gf/api/system')
  .then(r => r.json())
  .then(i => (APPV = i.version || '?'))
  .catch(() => {});
/** Vult de zwarte balk met meetwaarden, hooguit een paar keer per seconde. */
function debugInfo(now) {
  const el = $('#dbg');
  if (!el || now - (debugInfo.t || 0) < 400) return;
  debugInfo.t = now;
  const w = R.W,
    p = World.posAt(D.d),
    st = World.stats(),
    o = w.origin || { lat: 0, lon: 0 };
  const lat = o.lat - ((p.z / 6371000) * 180) / Math.PI,
    lon = o.lon + ((p.x / (6371000 * Math.cos((o.lat * Math.PI) / 180))) * 180) / Math.PI;
  const wi = w.road.width[Math.min(w.road.width.length - 1, Math.floor(D.d / 20))];
  el.textContent =
    `Garagefiets ${APPV} · wereld ${R.slug || '?'} (gebouwd met ${w.built?.app || 'ouder dan 12.10'}${w.built?.date ? ', ' + w.built.date : ''})\n` +
    `${(D.d / 1000).toFixed(3)} km · ${lat.toFixed(5)}, ${lon.toFixed(5)} · x ${p.x.toFixed(0)} z ${p.z.toFixed(0)} · ${(gradeAt(D.d) * 100).toFixed(1)}% · weg ${wi} m\n` +
    `${(D.v * 3.6).toFixed(1)} km/u (bocht max ${Math.min(99, cornerCap(D.d) * 3.6).toFixed(0)}${D.braking ? ', remt' : ''}) · ${st.backend || ''} ${st.fps ? st.fps.toFixed(0) + ' fps' : ''} · zicht ${Math.round(st.drawDist)} m · tegels ${st.ready} klaar van ${st.tiles} · ${st.calls} calls · ${(st.tris / 1e6).toFixed(1)} M drieh. · ${st.season} ${st.skyMode || ''}`;
}
/** Eén stap van de demo: snelheid uit vermogen en helling, en daarna dezelfde weg als een bericht van de server. */
function demoTick() {
  if (!D.on) return;
  requestAnimationFrame(demoTick);
  const now = performance.now(),
    dt = Math.min(0.1, (now - D.last) / 1000);
  D.last = now;
  if (R.state !== 'riding') return;
  if (D.hold) {
    // controleronde: stilstaan op de gekozen plek, of een stukje rijden (D.tempo, zie rijden() in controle.js). De fietser
    // heeft dan ook echt snelheid, zodat trappen, overhellen en ander verkeer meedoen
    D.v = World.state.v = D.tempo || 0;
    World.state.cadence = D.tempo ? 88 : 0;
    if (D.tempo) World.state.running = true;
    World.state.d = D.d;
    return;
  }
  // ook in de demo: afremmen voor bochten (zoals 'Afremmen voor bochten' bij echt fietsen) en niet in één klap op snelheid
  const g = gradeAt(D.d),
    cap = cornerCap(D.d),
    want = Math.min(steadyV(D.w, g), cap);
  D.v = D.v == null ? want : want > D.v ? Math.min(want, D.v + 0.9 * dt) : Math.max(want, D.v - 3.5 * dt);
  const v = D.v;
  D.braking = cap < D.v + 0.3 && cap < steadyV(D.w, g) - 0.5;
  const step = Math.min(R.W.length - 1 - D.d, v * dt);
  D.d += step;
  D.ridden += step;
  D.t += dt;
  D.kj += (D.w * dt) / 1000;
  D.vam = (D.vam || 0) + (v * g * 3600 - (D.vam || 0)) * Math.min(1, dt / 4); // stijgsnelheid nu, ±4 s gedempt
  const a = CFG.shared.athlete;
  D.zones[zoneOf(D.w, a.ftp, a.power_zones)] += dt;
  // de energiereserve van de demo, dezelfde rekenwijze als app/reserve.py
  const vol = (a.w_kj || 20) * 1000,
    over = D.w - a.ftp;
  D.leeg = over > 0 ? Math.min(vol, (D.leeg || 0) + over * dt) : (D.leeg || 0) * Math.exp((over * dt) / vol);
  World.state.d = D.d;
  World.state.v = v;
  World.state.cadence = 88;
  World.state.power = D.w;
  World.state.running = true;
  try {
    debugInfo(now);
  } catch {}
  if ((D.n = (D.n || 0) + 1) % 6 === 0) {
    const training = demoTraining(),
      rest = training?.plan?.soort === 'interval' && over > 2 ? training.plan.meter / Math.max(1, v) : 0,
      pct = j => Math.round(100 * Math.max(0, 1 - j / vol));
    onState({
      power: D.w,
      avg_power: D.w,
      zones: { power: D.zones },
      v,
      hr: null,
      cadence: 88,
      grade: g,
      elapsed: D.t,
      running: true,
      d: D.d,
      lap: { n: 1, time: D.t, avg_power: D.w, dist: D.ridden },
      kj: Math.round(D.kj),
      ride: { avg_kmh: (D.ridden / Math.max(D.t, 1)) * 3.6, vam: Math.max(0, Math.round(D.vam || 0)) },
      braking: !!D.braking,
      surface: null,
      wind: { on: false },
      workout: training,
      sturing: D.erg === false ? 'helling' : 'vermogen',
      last_lap: D.ronde,
      reserve: rest
        ? { pct: pct(D.leeg), na: pct(D.leeg + over * rest) }
        : { pct: pct(D.leeg), nog: over > 5 ? Math.round((vol - D.leeg) / over) : null },
      demo: true,
    });
  }
}
/** Demo van een trainingsrit: de blokken komen uit de rit, en met ERG aan rijdt de demo precies het gevraagde vermogen. */
function demoTraining() {
  const blokken = R.W.rit?.blokken;
  if (!blokken?.length) return null;
  const i = blokken.findIndex(b => D.d < b.tot),
    b = blokken[i],
    n = blokken.filter(q => q.soort === 'interval').length;
  const k = D.kracht || 1;
  if (!b) return { name: R.naam, intensity: k, done: true };
  const nr = blokken.slice(0, i + 1).filter(q => q.soort === 'interval').length,
    volg = blokken[i + 1];
  if (D.blok !== i) {
    const vorig = blokken[D.blok];
    if (vorig && D.d - vorig.tot < 60 && D.d >= vorig.tot)
      D.ronde = {
        n: (D.ronde?.n || 0) + 1,
        kind: 'workout',
        naam: vorig.naam,
        time: D.t - D.blokT,
        avg_power: Math.round(((D.kj - D.blokKj) * 1000) / Math.max(1, D.t - D.blokT)),
        kj: Math.round(D.kj - D.blokKj),
      };
    Object.assign(D, { blok: i, blokT: D.t, blokKj: D.kj });
  }
  if (D.erg !== false) D.w = Math.round(b.watt * k);
  return {
    name: R.naam,
    intensity: k,
    done: false,
    target: Math.round(b.watt * k),
    n: blokken.length,
    i,
    plan: {
      soort: b.soort,
      nr,
      n,
      naam: b.naam,
      meter: Math.max(0, Math.round(b.tot - D.d)),
      deel: Math.max(0, Math.min(1, (D.d - b.van) / Math.max(1, b.tot - b.van))),
      bezig: Math.round(D.t - D.blokT),
      top: (b.klim ?? 0) >= 0,
      straks: volg
        ? `Daarna ${volg.soort === 'interval' ? `${volg.naam}: ${fmt(volg.duur)} op ${Math.round(volg.watt * k)} W` : `${volg.soort}: ${fmt(volg.duur)}`}`
        : '',
    },
  };
}
/** Stopt de demo en zet licht en camera terug zoals ze waren. */
function stopDemo() {
  D.on = false;
  $('#demoTag').hidden = true;
  $('#dbg').hidden = true;
  if (beforeTour) {
    const c = beforeTour;
    beforeTour = null;
    World.setLight(c.light);
    World.setCamera(c.cam);
    $('#light').value = c.light;
    document.querySelectorAll('.camR').forEach(r => (r.value = c.cam));
    document.querySelectorAll('.camL').forEach(l => (l.textContent = camLabel(c.cam)));
  }
}
$('#demo').onclick = async () => {
  Sound.setEnabled(false);
  show(null);
  fs();
  const slug = R.slug;
  if (!(Number($('#larioKm').value) > 0)) await vliegIn(); // alleen als je bij het begin start
  if (R.slug === slug) startDemo();
};
// controleronde: demo starten en automatisch langs relevante plekken (web3d/controle.js)
$('#tour').onclick = () => controleronde();
/** Demo starten en langs de plekken rijden. auto: zie runTour. */
async function controleronde(auto = null) {
  Sound.setEnabled(false);
  const extra = ($('#tourKm').value || '')
    .split(/[;\s]+|,(?=\s)/)
    .map(v => parseFloat(v.replace(',', '.')))
    .filter(v => v >= 0 && v * 1000 <= R.W.length);
  startDemo();
  const demoText = $('#demoTag').textContent;
  return runTour(
    {
      World,
      R,
      D,
      gradeAt,
      cornerCap,
      stops,
      version: () => APPV,
      toast,
      setDemoText: t => ($('#demoTag').textContent = t || demoText),
    },
    extra,
    auto
  );
}
document.addEventListener('keydown', e => {
  if (!$('#ride').classList.contains('on') || ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return;
  const k = e.key;
  if (k === 'h' || k === 'H') document.body.classList.toggle('nohud');
  if ((k === 'k' || k === 'K') && World.cycleMap)
    toast('Kaart: ' + { near: 'dichtbij', route: 'hele route', off: 'uit' }[World.cycleMap()]);
  if (k.toLowerCase() === 'b' && !e.repeat && !e.ctrlKey && !e.metaKey) {
    weatherMenu.selectedIndex = (weatherMenu.selectedIndex + 1) % weatherMenu.length;
    weatherMenu.onchange();
    toast('Weer: ' + weatherMenu.selectedOptions[0].textContent);
  }
  if (k === 't' || k === 'T') {
    const o = [...$('#light').options].map(q => q.value);
    setLight(o[(o.indexOf($('#light').value) + 1) % o.length]);
  }
  if (k.toLowerCase() === 'p' && !e.repeat && !e.ctrlKey && !e.metaKey && R.W?.lario)
    photoQuality(!World.photoActive());
  if (!D.on) return;
  if (R.W?.lario && !e.repeat && !e.ctrlKey && !e.altKey && !e.metaKey) {
    if (k.toLowerCase() === 'n') {
      const i = stops.findIndex(a => a.d > D.d + 1.5);
      jumpToStop(i < 0 ? 0 : i);
    }
    if (k.toLowerCase() === 'v') {
      let i = stops.length - 1;
      while (i >= 0 && stops[i].d >= D.d - 14) i--;
      jumpToStop(i < 0 ? stops.length - 1 : i);
    }
  }
  if (k === 'ArrowUp') {
    D.w = Math.min(600, D.w + 25);
    toast(`Demo: ${D.w} W`);
  }
  if (k === 'ArrowDown') {
    D.w = Math.max(75, D.w - 25);
    toast(`Demo: ${D.w} W`);
  }
  if (k === 'PageDown' || k === 'PageUp') {
    e.preventDefault();
    if (e.repeat) return;
    const prev = D.d;
    World.state.d = D.d = Math.max(0, Math.min(R.W.length - 1, prev + (k === 'PageDown' ? 250 : -250)));
    R.pw = [];
    toast((D.d > prev ? '+' : '') + Math.round(D.d - prev) + ' m');
  }
});
window.G3D = { World, R, D, open: openRide };
Testronde.begin({ api, toast, open: openRide, rijd: controleronde });
window.GF3D_reload = () => loadList().catch(e => toast(e.message));
loadList().then(Testronde.hervat, e => {
  $('#mStand').textContent = 'De routes laden niet: ' + e.message;
  toast(e.message);
});
