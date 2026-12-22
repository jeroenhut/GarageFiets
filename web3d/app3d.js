// Garagefiets 3D · rijscherm: routelijst, startscherm, HUD, pauzemenu, toetsen, demo (zelf rijdend) en de
// websocket naar de rit op de server (/gf/ws/ride/<slug>). De fysica van een echte rit draait op de server
// (app/server.py); de demo rekent zelf (steadyV, cornerCap). De 3D-scène zit in world3d.js.
import { seasonSetting } from './daylight.js';
import { stops } from './larioStops.js';
import { runTour } from './controle.js';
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
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
};
const mode = $('#apiMode');
mode.value = localStorage.getItem('gf3d.renderer') === 'gl' ? 'gl' : 'auto';
mode.onchange = () => {
  localStorage.setItem('gf3d.renderer', mode.value);
  location.reload();
};
const lookMode = $('#lookMode');
lookMode.value = ['nieuw', 'klassiek'].includes(localStorage.getItem('gf3d.look'))
  ? localStorage.getItem('gf3d.look')
  : 'auto';
lookMode.onchange = () => {
  localStorage.setItem('gf3d.look', lookMode.value);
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
const km = m => (m / 1000).toFixed(1),
  km2 = m => (m / 1000).toFixed(2);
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
  toast.h = setTimeout(() => e.classList.remove('on'), 2500);
}

// ------------------------------------------------------------------ bibliotheek
let poll = null;
let saveRider = Promise.resolve();
for (const id of ['#riderType', '#pauseRider'])
  for (const option of ['shell', 'lens']) {
    $(id + option).onchange = e => {
      CFG.shared.avatar[option] = e.target.value;
      setRider(CFG.shared.avatar.rider);
    };
  }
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

$('#pickGpx').onclick = () => $('#gpxInput').click();
$('#gpxInput').onchange = async e => {
  const file = e.target.files[0];
  if (!file) return;
  const status = $('#gpxStatus');
  $('#pickGpx').disabled = true;
  const data = new FormData();
  data.append('file', file);
  try {
    status.textContent = 'GPX inlezen…';
    const route = await api('/gf/api/routes/import', { method: 'POST', headers: {}, body: data });
    await loadList();
    status.textContent = route.name + ' is opgeslagen. Klik op Wereld bouwen bij de route.';
    Array.from(document.querySelectorAll('[data-build]'))
      .find(el => el.dataset.build === route.slug)
      ?.scrollIntoView({ block: 'center' });
  } catch (err) {
    status.textContent = 'Import mislukt · ' + err.message;
  } finally {
    e.target.value = '';
    $('#pickGpx').disabled = false;
  }
};
async function details(el) {
  if (!el.open || el.dataset.loaded) return;
  const root = el.querySelector('div');
  root.textContent = 'Keuzes ophalen…';
  try {
    const j = await api('/worlds/' + encodeURIComponent(el.dataset.audit) + '/keuzes.json');
    const names = {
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
    const parcels = new Map();
    for (const f of j.fields) {
      const key =
        (names[f.type] || f.type) +
        ' · ' +
        ({
          stijl: 'streekschatting',
          fototint: 'fototint',
          CTY: 'Copernicus',
          WorldCover: 'WorldCover en streekschatting',
        }[f.source] || f.source);
      parcels.set(key, (parcels.get(key) || 0) + 1);
    }
    const rows = j.buildings
      .slice(0, 100)
      .map(b => {
        const id = encodeURIComponent(b.model);
        const model =
          b.model === 'kerk'
            ? 'kerk'
            : `<a href="/static3d/packs/europa/index.html#${id}" target="_blank" rel="noopener">${esc(b.model.replace('_', ' · '))}</a>`;
        const source =
          [
            b.tag ? 'OSM-kenmerk' : '',
            b.photo ? 'zijbeeld' : '',
            b.ortho ? 'luchtfoto' : '',
            b.heightSource && b.heightSource !== 'model' ? 'hoogte via ' + esc(b.heightSource) : '',
          ]
            .filter(Boolean)
            .join(' + ') || 'streek en vorm';
        return `<tr><td>${b.m} m · ${b.side === 'left' ? 'links' : 'rechts'}</td><td>${model}</td><td>${esc(b.wall.replace('eu_', ''))} · ${esc(b.roof.replace('eu_', ''))}</td><td>${esc(b.detail)}</td><td>${source}</td></tr>`;
      })
      .join('');
    const layers = {
      dtm: 'hoogtepunten',
      heights: 'gebouwhoogtes',
      canopy: 'boomhoogtes',
      localObjects: 'kaartobjecten',
      localPhotos: 'straatbeelden',
    };
    const counts = Object.entries(j.sources || {})
      .filter(([k, v]) => v && layers[k])
      .map(([k, v]) => Number(v).toLocaleString('nl-NL') + ' ' + layers[k]);
    root.innerHTML = `<p>${[...parcels].map(([k, n]) => n + ' × ' + esc(k)).join(' &nbsp; / &nbsp; ')}</p>
      ${counts.length ? '<p>Lokale bronnen · ' + counts.join(' / ') + '</p>' : ''}
      <p>De naam opent het basismodel. De bouwer past het aan de plattegrond aan. ${j.buildings.length > 100 ? 'Je ziet de eerste 100 gebouwen.' : ''}</p>
      <table><thead><tr><th>Afstand</th><th>Model</th><th>Gevel en dak</th><th>Detail</th><th>Aanwijzingen</th></tr></thead><tbody>${rows}</tbody></table>`;
    el.dataset.loaded = '1';
  } catch (e) {
    root.textContent = e.message;
  }
}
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
/** Regel onder een wereld: waar de gebouwen vandaan komen, met de verplichte bronvermelding. */
function gebouwRegel(stats) {
  const g = stats?.gebouwbronnen;
  if (!g) return '';
  const van = (g.bronnen || []).map(
    b => `${b.aantal} ${b.soort === 'dak' ? 'met echt dak' : 'met gemeten hoogte'} (${esc(b.credit || b.naam)})`
  );
  const mis = Object.entries(g.fouten || {}).map(([k, v]) => `${esc(k)}: ${esc(v)}`);
  if (!van.length && !mis.length) return '';
  return `<div class="euReport">Gebouwen: ${van.join(' · ') || 'alleen OpenStreetMap'}${mis.length ? `<br>⚠ ${mis.join(' · ')}` : ''}</div>`;
}
async function loadList() {
  clearTimeout(poll);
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
  const list = await api('/api3d/worlds');
  let busy = false;
  const cards = list
    .filter(r => r.europe)
    .map(
      r => `<article class="euDemo" style="--beeld:url('/static3d/packs/europa/preview/${r.europe}.jpg')">
    <div><small>${esc(r.region)} · ${km2(r.length).replace('.', ',')} km · ${r.climb} hm</small>
    <h3>${esc(r.name)}</h3><p>${esc(r.description)}</p><button class="b p" data-ride="${r.slug}">Fietsen</button></div></article>`
    )
    .join('');
  const panel = `<div class="euHeader"><div><strong>Europa</strong> <span>Vier fictieve proefritten · offline</span></div>
    <a target="_blank" rel="noopener" href="/static3d/packs/europa/index.html">Modellen en materialen ↗</a></div>
    <div class="euList">${cards}</div>`;
  $('#list').innerHTML = list.length
    ? list
        .filter(r => !r.europe)
        .map(r => {
          if (r.builtin)
            return `<article class="larioRide">
      <div class="larioText"><div class="larioRegion">LOMBARDIA &nbsp; / &nbsp; LAGO DI COMO</div>
      <h2>Domaso – Livo</h2>
      <div class="larioMeta">${km2(r.length).replace('.', ',')} km &nbsp; · &nbsp; ${r.climb} m stijgen</div>
      <button class="b p big" data-ride="${r.slug}">Fietsen</button>
      <a class="larioHint" href="/static3d/packs/lario/index.html" target="_blank" rel="noopener">3D-modellen en materialen ↗</a></div>
      <small>© OpenStreetMap contributors · ESA WorldCover 2021 · Mapzen</small>
    </article>${panel}`;
          const w = r.world || {};
          const eu = w.stats?.europa;
          const run = w.state === 'queued' || (w.state === 'building' && Date.now() / 1000 - (w.updated || 0) < 120);
          busy ||= run;
          const st =
            w.state === 'queued'
              ? '⏳ wacht op de pc'
              : run
                ? `⚙️ ${esc(w.stage)} ${w.pct}% <span class="mut">(${esc(w.host)})</span>`
                : w.state === 'error'
                  ? `<span style="color:var(--warn)">Fout: ${esc(w.error)}</span>`
                  : r.ready
                    ? `✓ wereld klaar · ${w.stats?.buildings ?? 0} gebouwen · ${w.stats?.trees ?? 0} bomen · ${w.stats?.objects ?? 0} objecten${w.stats?.ortho_tiles ? ' · luchtfoto' : ''}${w.stats?.check ? ` · controle: ${w.stats.check.buildings_moved} huizen van de weg geschoven, ${w.stats.check.buildings_removed} weggehaald, ${w.stats.check.objects_moved + w.stats.check.objects_removed} objecten verplaatst/weg` : ''}`
                    : 'nog geen wereld';
          return `<div class="card"><div class="item"><h3>${esc(r.name)}</h3><span class="mut">${km(r.length || 0)} km${r.climb != null ? ` · ${r.climb} hm` : ''}</span>
      ${r.ready ? `<button class="b p" data-ride="${r.slug}">Fietsen</button>` : ''}
      ${run ? '' : `<button class="b" data-build="${r.slug}">${r.ready ? 'Opnieuw bouwen' : 'Wereld bouwen'}</button>`}
      <span class="mut">${st}</span></div>
      ${r.ready ? gebouwRegel(w.stats) : ''}
      ${
        eu && r.ready
          ? `<div class="euReport">${esc(eu.styles.join(' · '))} · ${eu.variants} gebouwvarianten · ${eu.photoMatches} lokale fotomatches · ${Object.values(eu.crops).reduce((a, b) => a + b, 0)} akkers · ${eu.copernicus} via gewaskaart &nbsp;<a href="/worlds/${r.slug}/keuzes.json" target="_blank" rel="noopener">Alle keuzes als JSON ↗</a>
      <details data-audit="${r.slug}"><summary>Bekijk de keuzes per gebouw en perceel</summary><div></div></details></div>`
          : ''
      }${run && w.state !== 'queued' ? `<div class="bar"><div style="width:${w.pct}%"></div></div>` : ''}</div>`;
        })
        .join('')
    : '<div class="card">Nog geen routes. Maak er een bij <b>Route maken</b> of importeer een GPX.</div>';
  $('#list')
    .querySelectorAll('[data-audit]')
    .forEach(el => (el.ontoggle = () => details(el)));
  $('#list')
    .querySelectorAll('[data-build]')
    .forEach(
      b =>
        (b.onclick = async () => {
          await api(`/api3d/worlds/${b.dataset.build}/build`, { method: 'POST' });
          loadList();
        })
    );
  $('#list')
    .querySelectorAll('[data-ride]')
    .forEach(
      b =>
        (b.onclick = () =>
          openRide(b.dataset.ride).catch(e => {
            leave();
            toast('Laden mislukt · ' + e.message);
            console.error(e);
          }))
    );
  if (busy) poll = setTimeout(loadList, 3000);
}

// ------------------------------------------------------------------ rit openen
async function openRide(slug) {
  $('#lib').classList.remove('on');
  $('#ride').classList.add('on');
  document.body.classList.add('riding');
  $('#larioDemo').hidden = slug !== 'domaso-livo-lario-3d-1';
  $('#fotoQ').checked = false;
  $('#autoQ').disabled = false;
  const progress = $('#larioLoad');
  progress.textContent = slug === 'domaso-livo-lario-3d-1' ? 'Domaso – Livo laden…' : 'Wereld laden…';
  progress.hidden = false;
  let W;
  try {
    W = await World.loadWorld(slug, $('#c3d'));
  } finally {
    progress.hidden = true;
  }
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
      select.append(new Option((d / 1000).toFixed(2).replace('.', ',') + ' · ' + title, d));
  }
  const det = await api(`/api3d/routes/${slug}`);
  Object.assign(R, { slug, W, prof: det.profile, state: 'idle', pw: [], last: null });
  let acc = 0;
  R.cum = det.profile.ele.map((e, i) => (acc += i ? Math.max(0, e - det.profile.ele[i - 1]) : 0));
  $('#rname').textContent = det.name;
  $('#stTitle').textContent = det.name;
  $('#dT').textContent = km2(W.length) + ' km';
  $('#cT').textContent = Math.round(R.cum.at(-1)) + ' m';
  await setRider(CFG.shared.avatar.rider === 'vrouw' ? 'vrouw' : 'man', false);
  World.state.d = 0;
  $('#bike').innerHTML = (CFG.shared.bikes || []).map(b => `<option value="${b.id}">${esc(b.name)}</option>`).join('');
  $('#bike').value = CFG.shared.bike_id;
  try {
    const wl = await api('/gf/api/workouts');
    $('#woSel').innerHTML =
      '<option value="">Geen: vrij fietsen</option>' +
      wl.workouts
        .filter(w => !w.error)
        .map(
          w =>
            `<option value="${w.source}|${w.id}">${w.source === 'icu' ? '📅 ' + (w.date || '') + ' ' : '📄 '}${esc(w.name)}</option>`
        )
        .join('');
  } catch {}
  $('#windOn').checked = !!CFG.shared.wind?.enabled;
  $('#soundOn').checked = CFG.shared.sound?.enabled !== false;
  const s = await api('/gf/api/sensors');
  $('#sTr').textContent = s.trainer;
  $('#sHr').textContent = s.hr;
  show('startCard');
  connect(slug);
  drawProfile(0);
  setLight(savedLight, true);
}
function connect(slug) {
  ws = new WebSocket(`ws://${location.host}/gf/ws/ride/${slug}`);
  ws.onopen = () => {
    send({ cmd: 'wind', value: $('#windOn').checked });
    send({ cmd: 'bike', id: $('#bike').value });
    if (R.wo) send({ cmd: 'workout', ref: R.wo });
  };
  ws.onmessage = e => onState(JSON.parse(e.data));
  ws.onclose = () => {
    if (R.slug === slug && R.state !== 'done' && $('#ride').classList.contains('on'))
      setTimeout(() => connect(slug), 2000);
  };
}
const send = o => ws?.readyState === 1 && ws.send(JSON.stringify(o));
function show(id) {
  $('#ov').hidden = !id;
  ['startCard', 'menuCard', 'doneCard'].forEach(c => ($('#' + c).hidden = c !== id));
}
async function fs() {
  try {
    if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
    await navigator.keyboard?.lock?.(['Escape']);
  } catch {}
}
$('#go').onclick = () => {
  Sound.resume();
  Sound.setEnabled($('#soundOn').checked);
  fs();
  send({ cmd: 'start' });
  R.state = 'riding';
  show(null);
};
$('#resume').onclick = () => {
  Sound.resume();
  fs();
  if (!D.on) send({ cmd: 'start' });
  R.state = 'riding';
  D.last = performance.now();
  show(null);
};
function pause() {
  if (R.state !== 'riding') return;
  Sound.pause();
  send({ cmd: 'pause' });
  R.state = 'paused';
  document.body.classList.remove('idle');
  show('menuCard');
}
$('#menuBtn').onclick = () => (R.state === 'riding' ? pause() : R.state === 'paused' ? $('#resume').click() : null);
$('#stop').onclick = () => (D.on ? leave() : send({ cmd: 'stop' }));
$('#lapBtn').onclick = () => {
  $('#resume').click();
  setTimeout(() => send({ cmd: 'lap' }), 300);
};
$('#shot').onclick = () => shot('handmatig');
function leave() {
  World.suspend();
  if (World.photoActive()) photoQuality(false);
  stopDemo();
  document.body.classList.remove('idle', 'nohud');
  ws && ((ws.onclose = null), ws.close());
  R.state = 'idle';
  R.slug = null;
  document.body.classList.remove('riding');
  navigator.keyboard?.unlock?.();
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  $('#ride').classList.remove('on');
  $('#lib').classList.add('on');
  loadList();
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
  if (!document.fullscreenElement && R.state === 'riding') pause();
});
document.addEventListener('keydown', e => {
  if (!$('#ride').classList.contains('on') || ['INPUT', 'SELECT'].includes(e.target.tagName)) return;
  const k = e.key;
  if (k === 'Escape' || k === ' ' || k === 'm' || k === 'M') {
    e.preventDefault();
    if (R.state !== 'idle') $('#menuBtn').click();
  }
  if ((k === 'l' || k === 'L') && R.state === 'riding') send({ cmd: 'lap' });
  if (k === '+' || k === '=') send({ cmd: 'intensity', delta: 0.05 });
  if (k === '-') send({ cmd: 'intensity', delta: -0.05 });
  if (!D.on && (k === 'n' || k === 'N')) send({ cmd: 'skip' });
  if (k === 's' || k === 'S') shot('handmatig');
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
function onState(s) {
  R.last = s;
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
  $('#grade').textContent = (s.grade * 100).toFixed(1);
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
  const W = s.workout;
  $('#wo').hidden = !W || !!W.error;
  if (W && !W.error) {
    $('#woName').textContent = W.name.toUpperCase();
    $('#woInt').textContent = Math.round(W.intensity * 100) + '%';
    $('#woT').textContent = W.done ? '–' : W.free ? 'vrij' : W.target;
    $('#woL').textContent = W.done ? 'klaar' : fmt(W.left);
    $('#woLbl').textContent = W.done ? 'workout' : W.label || `stap ${W.i + 1}/${W.n}`;
    $('#woNext').textContent = W.next
      ? `Daarna ${fmt(W.next.dur)} ${W.next.free ? 'vrij' : '@ ' + W.next.w + ' W'}`
      : '';
    $('#pw').style.color = W.target
      ? Math.abs(p3 - W.target) <= W.target * 0.05
        ? '#4cd964'
        : p3 < W.target
          ? '#7fd3ff'
          : '#ff6b5e'
      : '';
  } else $('#pw').style.color = '';
  if (s.last_lap && R.lastLap !== s.last_lap.n) {
    R.lastLap = s.last_lap.n;
    toast(`🏁 Ronde ${s.last_lap.n}: ${fmt(s.last_lap.time)} · ${s.last_lap.avg_power} W`);
  }
  try {
    if (!s.demo) Sound.update(s);
  } catch {}
  drawProfile(s.d);
  if (s.finished && R.state === 'riding') {
    R.state = 'finishing';
    shot('finish');
  }
  if (s.saved) {
    if (s.saved.error) toast(s.saved.error);
    else {
      R.state = 'done';
      $('#doneTxt').innerHTML =
        `${km2(s.saved.distance)} km · ${fmt(s.saved.seconds)} · gem ${Math.round(s.saved.avg_power)} W · NP ${Math.round(s.saved.np)} W${s.saved.tss ? ' · TSS ' + Math.round(s.saved.tss) : ''}<br>FIT staat bij Ritten${CFG.shared.strava.auto_upload || CFG.shared.intervals.auto_upload ? ' en wordt automatisch geüpload' : ''}.`;
      show('doneCard');
    }
  }
}
// afstand vloeiend vooruit rekenen tussen de berichten (10 per seconde) -> 60 fps beweging
(function tick() {
  requestAnimationFrame(tick);
  const s = R.last;
  if (!s || D.on) return;
  World.state.d = s.d + (s.running ? (s.v * (performance.now() - R.lastT)) / 1000 : 0);
  World.state.v = s.v;
  World.state.cadence = s.cadence;
  World.state.power = s.power;
  World.state.running = s.running;
})();

const gradeColor = g =>
  g >= 0.1
    ? '#b3261e'
    : g >= 0.07
      ? '#e5484d'
      : g >= 0.045
        ? '#f28a30'
        : g >= 0.02
          ? '#f2c230'
          : g >= -0.02
            ? '#4cd964'
            : '#3fb6a8';
function drawProfile(d) {
  const c = $('#prof'),
    p = R.prof;
  if (!p) return;
  const Wd = (c.width = c.clientWidth * devicePixelRatio),
    H = (c.height = c.clientHeight * devicePixelRatio),
    x = c.getContext('2d');
  const L = p.dist.at(-1),
    emin = Math.min(...p.ele),
    span = Math.max(Math.max(...p.ele) - emin, 25);
  const X = v => 10 + ((Wd - 20) * v) / L,
    Y = e => H - 2 - (H * 0.8 * (e - emin)) / span;
  for (let i = 1; i < p.dist.length; i++) {
    x.fillStyle = gradeColor(p.grade[i]);
    x.globalAlpha = p.dist[i] <= d ? 1 : 0.55;
    x.beginPath();
    x.moveTo(X(p.dist[i - 1]), H);
    x.lineTo(X(p.dist[i - 1]), Y(p.ele[i - 1]));
    x.lineTo(X(p.dist[i]), Y(p.ele[i]));
    x.lineTo(X(p.dist[i]), H);
    x.fill();
  }
  x.globalAlpha = 1;
  x.fillStyle = '#fff';
  x.fillRect(X(d) - devicePixelRatio, 0, 2 * devicePixelRatio, H);
}
async function shot(label) {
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
  if (!$('#ride').classList.contains('on') || ['INPUT', 'SELECT'].includes(e.target.tagName)) return;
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
    if (R.state === 'riding') document.body.classList.add('idle');
  }, 2500);
});

// ------------------------------------------------------------------ licht
function setLight(m, quiet) {
  m = World.setLight(m);
  $('#light').value = m;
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

// ------------------------------------------------------------------ demo: de route rijdt vanzelf (voor foto's en testen)
const D = { on: false, w: 250, d: 0, t: 0, kj: 0, last: 0, zones: [0, 0, 0, 0, 0, 0, 0], ridden: 0, up: 0 };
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
    for (let i = n - 2; i >= 0; i--) capV[i] = Math.min(capV[i], Math.sqrt(capV[i + 1] ** 2 + 2 * 3 * 10));
  }
  const f = d / 10,
    i = Math.min(capV.length - 2, Math.floor(f)),
    t = Math.min(1, f - i);
  return capV[i] + (capV[i + 1] - capV[i]) * t;
}
function startDemo() {
  D.v = null;
  Object.assign(D, {
    on: true,
    d: 0,
    t: 0,
    kj: 0,
    last: performance.now(),
    zones: [0, 0, 0, 0, 0, 0, 0],
    ridden: 0,
    up: 0,
  });
  if (R.W.europa) D.d = Number($('#larioKm').value) || 0;
  if (R.W.lario) {
    const target = $('#larioKm').value;
    if (target.startsWith('shot')) jumpToStop(Number(target.slice(4)));
    else D.d = Number(target) || 0;
    $('#demoTag').textContent =
      'DEMO · ↑/↓ vermogen · PgDn/PgUp ±250 m · B weer · N/V fotopunt · P fotostand · H scherm leeg · S foto';
  } else $('#demoTag').textContent = 'DEMO · ↑/↓ vermogen · PgDn/PgUp ±250 m · B weer · H overzicht · S foto';
  R.pw = [];
  ws && ((ws.onclose = null), ws.close());
  ws = null;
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
function demoTick() {
  if (!D.on) return;
  requestAnimationFrame(demoTick);
  const now = performance.now(),
    dt = Math.min(0.1, (now - D.last) / 1000);
  D.last = now;
  if (R.state !== 'riding') return;
  if (D.hold) {
    // controleronde: stilstaan op de gekozen plek
    D.v = 0;
    World.state.v = 0;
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
  World.state.d = D.d;
  World.state.v = v;
  World.state.cadence = 88;
  World.state.power = D.w;
  World.state.running = true;
  try {
    debugInfo(now);
  } catch {}
  if ((D.n = (D.n || 0) + 1) % 6 === 0) {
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
      workout: null,
      demo: true,
    });
  }
}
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
$('#demo').onclick = () => {
  Sound.setEnabled(false);
  startDemo();
};
// controleronde: demo starten en automatisch langs relevante plekken (web3d/controle.js)
$('#tour').onclick = async () => {
  Sound.setEnabled(false);
  const extra = ($('#tourKm').value || '')
    .split(/[;\s]+|,(?=\s)/)
    .map(v => parseFloat(v.replace(',', '.')))
    .filter(v => v >= 0 && v * 1000 <= R.W.length);
  startDemo();
  const demoText = $('#demoTag').textContent;
  await runTour(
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
    extra
  );
};
document.addEventListener('keydown', e => {
  if (!$('#ride').classList.contains('on') || ['INPUT', 'SELECT'].includes(e.target.tagName)) return;
  const k = e.key;
  if (k === 'h' || k === 'H') document.body.classList.toggle('nohud');
  if ((k === 'k' || k === 'K') && World.cycleMap)
    toast('Kaart: ' + { near: 'dichtbij', route: 'hele route', off: 'uit' }[World.cycleMap()]);
  if (k.toLowerCase() === 'b' && !e.repeat && !e.ctrlKey && !e.metaKey) {
    weatherMenu.selectedIndex = (weatherMenu.selectedIndex + 1) % weatherMenu.length;
    weatherMenu.onchange();
    toast('Weer · ' + weatherMenu.selectedOptions[0].textContent);
  }
  if (k === 't' || k === 'T') {
    const o = ['middag', 'ochtend', 'avond', 'echt'];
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
window.G3D = { World, R, D };
window.GF3D_reload = () => loadList().catch(e => toast(e.message));
loadList().catch(e => {
  $('#list').innerHTML = `<div class="card">Kan Garagefiets-gegevens niet laden: ${esc(e.message)}</div>`;
});
