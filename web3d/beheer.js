// Garagefiets 3D · beheer: route maken, ritten en instellingen in hetzelfde programma als het fietsen.
// Praat met de Garagefiets-server onder /gf (trainer, routes, ritten, Strava, intervals.icu).
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const api = async (url, opt = {}) => {
  const r = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...opt });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
};
const km = m => (m / 1000).toFixed(1),
  km2 = m => (m / 1000).toFixed(2);
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const fmtMin = s => {
  s = Math.round(s || 0);
  const h = Math.floor(s / 3600),
    m = Math.floor((s % 3600) / 60),
    x = String(s % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`;
};
const ZC = ['--z1', '--z2', '--z3', '--z4', '--z5', '--z6', '--z7'].map(
  v => getComputedStyle(document.documentElement).getPropertyValue(v).trim() || '#888'
);
let CFG = null;

// ================================================================= tabbladen
const TABS = ['start', 'lib', 'train', 'make', 'rides', 'settings'];
/** Opent een tabblad en zet het in het adres, zodat vernieuwen je op dezelfde plek brengt. */
export function showTab(t) {
  if (document.body.classList.contains('riding')) return;
  $$('#gfnav [data-t]').forEach(b => b.classList.toggle('on', b.dataset.t === t));
  TABS.forEach(id => $('#' + id).classList.toggle('on', id === t));
  try {
    history.replaceState(null, '', t === 'start' ? location.pathname : '#' + t);
  } catch {}
  if (t === 'lib' || t === 'start') window.GF3D_reload?.();
  if (t === 'train') window.GF3D_trainen?.();
  if (t === 'make') initMap();
  if (t === 'rides') loadRides();
  if (t === 'settings') loadCfg();
}
$$('#gfnav [data-t]').forEach(b => (b.onclick = () => showTab(b.dataset.t)));
window.gfTab = showTab;

// ================================================================= instellingen
const getPath = (o, p) => p.split('.').reduce((a, k) => a?.[k], o);
const setPath = (o, p, v) => {
  const ks = p.split('.');
  let a = o;
  ks.slice(0, -1).forEach(k => (a = a[k] ??= {}));
  a[ks.at(-1)] = v;
};
const inputVal = el =>
  el.type === 'checkbox' ? el.checked : el.type === 'number' ? parseFloat(el.value) : el.value.trim();
const setInput = (el, v) => {
  if (el.type === 'checkbox') el.checked = !!v;
  else el.value = v ?? '';
};

/** Vult het scherm Instellingen. `data-l` = instelling van deze computer, `data-s` = gedeeld met alle computers. */
async function loadCfg() {
  CFG = await api('/gf/api/config');
  $$('#settings [data-l]').forEach(el => setInput(el, CFG.local[el.dataset.l]));
  $('#buildHere').checked = !!(CFG.local.render_here || CFG.local.auto_render);
  $$('#settings [data-s]').forEach(el => setInput(el, getPath(CFG.shared, el.dataset.s)));
  $('#pzIn').innerHTML = CFG.shared.athlete.power_zones
    .map((v, i) => `<input type="number" value="${v}" title="Z${i + 1}" aria-label="Vermogenszone ${i + 1}">`)
    .join('');
  $('#hzIn').innerHTML = CFG.shared.athlete.hr_zones
    .map((v, i) => `<input type="number" value="${v}" title="Z${i + 1}" aria-label="Hartslagzone ${i + 1}">`)
    .join('');
  $$('#pzIn input, #hzIn input, #settings [data-s^="athlete"]').forEach(el => (el.oninput = zonePreview));
  zonePreview();
  $('#hostName').textContent = CFG.host;
  drawBikes(CFG.shared.bikes || []);
  loadSystem();
  try {
    const st = await api('/gf/api/strava');
    $('#stravaState').textContent = st.connected ? 'gekoppeld ✓' : 'niet gekoppeld';
  } catch {}
}
const TIRE_OPTS = [
  ['race', 'race 25–28 mm'],
  ['allroad', 'allroad 32–35 mm'],
  ['gravel', 'gravel 40 mm+'],
];
/** Tabel met je fietsen. */
function drawBikes(list) {
  $('#bikesTbl').innerHTML =
    '<tr><th>Naam</th><th>kg</th><th>CdA</th><th>Banden</th><th></th></tr>' +
    list
      .map(
        (b, i) => `<tr data-i="${i}" data-id="${esc(b.id)}">
    <td><input class="bn" value="${esc(b.name)}"></td><td><input class="bw" type="number" step="0.1" value="${b.weight}"></td>
    <td><input class="bc" type="number" step="0.01" value="${b.cda}"></td>
    <td><select class="bt">${TIRE_OPTS.map(([k, l]) => `<option value="${k}"${b.tire === k ? ' selected' : ''}>${l}</option>`).join('')}</select></td>
    <td><button class="b bd" title="Verwijderen">✕</button></td></tr>`
      )
      .join('');
  $$('#bikesTbl .bd').forEach(
    x =>
      (x.onclick = () => {
        const l = readBikes();
        l.splice(+x.closest('tr').dataset.i, 1);
        drawBikes(l);
      })
  );
}
const readBikes = () =>
  $$('#bikesTbl tr[data-i]').map((tr, i) => ({
    id: tr.dataset.id || 'fiets' + Date.now() + i,
    name: tr.querySelector('.bn').value,
    weight: +tr.querySelector('.bw').value,
    cda: +tr.querySelector('.bc').value,
    tire: tr.querySelector('.bt').value,
  }));
$('#bikeAdd').onclick = () => {
  const l = readBikes();
  l.push({ id: 'fiets' + Date.now(), name: 'Nieuwe fiets', weight: 9, cda: 0.33, tire: 'race' });
  drawBikes(l);
};
/** Versie en eigenschappen van deze computer. */
async function loadSystem() {
  try {
    const i = await api('/gf/api/system');
    $('#sysInfo').innerHTML = `Versie ${esc(i.version)} · ${i.cpu} cpu-kernen · GPU: ${esc(i.gpu || 'geen')}`;
    $('#autoBtn').hidden = i.autostart === null;
    $('#autoBtn').textContent = i.autostart
      ? 'Automatisch starten: aan (uitzetten)'
      : 'Automatisch starten bij inloggen';
    $('#autoBtn').onclick = async () => {
      await api(`/gf/api/system/autostart?on=${!i.autostart}`, { method: 'POST' });
      loadSystem();
    };
    $('#updBtn').hidden = !i.update;
    if (i.update) $('#updBtn').textContent = `Bijwerken naar versie ${i.update.version}`;
  } catch (e) {
    $('#sysInfo').textContent = e.message;
  }
}
$('#updBtn').onclick = async () => {
  try {
    await api('/gf/api/system/update', { method: 'POST' });
    $('#sysMsg').textContent = 'Bijgewerkt, herstarten…';
    setTimeout(() => location.reload(), 8000);
  } catch (e) {
    $('#sysMsg').textContent = e.message;
  }
};
/** Rekent de zonegrenzen om naar watt en hartslag terwijl je ze aanpast. */
function zonePreview() {
  const ftp = parseFloat($('[data-s="athlete.ftp"]').value) || 0,
    mhr = parseFloat($('[data-s="athlete.max_hr"]').value) || 0;
  const pz = $$('#pzIn input').map(i => parseFloat(i.value)),
    hz = $$('#hzIn input').map(i => parseFloat(i.value));
  let html = '<div>',
    lo = 0;
  pz.forEach((b, i) => {
    const hi = Math.round((ftp * b) / 100);
    html += `<span style="background:${ZC[i]}">Z${i + 1} ${lo}–${hi} W</span>`;
    lo = hi + 1;
  });
  html += `<span style="background:${ZC[6]}">Z7 >${lo - 1} W</span></div><div>`;
  lo = 0;
  hz.forEach((b, i) => {
    const hi = Math.round((mhr * b) / 100);
    html += `<span style="background:${ZC[i]}">Z${i + 1} ${lo}–${hi}</span>`;
    lo = hi + 1;
  });
  html += `<span style="background:${ZC[4]}">Z5 >${lo - 1} bpm</span></div>`;
  $('#zoneTable').innerHTML = html;
}
// waar de reserve aan te zien was: een hele rit, of een losse inspanning
const waar = u =>
  u.rit
    ? `je rit van ${new Date(u.rit).toLocaleDateString('nl-NL', { day: 'numeric', month: 'long' })}`
    : `je ${Math.round(u.seconden / 6) / 10} minuten op ${u.watt} W`;
// vult de velden alleen in; opslaan doe je zelf
$('#icuAtleet').onclick = async () => {
  const uit = $('#icuAtleetMsg');
  uit.textContent = 'Ophalen…';
  try {
    const a = await api('/gf/api/atleet/intervals'),
      deel = [],
      nu = v => parseFloat($(`[data-s="athlete.${v}"]`).value),
      gezien = a.w_kj;
    // Wat je liet zien is een ondergrens. Valt je beste test buiten de 90 dagen, dan is je reserve niet opeens kleiner. Is je
    // FTP anders, dan hoort er wel een andere reserve bij.
    const houd = gezien < nu('w_kj') && (a.ftp == null || a.ftp === nu('ftp'));
    if (houd) delete a.w_kj;
    for (const [veld, naam, maat] of [
      ['ftp', 'FTP', 'W'],
      ['w_kj', 'reserve', 'kJ'],
      ['max_hr', 'maximale hartslag', ''],
    ]) {
      if (a[veld] == null) continue;
      $(`[data-s="athlete.${veld}"]`).value = a[veld];
      deel.push(`${naam} ${a[veld]} ${maat}`.trim());
    }
    zonePreview();
    uit.textContent = deel.length
      ? `Ingevuld: ${deel.join(', ')}.${houd ? ` De reserve blijft ${nu('w_kj')} kJ: in de laatste 90 dagen liet je ${gezien} kJ zien, en dat is een ondergrens.` : a.uit ? ` De reserve komt uit ${waar(a.uit)}.` : ''} Nog opslaan.`
      : 'Niets gevonden bij je profiel.';
  } catch (e) {
    uit.textContent = e.message;
  }
};
$('#saveCfg').onclick = async () => {
  // Alleen opslaan wat echt is ingevuld: een leeg of ongeldig getal laat de oude waarde staan
  // (anders kan een half geladen scherm FTP of zones wissen).
  if (!CFG) return ($('#cfgMsg').textContent = 'Instellingen nog niet geladen');
  const local = {},
    shared = {},
    ok = v => v !== undefined && !(typeof v === 'number' && !Number.isFinite(v));
  $$('#settings [data-l]').forEach(el => ok(inputVal(el)) && (local[el.dataset.l] = inputVal(el)));
  local.render_here = local.auto_render = $('#buildHere').checked;
  $$('#settings [data-s]').forEach(el => ok(inputVal(el)) && setPath(shared, el.dataset.s, inputVal(el)));
  shared.athlete ??= {};
  const pz = $$('#pzIn input').map(i => parseFloat(i.value)),
    hz = $$('#hzIn input').map(i => parseFloat(i.value));
  if (pz.length === 6 && pz.every(Number.isFinite)) shared.athlete.power_zones = pz;
  if (hz.length === 4 && hz.every(Number.isFinite)) shared.athlete.hr_zones = hz;
  shared.bikes = readBikes();
  if (!shared.bikes.some(b => b.id === CFG.shared.bike_id) && shared.bikes[0]) shared.bike_id = shared.bikes[0].id;
  shared.world3d = { ion_token: $('#ionTok').value.trim() };
  try {
    // eerst lokaal (de bibliotheekmap kan veranderen), dan gedeeld in de (nieuwe) bibliotheek
    await api('/gf/api/config', { method: 'POST', body: JSON.stringify({ local }) });
    await api('/gf/api/config', { method: 'POST', body: JSON.stringify({ shared }) });
    await loadCfg();
    $('#cfgMsg').textContent = 'Opgeslagen ✓';
    setTimeout(() => ($('#cfgMsg').textContent = ''), 4000);
  } catch (e) {
    $('#cfgMsg').textContent = 'Fout: ' + e.message;
  }
};

// ================================================================= route maken
let map = null,
  wps = [],
  markers = [],
  routeCoords = null;
const emptyFC = () => ({ type: 'FeatureCollection', features: [] });
const line = coords => ({
  type: 'Feature',
  geometry: { type: 'LineString', coordinates: coords.map(c => [c[0], c[1]]) },
});
/** Laadt de kaartbibliotheek pas als iemand een kaart opent; dat scheelt bij het starten. */
function loadMaplibre() {
  if (window.maplibregl) return Promise.resolve();
  return (loadMaplibre.p ||= new Promise((ok, fail) => {
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = '/static3d/vendor/maplibre/maplibre-gl.css';
    document.head.append(css);
    const s = document.createElement('script');
    s.src = '/static3d/vendor/maplibre/maplibre-gl.js';
    s.onload = ok;
    s.onerror = () => {
      loadMaplibre.p = null;
      fail(new Error('Kaart kon niet laden'));
    };
    document.head.append(s);
  }));
}
/** Maakt de kaart om een route op te tekenen, één keer. */
async function initMap() {
  if (map) {
    map.resize();
    return;
  }
  try {
    await loadMaplibre();
  } catch (e) {
    $('#stats').textContent = e.message;
    return;
  }
  map = new maplibregl.Map({
    container: 'map',
    center: [6.56, 52.99],
    zoom: 11,
    style: {
      version: 8,
      sources: {
        osm: {
          type: 'raster',
          tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
          tileSize: 256,
          attribution: '© OpenStreetMap-bijdragers',
        },
      },
      layers: [
        {
          id: 'osm',
          type: 'raster',
          source: 'osm',
          paint: { 'raster-saturation': -0.5, 'raster-brightness-max': 0.8 },
        },
      ],
    },
  });
  map.addControl(new maplibregl.NavigationControl(), 'top-right');
  map.on('load', () => {
    map.addSource('cands', { type: 'geojson', data: emptyFC() });
    map.addLayer({
      id: 'cands',
      type: 'line',
      source: 'cands',
      paint: { 'line-color': ['get', 'color'], 'line-width': 4, 'line-opacity': 0.85 },
    });
    map.addSource('route', { type: 'geojson', data: emptyFC() });
    map.addLayer({ id: 'route', type: 'line', source: 'route', paint: { 'line-color': '#4aa3ff', 'line-width': 5 } });
  });
  map.on('click', e => {
    if (panelMode === 'gen') {
      genStart = [e.lngLat.lng, e.lngLat.lat];
      startMarker?.remove();
      startMarker = new maplibregl.Marker({ color: '#35c46a' }).setLngLat(genStart).addTo(map);
      $('#genOut').textContent = 'Startpunt gezet.';
      return;
    }
    if (panelMode !== 'draw') return;
    wps.push([e.lngLat.lng, e.lngLat.lat]);
    drawWps();
    recalc();
  });
}
/** Tekent de versleepbare punten van de route. Rechtsklik haalt een punt weg. */
function drawWps() {
  markers.forEach(m => m.remove());
  markers = [];
  wps.forEach((p, i) => {
    const el = document.createElement('div');
    el.style.cssText = `width:14px;height:14px;border-radius:50%;border:2px solid #fff;background:${i === 0 ? '#35c46a' : i === wps.length - 1 ? '#e0574f' : '#4aa3ff'}`;
    el.oncontextmenu = ev => {
      ev.preventDefault();
      wps.splice(i, 1);
      drawWps();
      recalc();
    };
    const m = new maplibregl.Marker({ element: el, draggable: true }).setLngLat(p).addTo(map);
    m.on('dragend', () => {
      const l = m.getLngLat();
      wps[i] = [l.lng, l.lat];
      recalc();
    });
    markers.push(m);
  });
}
function unsaved() {
  $('#saveRow').hidden = false;
  $('#savedOut').innerHTML = '';
}
let recalcToken = 0;
/** Laat de route opnieuw berekenen na een verandering. Een antwoord dat te laat komt, wordt genegeerd. */
async function recalc() {
  const t = ++recalcToken;
  unsaved();
  if (wps.length < 2) {
    routeCoords = null;
    map.getSource('route')?.setData(emptyFC());
    $('#stats').textContent = 'Nog geen route';
    return;
  }
  const pts = $('#loop').checked ? [...wps, wps[0]] : wps;
  $('#stats').textContent = 'Route berekenen…';
  try {
    const r = await api('/gf/api/brouter', {
      method: 'POST',
      body: JSON.stringify({ points: pts, profile: $('#profile').value }),
    });
    if (t !== recalcToken) return;
    routeCoords = r.coords;
    map.getSource('route').setData(line(r.coords));
    $('#stats').textContent = `${km(r.length)} km · ${r.climb} hm klimmen`;
  } catch (e) {
    $('#stats').textContent = 'Fout: ' + e.message;
  }
}
let panelMode = 'draw',
  genStart = null,
  startMarker = null;
const CAND_COL = ['#f2c418', '#ff6b5e', '#b67cff'];
$$('#make .pt').forEach(
  b =>
    (b.onclick = () => {
      panelMode = b.dataset.p;
      $$('#make .pt').forEach(x => x.classList.toggle('on', x === b));
      $$('#make .pp').forEach(x => (x.hidden = x.id !== 'pp-' + panelMode));
      if (panelMode === 'climb' && !$('#climbList').innerHTML) loadClimbs();
    })
);
function fit(coords) {
  map.fitBounds(
    coords.reduce(
      (bb, c) => bb.extend([c[0], c[1]]),
      new maplibregl.LngLatBounds(coords[0].slice(0, 2), coords[0].slice(0, 2))
    ),
    { padding: 60 }
  );
}
function setRoute(coords, name, info = '') {
  wps = [];
  drawWps();
  unsaved();
  routeCoords = coords;
  map.getSource('route').setData(line(coords));
  fit(coords);
  $('#rname').value = name;
  $('#stats').innerHTML = info;
}
$('#genGo').onclick = async () => {
  if (!map) return;
  const c = genStart || [map.getCenter().lng, map.getCenter().lat];
  const out = $('#genOut');
  out.textContent = 'Zoeken in 8 richtingen… (± een halve minuut)';
  try {
    const r = await api('/gf/api/generate', {
      method: 'POST',
      body: JSON.stringify({ lon: c[0], lat: c[1], km: +$('#genKm').value, profile: $('#profile').value }),
    });
    map.getSource('cands').setData({
      type: 'FeatureCollection',
      features: r.candidates.map((k, i) => ({ ...line(k.coords), properties: { color: CAND_COL[i] } })),
    });
    out.innerHTML = r.candidates
      .map(
        (
          k,
          i
        ) => `<div class="cand"><i style="background:${CAND_COL[i]}"></i><span>${km(k.length)} km · ${k.climb} hm${k.overlap > 10 ? ` · ${k.overlap}% dubbel` : ''}</span>
      <button class="b" data-i="${i}">Kies</button></div>`
      )
      .join('');
    out.querySelectorAll('button').forEach(
      b =>
        (b.onclick = () => {
          const k = r.candidates[+b.dataset.i];
          map.getSource('cands').setData(emptyFC());
          setRoute(
            k.coords,
            `Rondje ${Math.round(k.length / 1000)} km (${['N', 'NO', 'O', 'ZO', 'Z', 'ZW', 'W', 'NW'][Math.round(k.direction / 45) % 8]})`,
            `${km(k.length)} km · ${k.climb} hm`
          );
        })
    );
  } catch (e) {
    out.textContent = 'Fout: ' + e.message;
  }
};
/** Lijst met bekende klimmen om als route te openen. */
async function loadClimbs() {
  const list = await api('/gf/api/climbs');
  $('#climbList').innerHTML = list
    .map(c => `<button data-id="${c.id}"><b>${esc(c.name)}</b> <span class="mut">${esc(c.region)}</span></button>`)
    .join('');
  $('#climbList')
    .querySelectorAll('button')
    .forEach(
      b =>
        (b.onclick = async () => {
          $('#climbOut').textContent = 'Opzoeken in OpenStreetMap…';
          try {
            const r = await api(`/gf/api/climbs/${b.dataset.id}?profile=${$('#profile').value}`, { method: 'POST' });
            setRoute(r.coords, r.name, `${km(r.length)} km · ${r.climb} hm · gem. ${r.grade}%`);
            $('#climbOut').textContent = '';
          } catch (e) {
            $('#climbOut').textContent = 'Fout: ' + e.message;
          }
        })
    );
}
$('#segGo').onclick = async () => {
  $('#segOut').textContent = 'Ophalen…';
  try {
    const r = await api('/gf/api/strava/segment', {
      method: 'POST',
      body: JSON.stringify({ segment: $('#segUrl').value }),
    });
    setRoute(r.coords, r.name, `${km(r.length)} km`);
    $('#segOut').textContent = '';
  } catch (e) {
    $('#segOut').textContent = 'Fout: ' + e.message;
  }
};
$('#undo').onclick = () => {
  wps.pop();
  drawWps();
  recalc();
};
$('#clear').onclick = () => {
  wps = [];
  drawWps();
  recalc();
};
$('#profile').onchange = recalc;
$('#loop').onchange = recalc;
// GPX importeren = meteen opslaan (de route staat daarna in de lijst); geen tweede keer opslaan nodig.
$('#gpxfile').onchange = async e => {
  const f = e.target.files[0];
  if (!f) return;
  const fd = new FormData();
  fd.append('file', f);
  $('#stats').textContent = 'GPX inlezen…';
  try {
    const j = await api('/gf/api/routes/import', { method: 'POST', headers: {}, body: fd });
    await showSaved(j.slug);
  } catch (err) {
    $('#stats').textContent = 'Import mislukt: ' + err.message;
  } finally {
    e.target.value = '';
  }
};
$('#save').onclick = async () => {
  if (!routeCoords) {
    $('#stats').textContent = 'Klik eerst minstens twee punten op de kaart, of importeer een GPX.';
    return;
  }
  const name = $('#rname').value.trim() || 'Route ' + new Date().toLocaleDateString('nl-NL');
  try {
    const j = await api('/gf/api/routes', { method: 'POST', body: JSON.stringify({ name, coords: routeCoords }) });
    await showSaved(j.slug);
  } catch (e) {
    $('#stats').textContent = 'Opslaan mislukt: ' + e.message;
  }
};
/** Laat een bewaarde route op de kaart zien. */
async function showSaved(slug) {
  const d = await api(`/gf/api/routes/${slug}`);
  const coords = d.profile.lon.map((lo, i) => [lo, d.profile.lat[i]]);
  wps = [];
  drawWps();
  routeCoords = coords;
  if (map) {
    map.getSource('route')?.setData(line(coords));
    fit(coords);
  }
  $('#rname').value = d.name || slug;
  $('#stats').textContent = `${km(d.length || 0)} km${d.climb != null ? ` · ${d.climb} hm klimmen` : ''}`;
  $('#saveRow').hidden = true;
  $('#savedOut').innerHTML =
    `<b>Opgeslagen als ${esc(d.name || slug)}.</b><div class="row"><button class="b p" id="buildBtn">3D-wereld bouwen</button><button class="b" id="newBtn">Nieuwe route</button></div>`;
  $('#buildBtn').onclick = async () => {
    try {
      await api(`/api3d/worlds/${slug}/build`, { method: 'POST' });
      showTab('lib');
    } catch (e) {
      $('#savedOut').append(' Fout: ' + e.message);
    }
  };
  $('#newBtn').onclick = () => {
    wps = [];
    drawWps();
    recalc();
    $('#rname').value = '';
  };
}
export { showSaved };

// ================================================================= ritten
function lapTable(laps) {
  if (!laps || laps.length < 2) return '';
  const best = Math.max(...laps.map(l => l.avg_power));
  return (
    `<table class="laps"><tr><th>Ronde</th><th>Tijd</th><th>km</th><th>km/u</th><th>Gem W</th><th>NP</th><th>Max W</th><th>♥</th><th>hm</th></tr>` +
    laps
      .map(
        l => `<tr${l.avg_power === best ? ' class="best"' : ''}><td>${l.n}</td><td>${fmtMin(l.seconds)}</td>
      <td>${km2(l.distance)}</td><td>${l.avg_kmh}</td><td><b>${l.avg_power}</b></td><td>${l.np}</td><td>${l.max_power}</td><td>${l.avg_hr ?? '–'}</td><td>${l.ascent}</td></tr>`
      )
      .join('') +
    '</table>'
  );
}
/** Zet een rit op Strava of intervals.icu en laat het resultaat zien. */
async function upload(kind, id, el) {
  const nm = kind === 'strava' ? 'Strava' : 'intervals.icu';
  el.textContent = `Uploaden naar ${nm}…`;
  try {
    const r = await api(`/gf/api/rides/${id}/${kind === 'strava' ? 'strava' : 'intervals'}`, { method: 'POST' });
    el.innerHTML = r.url
      ? `Op ${nm}: <a href="${esc(r.url)}" target="_blank" rel="noopener">bekijk rit</a>`
      : `Geüpload; ${nm} verwerkt het nog.`;
  } catch (e) {
    el.textContent = nm + ': ' + e.message;
  }
}
/** Lijst met gereden ritten. */
async function loadRides() {
  const el = $('#rideList');
  let list;
  try {
    list = await api('/gf/api/rides');
  } catch (e) {
    el.innerHTML = `<div class="card">${esc(e.message)}</div>`;
    return;
  }
  if (!list.length) {
    el.innerHTML = '<div class="card">Nog geen ritten opgeslagen.</div>';
    return;
  }
  const f = (x, n = 0) => (x == null ? '–' : (+x).toFixed(n));
  el.innerHTML = list
    .map(
      r => `
    <div class="card" data-id="${esc(r.id)}">
      <h3>${esc(r.name)}</h3>
      <div class="mut">${new Date(r.date * 1000).toLocaleString('nl-NL')}${r.wind ? ` · wind ${f(r.wind.speed_10m * 3.6)} km/u` : ''}</div>
      <div class="stats"><div><b>${km2(r.distance)}</b>km</div><div><b>${fmtMin(r.seconds)}</b>rijtijd</div><div><b>${f(r.avg_power)}</b>gem. W</div>
        <div><b>${f(r.np)}</b>NP</div><div><b>${f(r.tss)}</b>TSS</div><div><b>${f(r.avg_hr)}</b>gem. ♥</div><div><b>${f(r.ascent)}</b>hm</div></div>
      ${lapTable(r.laps)}
      <div class="thumbs">${(r.shots || []).map(s => `<a href="/gf/api/rides/${r.id}/shots/${s}" target="_blank" download><img alt="" src="/gf/api/rides/${r.id}/shots/${s}" loading="lazy"></a>`).join('')}</div>
      <div class="row"><a class="b" href="/gf/api/rides/${r.id}/fit">FIT downloaden</a>
        ${r.strava?.url ? `<a class="b" href="${esc(r.strava.url)}" target="_blank" rel="noopener">Bekijk op Strava</a>` : '<button class="b p" data-a="strava">Naar Strava</button>'}
        ${r.intervals?.url ? `<a class="b" href="${esc(r.intervals.url)}" target="_blank" rel="noopener">Bekijk op intervals.icu</a>` : '<button class="b" data-a="icu">Naar intervals.icu</button>'}
        <button class="b" data-a="del">Verwijderen</button><span class="mut msg"></span></div>
    </div>`
    )
    .join('');
  el.querySelectorAll('button[data-a]').forEach(
    b =>
      (b.onclick = async () => {
        const card = b.closest('.card'),
          id = card.dataset.id;
        if (b.dataset.a === 'strava') upload('strava', id, card.querySelector('.msg'));
        if (b.dataset.a === 'icu') upload('icu', id, card.querySelector('.msg'));
        if (b.dataset.a === 'del' && confirm('Rit verwijderen?')) {
          await api(`/gf/api/rides/${id}`, { method: 'DELETE' });
          loadRides();
        }
      })
  );
}

// beginnen op het tabblad uit het adres (#lib, #train, #make, #rides, #settings)
const start = location.hash.slice(1);
if (TABS.includes(start) && start !== 'start') showTab(start);
