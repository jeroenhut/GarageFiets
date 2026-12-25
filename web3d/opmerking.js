// Opmerkingen bij beelden (15.5). Twee manieren, één blad:
//   - onderweg op O drukken: de app bewaart het beeld, de plek en de metingen. Toelichten kan na afloop.
//   - na een controleronde: tik op een beeld dat niet goed is.
// Kiezen uit vaste soorten gaat sneller dan typen, en is voor wie het verbetert meteen duidelijk.
export const SOORTEN = [
  ['zweeft', 'Zweeft of zakt weg'],
  ['fout', 'Klopt niet met de echte plek'],
  ['lelijk', 'Lelijk of onnatuurlijk'],
  ['onscherp', 'Onscherp of flikkert'],
  ['hapert', 'Hapert'],
  ['ontbreekt', 'Er ontbreekt iets'],
  ['goed', 'Mooi, zo houden'],
];
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const naam = s => SOORTEN.find(q => q[0] === s)?.[1] || s;

async function stuur(url, body, methode = 'POST') {
  const r = await fetch('/api3d/controle/' + url, {
    method: methode,
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error((await r.text()).slice(0, 200));
  return r.json();
}
/** Onderweg: beeld en plek bewaren. meta: alles wat helpt om de plek terug te vinden. Geeft het aantal open opmerkingen. */
export const bewaar = (beeld, meta) => stuur('opmerking', { data: beeld, meta }).then(r => r.aantal);
export const open = () => stuur('opmerkingen', null, 'GET');

let blad = null;
/** Blad met beelden. items: [{ id, url, kop, let_op, soort: [], tekst }]. Bij elke wijziging komt wijzig(item).
 *  klaar() -> tekst die op het blad komt (waar het zipbestand staat). */
export function toon({ kop, uitleg, items, wijzig, klaar, knop, map, weg }) {
  blad?.remove();
  blad = document.createElement('section');
  blad.id = 'oordeel';
  blad.setAttribute('role', 'dialog');
  blad.setAttribute('aria-label', kop);
  blad.innerHTML = `<header><div><h2>${esc(kop)}</h2><p>${esc(uitleg)}</p></div>
    <div class="oKnop"><button class="b p" type="button" data-klaar>${esc(knop)}</button><button class="b" type="button" data-dicht>Sluiten</button></div>
    <p class="oWaar" role="status" hidden></p></header><div class="oLijst"></div>`;
  const lijst = blad.querySelector('.oLijst');
  for (const it of items) {
    it.soort ||= [];
    const k = document.createElement('article');
    k.innerHTML = `<button class="oBeeld" type="button" aria-expanded="false"><img loading="lazy" alt="" src="${esc(it.url)}"></button>
      <h3>${esc(it.kop)}</h3>${it.let_op ? `<p class="oLet">${esc(it.let_op)}</p>` : ''}<p class="oKeus"></p>
      <div class="oVorm" hidden><div class="oSoort">${SOORTEN.map(([s, t]) => `<button type="button" data-s="${s}" aria-pressed="false">${t}</button>`).join('')}</div>
      <textarea rows="2" placeholder="Wat zie je? Mag ook leeg blijven."></textarea>${weg ? '<button type="button" class="b" data-weg>Verwijderen</button>' : ''}</div>`;
    const vorm = k.querySelector('.oVorm'),
      tekst = k.querySelector('textarea');
    tekst.value = it.tekst || '';
    const bij = () => {
      for (const b of k.querySelectorAll('[data-s]')) b.setAttribute('aria-pressed', it.soort.includes(b.dataset.s));
      k.querySelector('.oKeus').textContent = [...it.soort.map(naam), it.tekst].filter(Boolean).join('. ');
      k.classList.toggle('gemerkt', it.soort.length > 0 || !!it.tekst);
    };
    k.querySelector('.oBeeld').onclick = e => {
      vorm.hidden = !vorm.hidden;
      k.classList.toggle('open', !vorm.hidden);
      e.currentTarget.setAttribute('aria-expanded', !vorm.hidden);
      if (!vorm.hidden) k.scrollIntoView({ block: 'nearest' });
    };
    for (const b of k.querySelectorAll('[data-s]'))
      b.onclick = () => {
        const s = b.dataset.s;
        it.soort = it.soort.includes(s) ? it.soort.filter(q => q !== s) : [...it.soort, s];
        bij();
        wijzig?.(it);
      };
    tekst.onchange = () => {
      it.tekst = tekst.value.trim();
      bij();
      wijzig?.(it);
    };
    tekst.onkeydown = e => e.stopPropagation(); // sneltoetsen van de rit niet laten meeluisteren
    const w = k.querySelector('[data-weg]');
    if (w)
      w.onclick = async () => {
        await weg(it);
        k.remove();
      };
    bij();
    lijst.append(k);
  }
  const waar = blad.querySelector('.oWaar');
  const maak = blad.querySelector('[data-klaar]');
  maak.onclick = async () => {
    maak.disabled = true;
    try {
      const r = await klaar(items);
      waar.hidden = false;
      waar.innerHTML = `Klaar: <b>${esc(r.zip)}</b> (${r.mb} MB). Sleep dit bestand in je bericht aan Claude; typen hoeft alleen voor wat niet op een beeld staat. <button class="b" type="button">Map openen</button>`;
      waar.querySelector('button').onclick = () => map?.(r);
    } catch (e) {
      waar.hidden = false;
      waar.textContent = 'Zipbestand maken is mislukt: ' + e.message;
    }
    maak.disabled = false;
  };
  const dicht = () => {
    blad?.remove();
    blad = null;
    window.removeEventListener('keydown', toets, true);
  };
  const toets = e => {
    if (e.key !== 'Escape') return;
    e.stopImmediatePropagation();
    dicht();
  };
  window.addEventListener('keydown', toets, true);
  blad.querySelector('[data-dicht]').onclick = dicht;
  document.body.append(blad);
}
/** Alles wat onderweg bewaard is, toelichten en in een zipbestand zetten. */
export async function toonOpen(melding) {
  const rij = await open();
  if (!rij.length) return melding?.('Nog geen opmerkingen. Druk onderweg op O als je iets ziet.');
  toon({
    kop: rij.length === 1 ? 'Eén opmerking' : `${rij.length} opmerkingen`,
    uitleg: 'Tik op een beeld en kies wat eraan mankeert.',
    knop: 'Maak zipbestand',
    items: rij.map(q => ({
      id: q.id,
      url: `/api3d/controle/opmerkingen/${q.id}.jpg`,
      kop: `${q.meta.naam || q.meta.slug}, km ${(q.meta.km ?? 0).toFixed(2).replace('.', ',')}`,
      soort: q.soort,
      tekst: q.tekst,
    })),
    wijzig: it => stuur(`opmerkingen/${it.id}`, { soort: it.soort, tekst: it.tekst || '' }).catch(() => {}),
    weg: it => stuur(`opmerkingen/${it.id}`, null, 'DELETE'),
    klaar: () => stuur('opmerkingen/zip', {}),
    map: r => stuur(`${r.run}/open`, {}).catch(() => {}),
  });
}
