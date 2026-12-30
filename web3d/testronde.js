// Testronde langs alle werelden (15.22): de Controleronde (controle.js) voor elke wereld, achter elkaar, zonder dat er iemand
// bij zit. De server (app3d/testronde.py) weet wat er nog moet en bewaart per wereld een zip.
//
// Na elke wereld laadt de pagina opnieuw. Dan begint elke wereld met een leeg geheugen, en kan een wereld die vastloopt de
// rest niet meenemen. Welke testronde hier loopt, staat daarom in sessionStorage. De pc en de laptop delen één bibliotheek en
// kunnen allebei een eigen ronde rijden; daarom gaat dat nummer met elke vraag mee.

const VLAG = 'gf.testronde';
const LADEN = 300; // s: zo lang mag een wereld erover doen om te openen
const STIL = 240; // s: zo lang mag er tijdens de ronde niets gebeuren
const $ = s => document.querySelector(s);
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const wacht = s => new Promise(r => setTimeout(r, s * 1000));
let doe = null,
  stand = null,
  gestopt = false;

const ronde = () => sessionStorage.getItem(VLAG);
const vraag = (pad, body) =>
  doe.api('/api3d/testronde' + pad, body === undefined ? undefined : { method: 'POST', body: JSON.stringify(body) });

/** Koppelt de knop in Instellingen. functies: { api, toast, open(slug, naam), rijd(auto) }. */
export function begin(functies) {
  doe = functies;
  $('#testKnop').onclick = () => venster().catch(e => doe.toast(e.message));
  $('#testAlles').onchange = tel;
  $('#testLijst').onchange = tel;
  $('#testVenster').addEventListener('close', keuze);
  for (const r of document.querySelectorAll('#testVenster [name="testLengte"]')) r.onchange = tel;
  $('#testMap').onclick = () => vraag('/open', { ronde: stand.ronde.map }).catch(e => doe.toast(e.message));
}

/** Hoe lang duurt het ongeveer? Gemeten op de pc: een uitgebreide ronde van 60 plekken in 6 minuten. */
export function duur(aantal, kort) {
  const min = aantal * (kort ? 3 : 7);
  if (min < 90) return `${min} minuten`;
  const uur = Math.round(min / 30) / 2;
  return `${String(uur).replace('.', ',')} uur`;
}
const gekozen = () => [...document.querySelectorAll('#testLijst input:checked')].map(i => i.value);
const kort = () => $('#testVenster [name="testLengte"]:checked').value === 'kort';
function tel() {
  const alles = $('#testAlles').checked;
  $('#testLijst').hidden = alles;
  const n = alles ? stand.werelden.length : gekozen().length;
  $('#testDuur').textContent = n
    ? `${n} ${n === 1 ? 'wereld' : 'werelden'}, ongeveer ${duur(n, kort())}.`
    : stand.wacht && alles
      ? 'Er is nog geen wereld klaar.'
      : 'Kies minstens één wereld.';
  $('#testStart').disabled = !n && !(alles && stand.wacht);
}
/** Opent het venster met de keuzes en de uitkomst van de vorige keer. */
async function venster(welke = '') {
  stand = await vraag(welke && `?ronde=${welke}`);
  const r = stand.ronde,
    af = r?.lijst.filter(q => q.stand === 'klaar').length,
    over = r?.lijst.filter(q => ['open', 'bezig'].includes(q.stand)).length,
    mis = r?.lijst.filter(q => q.stand === 'fout') || [];
  $('#testVorige').hidden = !r;
  if (r)
    $('#testVorigeTekst').textContent =
      `Vorige testronde: ${af} van de ${r.lijst.length} klaar.` +
      (mis.length ? ` Niet gelukt: ${mis.map(q => q.naam).join(', ')}.` : '');
  $('#testVerder').hidden = !over;
  $('#testWacht').textContent = stand.wacht;
  $('#testWacht').hidden = !stand.wacht;
  $('#testLijst').innerHTML = stand.werelden
    .map(
      q =>
        `<label><input type="checkbox" value="${esc(q.slug)}" /> ${esc(q.naam)} ${q.km ? `<span class="mut">${String(q.km).replace('.', ',')} km</span>` : ''}</label>`
    )
    .join('');
  tel();
  const v = $('#testVenster');
  v.returnValue = '';
  v.showModal();
}
async function keuze() {
  const wat = $('#testVenster').returnValue;
  if (wat !== 'start' && wat !== 'verder') return;
  try {
    const r =
      wat === 'start'
        ? await vraag('/start', { alles: $('#testAlles').checked, slugs: gekozen(), kort: kort() })
        : await vraag('/zet', { ronde: stand.ronde.map, aan: true });
    sessionStorage.setItem(VLAG, r.map);
    location.reload();
  } catch (e) {
    doe.toast(e.message);
  }
}

/** De balk bovenin, met de knop om te stoppen. */
function balk(tekst) {
  let el = $('#testBalk');
  if (!el) {
    el = document.createElement('div');
    el.id = 'testBalk';
    el.setAttribute('role', 'status');
    el.innerHTML = '<span></span><button class="b" type="button">Stoppen</button>';
    el.querySelector('button').onclick = () => {
      gestopt = true;
      el.querySelector('span').textContent = 'De testronde stopt…';
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); // de Controleronde luistert daarnaar
      einde(false);
    };
    document.body.append(el);
  }
  if (!gestopt) el.querySelector('span').textContent = tekst;
}
async function einde(klaar) {
  const welke = ronde();
  sessionStorage.removeItem(VLAG);
  if (!klaar) await vraag('/zet', { ronde: welke, aan: false }).catch(() => {});
  location.reload();
}

/** Geeft een fout als `werk` te lang stilstaat. Staat het venster niet in beeld, dan tekent de browser niet en telt de tijd niet. */
export function bewaak(werk, grens, leeft = () => 0, elke = 1000) {
  let klok,
    stil = 0,
    vorig = leeft(),
    toen = performance.now();
  const waak = new Promise((_, mis) => {
    klok = setInterval(() => {
      const nu = leeft(),
        t = performance.now();
      // echte tijd, want op een drukke computer tikt de klok te weinig; hooguit 30 s, want hij kan ook geslapen hebben
      const erbij = Math.min(30, (t - toen) / 1000);
      toen = t;
      if (nu !== vorig || document.hidden) stil = 0;
      else if ((stil += erbij) >= grens) mis(new Error(`Er gebeurde ${Math.round(grens)} seconden niets meer.`));
      vorig = nu;
    }, elke);
  });
  return Promise.race([werk, waak]).finally(() => clearInterval(klok));
}
/** Het scherm mag niet uitgaan: zonder scherm tekent de browser niet. */
async function wakker() {
  const vraagAan = () => document.hidden || navigator.wakeLock?.request('screen').catch(() => {});
  document.addEventListener('visibilitychange', vraagAan);
  await vraagAan();
}

/** Loopt er een testronde? Dan de volgende wereld. Wordt na elke keer laden geroepen. */
export async function hervat() {
  if (!ronde()) return;
  balk('Testronde, de volgende wereld zoeken…');
  await wakker();
  let q;
  for (;;) {
    try {
      q = await vraag('/volgende', { ronde: ronde() });
    } catch (e) {
      if ([400, 404].includes(e.status)) return klaar(); // deze ronde is er niet meer
      q = { wacht: `De server of de bibliotheek antwoordt niet (${e.message}). Ik probeer het zo nog eens.` };
    }
    if (gestopt) return;
    if (!q.wacht) break;
    balk('Testronde. ' + q.wacht);
    await wacht(20);
    if (gestopt) return;
  }
  if (q.klaar) return klaar();
  const tekst = `Testronde ${q.nr} van ${q.van}: ${q.naam}. Laat dit venster in beeld staan.`;
  balk(tekst);
  const welke = { ronde: q.ronde, slug: q.slug, poging: q.poging };
  let uit;
  window.gfTab('lib'); // een rit opent vanaf de routelijst
  try {
    await bewaak(doe.open(q.slug, q.naam), LADEN);
    if (gestopt) return;
    balk(tekst);
    // de tekst onderin verandert bij elke plek; daaraan zien we dat het nog loopt
    const r = await bewaak(doe.rijd({ meest: q.kort ? 20 : 60, ...welke }), STIL, () => $('#demoTag').textContent);
    if (r.stop) return gestopt || einde(false); // Esc
    uit = { ...welke, run: r.run };
  } catch (e) {
    if (gestopt) return;
    uit = { ...welke, fout: String(e.message || e) };
  }
  for (let i = 0; i < 30; i++)
    try {
      await vraag('/af', uit);
      break;
    } catch (e) {
      if (e.status === 409) break; // dit resultaat telt niet; na het laden vraagt hij wat er wel moet
      await wacht(10); // NAS of server even weg
    }
  if (!gestopt) location.reload();
}
/** Alles gehad: het venster met de uitkomst. */
async function klaar(welke = ronde()) {
  sessionStorage.removeItem(VLAG);
  $('#testBalk')?.remove();
  window.gfTab('settings');
  await venster(welke).catch(() => venster());
}
