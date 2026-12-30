// Tabblad Trainen: kies een workout, zie welke gebieden erbij passen en laat er een rit in ontwerpen. Elk interval ligt op
// een klim. Het rekenwerk doet de server (app3d/trainen.py, app/training.py); hier staan alleen de kaart en het scherm.
import { EUROPA, KADERS, LAND, plek } from './klimkaart.js';
import * as Ritkaart from './ritkaart.js';
const $ = s => document.querySelector(s);
const nl = (x, n = 0) => (+x || 0).toLocaleString('nl-NL', { minimumFractionDigits: n, maximumFractionDigits: n });
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
/** Hoe rond is deze rit? Deel van de weg waar je maar één keer komt, en hoe vaak je omkeert (app/wegennet.py). */
const rondje = r =>
  r.nieuw == null
    ? ''
    : `${r.open < 60 ? 'Je eindigt waar je begon' : 'Begin en eind liggen uit elkaar'}, en op ${nl(r.nieuw)}% van de weg kom je maar één keer${
        r.keren ? ` (${r.keren === 1 ? 'één keer' : `${r.keren} keer`} omkeren)` : ''
      }.`;
const mmss = s => {
  s = Math.round(s);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};
// zelfde vier groepen en kleuren als de Klimkaart, iets lichter voor de donkere achtergrond
export const SOORT = {
  kort: ['#ee7147', 'tot 2 minuten'],
  maximaal: ['#35b594', '2 tot 5 minuten'],
  omslag: ['#7d9dff', '5 tot 15 minuten'],
  lang: ['#c08bdc', '15 minuten en langer'],
};
const KRACHT = { maximaal: SOORT.maximaal[0], omslag: SOORT.omslag[0], tempo: SOORT.lang[0] };

let doe, // { api, toast, fiets(slug) }
  gebieden = [],
  advies = null, // { workout, gebieden } bij de gekozen workout
  keuze = null, // id van het gekozen gebied
  voorstel = null, // { gebied, ref, sleutel, ritten, nr, zaad }
  bezig = false,
  uitleg = new Map(), // training -> één zin over waar hij goed voor is
  wijs = null, // muis op het profiel (0 tot 1)
  poll = null;
const lees = k => {
  try {
    return localStorage.getItem(k);
  } catch {
    return null;
  }
};
const schrijf = (k, v) => {
  try {
    localStorage.setItem(k, v);
  } catch {}
};
const ref = () => {
  const [source, ...id] = ($('#tWorkout').value || '').split('|');
  return source ? { source, id: id.join('|') } : null;
};
const gebied = id => gebieden.find(g => g.id === id);
const raad = id => advies?.gebieden.find(g => g.id === id);

/** Koppelt de knoppen van het tabblad Training. `functies` = wat app3d.js uitleent. */
export function begin(functies) {
  doe = functies;
  $('#tWorkout').onchange = () => {
    schrijf('gf3d.training', $('#tWorkout').value);
    voorstel = null;
    vraagAdvies();
  };
  $('#tNieuw').onclick = () => $('#tBestand').click();
  $('#tWegTr').onclick = trainingWeg;
  $('#tTerugTr').onclick = async () => {
    await doe.api('/gf/api/workouts/standaard', { method: 'POST' }).catch(e => doe.toast(e.message));
    await workouts();
  };
  for (const b of $('#tSoort').querySelectorAll('button')) b.onclick = () => toonLijst(b.dataset.lijst);
  $('#tBestand').onchange = toevoegen;
  $('#tAlles').onclick = nachtKnop;
  $('#tNacht').addEventListener('close', nachtKeuze);
  $('#tHermeet').onclick = () =>
    inKaart({
      ids: gebieden.filter(g => g.krom && !bezet(g)).map(g => g.id),
      opnieuw: true,
    });
  $('#tForm').onsubmit = eigen;
  new ResizeObserver(() => {
    staaf();
    profiel();
  }).observe($('#train'));
  tekenKaart();
}

export async function laad() {
  await Promise.all([workouts(), haalGebieden(), bewaarde(), haalNacht()]);
  await vraagAdvies();
}
/** Links: een nieuwe rit maken, of een bewaarde rit pakken. */
function toonLijst(welke) {
  for (const b of $('#tSoort').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.lijst === welke);
  $('#tNieuweRit').hidden = welke !== 'nieuw';
  $('#tBewaard').hidden = welke !== 'bewaard';
  if (welke === 'bewaard') bewaarde().catch(e => doe.toast(e.message));
  else staaf();
}
/** Lijst met bewaarde trainingsritten. */
async function bewaarde() {
  const rij = (await doe.api('/api3d/worlds')).filter(r => r.rit && !r.ronde);
  $('#tSoort [data-lijst="bewaard"]').textContent = rij.length ? `Bewaarde ritten (${rij.length})` : 'Bewaarde ritten';
  $('#tBewaard').innerHTML = rij.length
    ? rij
        .map(r => {
          const w = r.world || {},
            s = r.ready
              ? ''
              : w.state === 'queued'
                ? 'Wacht op de pc'
                : w.state === 'building'
                  ? `Gebied bouwt: ${w.stage || 'bezig'}, ${w.pct ?? 0}%`
                  : w.state === 'error'
                    ? 'Bouwen is mislukt: ' + w.error
                    : 'Het gebied is nog niet gebouwd';
          return `<div class="rit" data-slug="${esc(r.slug)}"><b>${esc(r.name)}</b><span>${nl((r.length || 0) / 1000, 1)} km, ${nl(r.climb)} m klimmen</span>${s ? `<span class="w">${esc(s)}</span>` : ''}
            <div class="rij">${r.ready ? '<button class="b p" data-doe="fiets" type="button">Fietsen</button>' : ['queued', 'building'].includes(w.state) ? '' : '<button class="b" data-doe="bouw" type="button">Gebied bouwen</button>'}
            <button class="stil" data-doe="weg" type="button">Verwijderen</button></div></div>`;
        })
        .join('')
    : '<p>Je hebt nog geen ritten bewaard. Kies bij <i>Nieuwe rit maken</i> een training en een gebied.</p>';
  for (const b of $('#tBewaard').querySelectorAll('[data-doe]'))
    b.onclick = async () => {
      const r = rij.find(q => q.slug === b.closest('.rit').dataset.slug);
      if (b.dataset.doe === 'fiets') return fiets(r.slug, r.name);
      if (b.dataset.doe === 'weg' && !confirm(`${r.name} verwijderen? De training zelf en het gebied blijven staan.`))
        return;
      const [url, method] =
        b.dataset.doe === 'weg' ? [`/gf/api/routes/${r.slug}`, 'DELETE'] : [`/api3d/worlds/${r.slug}/build`, 'POST'];
      await doe.api(url, { method }).catch(e => doe.toast(e.message));
      await bewaarde();
    };
}
function fiets(slug, naam) {
  schrijf('gf3d.laatsteRit', slug);
  doe.fiets(slug, naam);
}
/** De gekozen training wissen: een eigen bestand, of een standaardtraining (die is terug te zetten). */
async function trainingWeg() {
  const r = ref(),
    naam = $('#tWorkout').selectedOptions[0]?.textContent;
  if (!r) return;
  const vraag =
    r.source === 'file'
      ? `${naam} verwijderen? Het bestand gaat uit je bibliotheek. Bewaarde ritten blijven werken.`
      : `${naam} uit de lijst halen? Met "Verwijderde terugzetten" krijg je hem terug.`;
  if (!confirm(vraag)) return;
  try {
    await doe.api(`/gf/api/workouts/${r.source}/${encodeURIComponent(r.id)}`, { method: 'DELETE' });
  } catch (e) {
    return doe.toast(e.message);
  }
  schrijf('gf3d.training', '');
  $('#tWorkout').value = '';
  voorstel = null;
  await workouts();
  await vraagAdvies();
}
/** Vult de keuzelijst met trainingen, in groepen. */
async function workouts() {
  const { workouts: rij, error, standaard_weg: weg } = await doe.api('/gf/api/workouts');
  const oud = $('#tWorkout').value || lees('gf3d.training') || '';
  uitleg = new Map(rij.map(w => [`${w.source}|${w.id}`, w.uitleg || '']));
  const groepen = new Map();
  for (const w of rij.filter(w => !w.error)) {
    const g = w.source === 'icu' ? 'Gepland in intervals.icu' : w.source === 'file' ? 'Mijn trainingen' : w.soort;
    groepen.set(g, [...(groepen.get(g) || []), w]);
  }
  $('#tWorkout').innerHTML =
    '<option value="">Kies een training</option>' +
    [...groepen]
      .map(
        ([g, ws]) =>
          `<optgroup label="${esc(g)}">${ws
            .map(
              w =>
                `<option value="${esc(w.source + '|' + w.id)}">${w.source === 'icu' ? esc(w.date || '') + ' ' : ''}${esc(w.name)}</option>`
            )
            .join('')}</optgroup>`
      )
      .join('');
  $('#tWorkout').value = oud;
  if ($('#tWorkout').selectedIndex < 0) $('#tWorkout').value = '';
  $('#tTerugTr').hidden = !weg;
  if (error) doe.toast(error);
}
/** Wordt er aan dit gebied gewerkt? Ook als de vorige wereld ondertussen gewoon te rijden is (g.bouwt). */
const bezet = g => ['bezig', 'bouwt'].includes(g.stand) || !!g.bouwt;
/** Haalt de gebieden met hun stand op, en vraagt het opnieuw zolang er een bezig is. */
async function haalGebieden() {
  clearTimeout(poll);
  const oud = gebied(keuze)?.stand;
  const j = await doe.api('/api3d/trainen/gebieden');
  gebieden = j.gebieden;
  $('#tFtp').textContent =
    `Berekend met een FTP van ${j.ftp} W en ${nl(j.gewicht, j.gewicht % 1 ? 1 : 0)} kg. Aanpassen kan bij Instellingen.`;
  const krom = gebieden.filter(g => g.krom && !bezet(g)).length;
  $('#tHermeet').hidden = !krom;
  $('#tHermeet').textContent = krom === 1 ? 'Eén gebied opnieuw meten' : `${krom} gebieden opnieuw meten`;
  if (gebieden.some(bezet))
    poll = setTimeout(async () => {
      if (!$('#train').classList.contains('on')) return;
      const klaar = gebieden.filter(g => g.gemeten).length;
      await haalGebieden().catch(() => {});
      if (performance.now() - nachtKeek > 9000) haalNacht();
      if (gebieden.filter(g => g.gemeten).length !== klaar) await vraagAdvies();
      else teken();
    }, 2500);
  if (oud && oud !== gebied(keuze)?.stand) teken();
}
// ------------------------------------------------------------------ alles in één keer (app3d/nacht.py)
let nacht = null,
  nachtPoll = null,
  nachtKeek = 0;
const uren = u => (u < 1.5 ? `${Math.max(10, Math.round((u * 60) / 10) * 10)} minuten` : `${nl(Math.round(u))} uur`);
/** Haalt op hoe ver *Alle gebieden bouwen* is. */
async function haalNacht() {
  clearTimeout(nachtPoll);
  nachtKeek = performance.now();
  try {
    nacht = await doe.api('/api3d/nacht');
  } catch {
    return;
  }
  const n = nacht,
    regel = $('#tNachtStand');
  $('#tAlles').textContent = n.aan ? 'Stoppen met bouwen' : 'Alle gebieden bouwen';
  regel.hidden = !n.aan && !n.melding;
  regel.textContent = !n.aan
    ? n.melding
    : `${n.klaar} van de ${n.totaal} klaar. ` +
      (n.nu.length
        ? `Nu ${n.nu.map(q => q.naam + (q.pct ? ` (${Math.round(q.pct)}%)` : '')).join(', ')}. `
        : n.slaapt
          ? 'Gaat om 23.00 uur verder. '
          : '') +
      `Nog ongeveer ${uren(n.uren[n.wijze] || 0)}.` +
      (n.mislukt.length ? ` Lukte niet: ${n.mislukt.join(', ')}.` : '');
  if (n.aan)
    nachtPoll = setTimeout(() => {
      if ($('#train').classList.contains('on')) haalNacht();
    }, 15000);
}
/** Welke werelden er al staan maar opnieuw moeten, en wat dat oplevert (app3d/wijzigingen.py). */
const bij = n =>
  n.bijwerken
    ? ` ${n.bijwerken === 1 ? 'Eén wereld staat er al, maar is' : `${n.bijwerken} werelden staan er al, maar zijn`} verouderd. Nieuw is: ${n.waarom.join(', ')}. Ondertussen kun je er gewoon in fietsen.`
    : '';
/** Opent het venster *Alle gebieden bouwen*, of zet het uit als het al loopt. */
async function nachtKnop() {
  if (nacht?.aan) {
    await doe.api('/api3d/nacht', { method: 'POST', body: '{"aan": false}' }).catch(e => doe.toast(e.message));
    return haalNacht();
  }
  await haalNacht();
  const n = nacht;
  $('#tNachtUitleg').textContent = n
    ? `Dit staat los van de training die je gekozen hebt: elk gebied wordt helemaal gebouwd, met al zijn wegen en klimmen. Kies je later een training, dan maakt de app er een route in en kun je meteen fietsen. Alle ${n.totaal} gebieden, rondes en eigen routes komen aan de beurt, een paar tegelijk als de pc dat aankan. ${n.klaar ? `Wat klaar en nog goed is, slaat hij over: nu ${n.klaar}.` : ''}${bij(n)} Alles bij elkaar duurt het nog ongeveer ${uren(n.uren.door)}, of ${uren(n.uren.kaart)} als je alleen de kaarten maakt.${n.bouwt_hier ? '' : ' De pc doet het werk, zodra Garagefiets daar aan staat.'}`
    : '';
  $('#tNacht').returnValue = '';
  $('#tNacht').showModal();
}
async function nachtKeuze() {
  if ($('#tNacht').returnValue !== 'start') return;
  const wijze = $('#tNacht [name="wijze"]:checked').value;
  await doe
    .api('/api3d/nacht', { method: 'POST', body: JSON.stringify({ aan: true, wijze }) })
    .catch(e => doe.toast(e.message));
  await haalNacht();
  setTimeout(() => haalGebieden().catch(() => {}), 12000);
}
/** Voegt een eigen workoutbestand toe en kiest het. */
async function toevoegen(e) {
  const file = e.target.files[0];
  if (!file) return;
  const data = new FormData();
  data.append('file', file);
  try {
    const w = await doe.api('/gf/api/workouts/upload', { method: 'POST', headers: {}, body: data });
    schrijf('gf3d.training', `${w.source}|${w.id}`);
    $('#tWorkout').value = '';
    voorstel = null;
    await workouts();
    $('#tWorkout').value = `${w.source}|${w.id}`;
    await vraagAdvies();
  } catch (err) {
    doe.toast(err.message);
  } finally {
    e.target.value = '';
  }
}
/**
 * Vraagt welke gebieden bij de gekozen training passen. Kies je intussen iets anders, dan telt het antwoord niet
 * meer.
 */
async function vraagAdvies() {
  const r = ref();
  if (!r) advies = null;
  else {
    $('#tSamen').textContent = 'Training lezen…';
    try {
      const a = await doe.api('/api3d/trainen/advies', { method: 'POST', body: JSON.stringify({ ref: r }) });
      if (JSON.stringify(ref()) !== JSON.stringify(r)) return;
      advies = a;
    } catch (e) {
      advies = null;
      $('#tSamen').textContent = e.message;
      staaf();
      teken();
      return;
    }
  }
  const w = advies?.workout,
    zin = uitleg.get($('#tWorkout').value);
  $('#tWegTr').hidden = !r || r.source === 'icu';
  $('#tSamen').textContent = w
    ? `${zin ? zin + ' ' : ''}${w.samenvatting}. ${Math.round(w.duur / 60)} minuten, ${nl(w.kj)} kJ.`
    : 'Kies hierboven een training. Dan zie je welke gebieden erbij passen, en maakt de app er een route bij.';
  staaf();
  teken();
}
async function inKaart(body) {
  await doe
    .api('/api3d/trainen/kaart', { method: 'POST', body: JSON.stringify(body) })
    .catch(e => doe.toast(e.message));
  await haalGebieden();
  teken();
}
/** Zoekt een plaats op en maakt er een eigen gebied van. */
async function eigen(e) {
  e.preventDefault();
  const knop = e.target.querySelector('button');
  knop.disabled = true;
  try {
    const g = await doe.api('/api3d/trainen/gebieden', {
      method: 'POST',
      body: JSON.stringify({ zoek: $('#tZoek').value, soort: $('#tMaat').value }),
    });
    $('#tZoek').value = '';
    $('#tEigen').open = false;
    await haalGebieden();
    await vraagAdvies();
    kies(g.id);
  } catch (err) {
    doe.toast(err.message);
  } finally {
    knop.disabled = false;
  }
}

// ------------------------------------------------------------------ links: workout en gebieden
function staaf() {
  const c = $('#tStaaf'),
    w = advies?.workout;
  c.hidden = !w;
  if (!w) return;
  const [x, W, H] = doek(c);
  if (!W) return;
  const max = Math.max(1.25, ...w.stappen.flatMap(s => [s[1], s[2]]));
  let t = 0;
  const X = s => (W * s) / w.duur,
    Y = p => H - (H - 4) * (p / max);
  for (const [duur, a, b, vrij] of w.stappen) {
    const p = (a + b) / 2;
    x.fillStyle = vrij
      ? '#6b5a78'
      : p >= 1.06
        ? KRACHT.maximaal
        : p >= 0.9
          ? KRACHT.omslag
          : p >= 0.76
            ? KRACHT.tempo
            : '#6b5a78';
    x.beginPath();
    x.moveTo(X(t), H);
    x.lineTo(X(t), Y(vrij ? 0.5 : a));
    x.lineTo(X(t + duur) - (duur > 20 ? 1.5 : 0.5), Y(vrij ? 0.5 : b));
    x.lineTo(X(t + duur) - (duur > 20 ? 1.5 : 0.5), H);
    x.fill();
    t += duur;
  }
}
/** De stand van een gebied in gewone woorden. */
const STAND = g =>
  g.stand === 'bezig'
    ? g.bezig
    : g.stand === 'bouwt'
      ? `Wereld bouwt: ${g.bezig}${g.pct ? `, ${Math.round(g.pct)}%` : ''}`
      : g.stand === 'fout'
        ? 'Ging niet goed'
        : g.stand === 'klaar'
          ? 'Klaar om te fietsen'
          : g.stand === 'kaart'
            ? 'In kaart, wereld nog niet gebouwd'
            : '';
function volgorde() {
  if (advies) return advies.gebieden.map(a => gebied(a.id)).filter(Boolean);
  const v = Object.keys(SOORT);
  return [...gebieden].sort((a, b) => v.indexOf(a.soort) - v.indexOf(b.soort));
}
/** Tekent de lijst met gebieden. */
function teken() {
  $('#tKop').textContent = advies ? 'Gebieden, best passend eerst' : 'Gebieden';
  let vorige = null;
  $('#tLijst').innerHTML = volgorde()
    .map(g => {
      const a = raad(g.id),
        klim = a
          ? a.passend
              .slice(0, 3)
              .map(k => `${esc(k.naam)} ${mmss(k.tijd)}`)
              .join(', ')
          : '';
      const tijden = g.klimmen.map(k => k.tijd);
      const sub = a
        ? klim || esc(a.reden)
        : tijden.length
          ? `${tijden.length} ${tijden.length === 1 ? 'klim' : 'klimmen'}, ${mmss(Math.min(...tijden))} tot ${mmss(Math.max(...tijden))} op ${g.watt} W`
          : '';
      const kop = !advies && g.soort !== vorige ? `<h3>Blokken ${SOORT[g.soort][1]}</h3>` : '';
      vorige = g.soort;
      return `${kop}<button data-id="${esc(g.id)}" style="--k:${SOORT[g.soort][0]}${g.beeld ? `;--b:url('${esc(g.beeld)}')` : ''}" aria-current="${g.id === keuze}"${a && a.score < 60 ? ' class="flets"' : ''}>
        <span class="n">${esc(g.naam)}<small>${esc(g.streek)}, ${g.gemeten ? '' : 'ongeveer '}${nl(g.km)} km weg</small></span><span class="o">${a ? a.oordeel : ''}</span>
        <span class="s">${sub}</span>${STAND(g) ? `<span class="w">${esc(STAND(g))}</span>` : ''}</button>`;
    })
    .join('');
  for (const b of $('#tLijst').querySelectorAll('button')) b.onclick = () => kies(b.dataset.id);
  spelden();
  paneel();
}

// ------------------------------------------------------------------ rechts: kaart
const STEDEN = {
  dichtbij: [
    ['Haren', 53.172, 6.606],
    ['Utrecht', 52.091, 5.122],
    ['Eindhoven', 51.44, 5.478],
    ['Brussel', 50.847, 4.352],
    ['Bremen', 53.079, 8.801],
    ['Hannover', 52.374, 9.738],
    ['Dortmund', 51.514, 7.465],
    ['Köln', 50.937, 6.96],
    ['Leeuwarden', 53.201, 5.8],
    ['Frankfurt', 50.11, 8.682],
  ],
  europa: [
    ['Haren', 53.172, 6.606],
    ['Parijs', 48.857, 2.351],
    ['Londen', 51.507, -0.128],
    ['Berlijn', 52.52, 13.405],
    ['Madrid', 40.417, -3.703],
    ['Barcelona', 41.385, 2.173],
    ['Rome', 41.902, 12.496],
    ['München', 48.137, 11.575],
    ['Wenen', 48.208, 16.373],
    ['Lyon', 45.764, 4.836],
    ['Bordeaux', 44.838, -0.579],
  ],
};
let kaartdeel = 'dichtbij';
try {
  kaartdeel = localStorage.getItem('gf3d.kaartdeel') === 'europa' ? 'europa' : 'dichtbij';
} catch {}
const maatstaf = () => KADERS[kaartdeel][3] / 744; // letters en spelden blijven op het scherm even groot
function tekenKaart() {
  const k = maatstaf(),
    kader = KADERS[kaartdeel];
  $('#tKaart').innerHTML =
    `<svg viewBox="${kader.join(' ')}" preserveAspectRatio="xMidYMid meet" role="group" aria-label="Kaart met trainingsgebieden">
    <g class="land">${(kaartdeel === 'europa' ? EUROPA : LAND)
      .map(([k, d]) => `<path class="${k}" fill-rule="evenodd" d="${d}"/>`)
      .join('')}</g>
    <g class="steden">${STEDEN[kaartdeel]
      .map(([n, a, o]) => {
        const [x, y] = plek(a, o);
        return `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${k.toFixed(3)})"><circle r="1.8"/><text x="5" y="3.4">${n}</text></g>`;
      })
      .join('')}</g><g id="tSpelden"></g></svg>
    <div id="tDeel" role="group" aria-label="Kaartuitsnede">${[
      ['dichtbij', 'Dichtbij'],
      ['europa', 'Heel Europa'],
    ]
      .map(([w, t]) => `<button type="button" data-deel="${w}" aria-pressed="${w === kaartdeel}">${t}</button>`)
      .join('')}</div>
    <ul id="tLegenda">${Object.values(SOORT)
      .map(([k, t]) => `<li style="--k:${k}">${t}</li>`)
      .join('')}</ul>`;
  for (const b of $('#tDeel').querySelectorAll('button'))
    b.onclick = () => {
      kaartdeel = b.dataset.deel;
      schrijf('gf3d.kaartdeel', kaartdeel);
      tekenKaart();
      spelden();
    };
}
/** Zet de gebieden op de kaart, met namen die elkaar niet overlappen. */
function spelden() {
  const k = maatstaf(),
    [x0, y0, B, H] = KADERS[kaartdeel],
    rand = 14 * k,
    bezet = [];
  const top = new Set(advies ? advies.gebieden.slice(0, 4).map(a => a.id) : []);
  // de gekozen en de best passende eerst: die krijgen als eerste plek voor hun naam
  const rij = [...gebieden].sort((a, b) => (b.id === keuze) - (a.id === keuze) || top.has(b.id) - top.has(a.id));
  const delen = [];
  for (const g of rij) {
    let [x, y] = plek(g.lat, g.lon);
    const buiten = x < x0 + rand || x > x0 + B - rand || y < y0 + rand || y > y0 + H - rand;
    if (buiten && kaartdeel === 'dichtbij') continue; // staat op de kaart van heel Europa
    const verder = buiten ? ' (Canarische Eilanden)' : '';
    x = Math.max(x0 + rand, Math.min(x0 + B - rand, x));
    y = Math.max(y0 + rand, Math.min(y0 + H - rand, y));
    const a = raad(g.id),
      r = !a ? 8 : a.score >= 88 ? 11 : a.score >= 76 ? 9 : 6,
      flets = a && a.score < 60,
      naam = g.naam + verder,
      b = naam.length * 6.6,
      u = x / k,
      v = y / k;
    // naam boven, onder, rechts of links van de speld: waar hij niet over een andere naam heen valt
    const plekken = [
      [0, -r - 5, 'middle', u - b / 2],
      [0, r + 14, 'middle', u - b / 2],
      [r + 5, 4, 'start', u + r + 5],
      [-r - 5, 4, 'end', u - r - 5 - b],
    ];
    const vrij = plekken.find(([, dy, , l]) => {
      const vak = [l, v + dy - 11, l + b, v + dy + 3];
      if (l < x0 / k + 4 || l + b > (x0 + B) / k - 4) return false;
      return !bezet.some(q => vak[0] < q[2] && vak[2] > q[0] && vak[1] < q[3] && vak[3] > q[1]);
    });
    if (vrij) bezet.push([vrij[3], v + vrij[1] - 11, vrij[3] + b, v + vrij[1] + 3]);
    bezet.push([u - r, v - r, u + r, v + r]);
    const [dx, dy, anker] = vrij || plekken[0];
    delen.push(`<g data-id="${esc(g.id)}" tabindex="0" role="button" transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${k.toFixed(3)})" aria-label="${esc(g.naam)}${a ? ', ' + a.oordeel : ''}" class="${flets ? 'flets' : ''}${g.id === keuze ? ' aan' : ''}${vrij ? ' naam' : ''}" style="--k:${SOORT[g.soort][0]}">
        <circle r="${r}"/><text x="${dx}" y="${dy}" style="text-anchor:${anker}">${esc(naam)}</text></g>`);
  }
  $('#tSpelden').innerHTML = delen.reverse().join('');
  for (const p of $('#tSpelden').querySelectorAll('g[data-id]')) {
    p.onclick = () => kies(p.dataset.id);
    p.onkeydown = e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), kies(p.dataset.id));
  }
}

// ------------------------------------------------------------------ rechts: één gebied met de voorgestelde ritten
function kies(id) {
  keuze = id;
  if (voorstel?.gebied !== id) voorstel = null;
  teken();
  $('#tLijst [aria-current="true"]')?.scrollIntoView({ block: 'nearest' });
}
/** Paneel van het gekozen gebied: klimmen, knoppen en ritten. */
function paneel() {
  const g = gebied(keuze),
    el = $('#tGebied');
  el.hidden = !g;
  $('#tKaart').hidden = !!g;
  if (!g) return;
  const a = raad(g.id),
    kan = ['kaart', 'klaar', 'bouwt'].includes(g.stand) || (g.stand === 'fout' && g.gemeten);
  const r = ref();
  if (kan && r && advies && !voorstel && !bezig) ontwerp(1);
  const rit = voorstel?.ritten?.[voorstel.nr];
  el.style.setProperty('--k', SOORT[g.soort][0]);
  el.innerHTML = `
    <button id="tTerug" class="stil" type="button">Terug naar de kaart</button>
    ${g.beeld ? `<img id="tBeeld" src="${esc(g.beeld)}" alt="Maquette van ${esc(g.naam)} met de wegen en, in oranje, de klimmen" width="1440" height="540">` : ''}
    <div id="tBoven"${rit?.lijn ? ' class="metkaart"' : ''}><div><header><h2>${esc(g.naam)}</h2><p>${esc([g.lang || g.tekst || g.streek, a?.oordeel ? `Dit gebied ${a.oordeel} bij je training.` : '', a?.reden].filter(Boolean).join(' '))}</p></header>
    ${rit ? grof(g) + ritKeus(g, rit) + '</div>' + (rit.lijn ? '<canvas id="tRitkaart" aria-label="Kaart van deze rit"></canvas>' : '') + '</div>' + ritDeel(rit) : `<p id="tMelding" role="status">${esc(melding(g, r, kan))}</p>${stappen(g, kan)}</div></div>${klimTabel(g)}`}`;
  $('#tTerug').onclick = () => kies(null);
  const klik = (id, f) => $(id) && ($(id).onclick = f);
  klik('#tInKaart', () => inKaart({ ids: [g.id] }));
  klik('#tBouw', () => bouw(g));
  klik('#tOpnieuw', () => ((voorstel = null), inKaart({ ids: [g.id], opnieuw: true })));
  klik('#tWeg', () => weg(g));
  klik('#tFiets', () => bewaar(g));
  klik('#tAnders', () => ontwerp(voorstel.zaad + 1));
  for (const b of el.querySelectorAll('[data-nr]'))
    b.onclick = () => {
      voorstel.nr = +b.dataset.nr;
      paneel();
    };
  const p = $('#tProfiel');
  if (p) {
    p.onpointermove = e => {
      wijs = e.offsetX / p.clientWidth;
      profiel();
    };
    p.onpointerleave = () => {
      wijs = null;
      profiel();
    };
    const m = $('#tRitkaart');
    if (m) {
      m.onpointermove = e => {
        const nu = m._zoek?.(e.offsetX, e.offsetY) ?? null;
        if (nu === wijs) return;
        wijs = nu;
        profiel();
      };
      m.onpointerleave = p.onpointerleave;
    }
    profiel();
  }
}
function melding(g, r, kan) {
  if (g.stand === 'bezig') return g.bezig + '…';
  if (g.stand === 'fout') return g.bezig;
  if (!kan) return 'Dit gebied is nog niet in kaart gebracht. Dat duurt een paar minuten: wegen, hoogtes en klimmen.';
  if (bezig) return 'Ritten ontwerpen…';
  if (voorstel?.fout) return voorstel.fout;
  if (!r) return 'Kies links een training, dan ontwerp ik er ritten bij.';
  return '';
}
const waarom = g =>
  g.krom
    ? '<b>Dit gebied moet opnieuw worden gemeten.</b> Door een fout in versie 15.2 en 15.3 liep een deel van de wegen als een kaarsrechte lijn door het land.'
    : g.grof
      ? '<b>De hoogtes van dit gebied zijn grof.</b> De oude hoogtekaart telde boomtoppen mee als grond, dus aan een bosrand leek de weg veel te steil. Met de nieuwe laserhoogtes kloppen de klimmen.'
      : '<b>Dit gebied is met een oudere versie gemeten.</b> Toen kende de app nog geen rijrichting op rotondes, en miste hij sommige klimmen.';
const grof = g =>
  (g.grof || g.oud) && !bezet(g)
    ? `<p class="mut">${waarom(g)} Opnieuw meten wist de oude wereld; bewaarde ritten in dit gebied kies je daarna opnieuw.</p><div class="row"><button id="tOpnieuw" class="hoofd" type="button">Opnieuw meten</button></div>`
    : '';
const stappen = (g, kan) =>
  `${grof(g)}<div class="row">${!kan && g.stand !== 'bezig' ? '<button id="tInKaart" class="hoofd" type="button">In kaart brengen</button>' : ''}
   ${['kaart', 'fout'].includes(g.stand) && g.gemeten ? '<button id="tBouw" class="b" type="button">Wereld alvast bouwen</button>' : ''}
   ${g.stand !== 'leeg' && !bezet(g) ? `<button id="tWeg" class="stil" type="button">${g.eigen ? 'Gebied verwijderen' : 'Kaart en wereld wissen'}</button>` : ''}</div>`;
const klimTabel = g =>
  g.klimmen.length
    ? `<table class="tTabel"><thead><tr><th>Klim</th><th>Lengte</th><th>Hoogte</th><th>Gemiddeld</th><th>Tijd op ${g.watt} W</th><th>Kost</th></tr></thead><tbody>${g.klimmen
        .map(
          k =>
            `<tr><td>${esc(k.naam)}</td><td>${nl(k.L / 1000, 1)} km</td><td>${nl(k.m)} m</td><td>${nl(k.pct, 1)}%</td><td>${mmss(k.tijd)}</td><td>${nl(k.kj)} kJ</td></tr>`
        )
        .join('')}</tbody></table>
      <p class="mut">${g.gemeten ? `Gemeten met ${esc(g.bron)}. ${nl(g.km)} km weg in dit gebied.` : 'Bekende klimmen. Na het in kaart brengen komen er meer bij.'}</p>`
    : '';

function ritKeus(g, r) {
  const klaar = g.stand === 'klaar';
  return `<div id="tKeus" role="group" aria-label="Voorgestelde ritten">${voorstel.ritten
    .map(
      (q, i) =>
        `<button data-nr="${i}" aria-pressed="${i === voorstel.nr}"><b>Rit ${i + 1}</b> ${esc([...new Set(q.intervallen.map(k => k.naam))].slice(0, 3).join(', ') || `${nl(q.lengte / 1000)} km, ${nl(q.stijging)} m klimmen`)}</button>`
    )
    .join('')}<button id="tAnders" class="stil" type="button">Andere ritten</button></div>
    <div id="tActie"><p id="tFeiten"><b>${nl(r.duur / 60)} minuten</b>, ${nl(r.lengte / 1000, 1)} km, ${nl(r.stijging)} m klimmen, ${nl(r.kj)} kJ, TSS ${nl(r.tss)}. ${rondje(r)}</p><button id="tFiets" class="hoofd" type="button">${klaar ? 'Fiets deze rit' : 'Bewaar rit en bouw gebied'}</button><span>${klaar ? '' : g.stand === 'bouwt' ? esc(STAND(g)) : 'De pc bouwt het gebied één keer. Daarna staat elke rit hier meteen klaar.'}</span></div>`;
}
/** Beschrijving van een voorgestelde rit, met een tabel van de intervallen. */
function ritDeel(r) {
  const iv = r.intervallen;
  return `<div id="tProfielVak"><canvas id="tProfiel" aria-label="Hoogteprofiel met de intervallen"></canvas><output id="tPunt" hidden></output></div>
    ${r.vlak ? '<p class="mut">De tempoblokken liggen op vlakke weg. Klimmen zoekt de app alleen voor zwaardere blokken, zoals VO2max.</p>' : r.glooiend ? '<p class="mut">Geen klim is hier lang genoeg voor je blokken. Daarom liggen ze op glooiende weg; elk blok duurt ongeveer zo lang als gepland.</p>' : ''}
    ${iv.length ? '' : '<p class="mut">Een rustige rit zonder blokken. Heuvels mogen, maar je rijdt niet steeds dezelfde klim op.</p>'}
    <table class="tTabel"${iv.length ? '' : ' hidden'}><thead><tr><th></th><th>${r.glooiend ? 'Weg' : 'Klim'}</th><th>Gepland</th><th>Wordt</th><th>Vermogen</th><th>Kost</th><th>Hoogte</th><th>Rust erna</th></tr></thead><tbody>${iv
      .map((k, i) => {
        const na = r.delen[r.delen.indexOf(r.delen.find(d => d.van === k.van && d.soort === 'interval')) + 1];
        return `<tr><td>${i + 1}</td><td>${esc(k.naam)}${k.deels ? ' <small>laatste deel</small>' : k.aanloop > 20 ? ` <small>vanaf ${nl(k.aanloop)} m voor de voet</small>` : ''}</td><td>${mmss(k.doel)}</td><td><b>${mmss(k.duur)}</b></td><td>${k.watt} W</td><td>${k.kj} kJ</td><td>${k.stijging} m, ${nl(k.pct, 1)}%</td><td>${na?.soort === 'rust' ? `${mmss(na.duur)} <small>van ${mmss(na.doel)}</small>` : ''}</td></tr>`;
      })
      .join('')}</tbody></table>`;
}
/** Laat de server ritten ontwerpen. Een ander `zaad` geeft andere ritten. */
async function ontwerp(zaad) {
  const id = keuze;
  bezig = true;
  const r = ref();
  try {
    const j = await doe.api('/api3d/trainen/ritten', {
      method: 'POST',
      body: JSON.stringify({ ref: r, gebied: id, zaad }),
    });
    voorstel = { gebied: id, zaad, nr: 0, ...j };
  } catch (e) {
    voorstel = { gebied: id, zaad, fout: e.message };
  } finally {
    bezig = false;
  }
  if (keuze !== id || JSON.stringify(ref()) !== JSON.stringify(r)) voorstel = null;
  paneel();
}
async function bouw(g) {
  await doe.api(`/api3d/trainen/bouw/${g.id}`, { method: 'POST' }).catch(e => doe.toast(e.message));
  await haalGebieden();
  teken();
}
async function weg(g) {
  if (!confirm(g.eigen ? `${g.naam} verwijderen?` : `De kaart en de wereld van ${g.naam} wissen?`)) return;
  await doe.api(`/api3d/trainen/gebieden/${g.id}`, { method: 'DELETE' }).catch(e => doe.toast(e.message));
  if (g.eigen) keuze = null;
  voorstel = null;
  await haalGebieden();
  await vraagAdvies();
}
/** Bewaart de gekozen rit en zet het gebied zo nodig in de wachtrij om te bouwen. */
async function bewaar(g) {
  $('#tFiets').disabled = true;
  try {
    const j = await doe.api('/api3d/trainen/rit', {
      method: 'POST',
      body: JSON.stringify({
        sleutel: voorstel.sleutel,
        nr: voorstel.nr,
        sturing: lees('gf3d.sturing') || 'vermogen',
      }),
    });
    if (j.stand === 'klaar') return fiets(j.slug, g.naam);
    doe.toast('Bewaard bij Bewaarde ritten. De pc bouwt nu ' + g.naam + '.');
    await Promise.all([haalGebieden(), bewaarde()]);
    teken();
  } catch (e) {
    doe.toast(e.message);
    voorstel = null;
    paneel();
  }
}

// ------------------------------------------------------------------ de rit als landschap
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
/** Hoogteprofiel van een voorgestelde rit, met de blokken in kleur. */
function profiel() {
  const c = $('#tProfiel'),
    r = voorstel?.ritten?.[voorstel.nr];
  if (!c || !r) return;
  if ($('#tRitkaart'))
    Ritkaart.teken($('#tRitkaart'), r, {
      wijs,
      kleur: nr => (r.delen[nr]?.soort === 'interval' ? KRACHT[r.delen[nr].kracht] : null),
    });
  const [x, W, H] = doek(c);
  if (!W) return;
  const { d, h } = r.profiel,
    L = r.lengte,
    laag = Math.min(...h),
    span = Math.max(40, Math.max(...h) - laag),
    boven = 58,
    voet = 26;
  const X = q => (W * q) / L,
    Y = q => H - voet - ((H - voet - boven) * (q - laag)) / span;
  const op = q => {
    let i = d.findIndex(v => v >= q);
    if (i <= 0) i = i < 0 ? d.length - 1 : 1;
    const t = (q - d[i - 1]) / Math.max(1e-6, d[i] - d[i - 1]);
    return h[i - 1] + (h[i] - h[i - 1]) * Math.max(0, Math.min(1, t));
  };
  const vlak = (a, b) => {
    x.beginPath();
    x.moveTo(X(a), H);
    x.lineTo(X(a), Y(op(a)));
    d.forEach((q, i) => q > a && q < b && x.lineTo(X(q), Y(h[i])));
    x.lineTo(X(b), Y(op(b)));
    x.lineTo(X(b), H);
    x.closePath();
  };
  vlak(0, L);
  x.fillStyle = '#17101d';
  x.fill();
  const lijn = (a, b, kleur, dik) => {
    x.beginPath();
    x.moveTo(X(a), Y(op(a)));
    d.forEach((q, i) => q > a && q < b && x.lineTo(X(q), Y(h[i])));
    x.lineTo(X(b), Y(op(b)));
    x.strokeStyle = kleur;
    x.lineWidth = dik;
    x.lineJoin = 'round';
    x.stroke();
  };
  lijn(0, L, '#8f7d9c', 2.5);
  let rechts = -1e9;
  r.intervallen.forEach((k, i) => {
    const kleur = KRACHT[k.kracht];
    vlak(k.van, k.tot);
    const g = x.createLinearGradient(0, Y(op(k.tot)), 0, H);
    g.addColorStop(0, kleur + 'aa');
    g.addColorStop(1, kleur + '26');
    x.fillStyle = g;
    x.fill();
    lijn(k.van, k.tot, kleur, 5);
    const mx = X((k.van + k.tot) / 2),
      top = Y(op(k.tot));
    x.textAlign = 'center';
    x.fillStyle = '#fbf0da';
    x.font = '700 15px Overpass, sans-serif';
    x.fillText(String(i + 1), mx, H - 8);
    x.font = '700 16px Overpass, sans-serif';
    const b = x.measureText(mmss(k.duur)).width / 2 + 6;
    if (mx - b > rechts) {
      x.fillText(mmss(k.duur), mx, top - 12);
      rechts = mx + b;
    }
  });
  const punt = $('#tPunt');
  punt.hidden = wijs === null;
  if (wijs !== null) {
    const q = Math.max(0, Math.min(1, wijs)) * L,
      deel = r.delen.find(b => q >= b.van && q <= b.tot);
    x.fillStyle = '#fbf0da';
    x.fillRect(X(q) - 0.75, boven - 20, 1.5, H - boven + 20);
    const wat =
      deel?.soort === 'interval'
        ? `${deel.naam}, ${deel.watt} W`
        : { inrijden: 'inrijden', rust: 'rust', uitrijden: 'uitrijden', duur: 'rustig doorrijden' }[deel?.soort] || '';
    punt.textContent = `${nl(q / 1000, 1)} km, ${Math.round(op(q))} m hoog, ${wat}`;
    punt.style.left = Math.max(120, Math.min(W - 120, X(q))) + 'px';
  }
}
