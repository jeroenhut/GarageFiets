// Voortgang van het bouwen (15.8.2), op elk scherm te zien: een knop bovenin met het percentage, en daaronder een paneel
// met de stap, hoe lang het al duurt, wat er nog wacht en wat misging. De gegevens komen van app3d/voortgang.py.
import { opslaan } from './logboek.js';
const $ = s => document.querySelector(s);
const esc = s =>
  String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
let api = null,
  klok = null,
  vorige = new Map(),
  weg = new Set(),
  naKlaar = () => {};

export const tijd = s => {
  if (s == null) return '';
  if (s < 60) return 'net begonnen';
  const m = Math.round(s / 60);
  return m < 60 ? `${m} min bezig` : `${Math.floor(m / 60)} uur en ${m % 60} min bezig`;
};
const streep = (pct, naam) =>
  `<div class="bStreep" role="progressbar" aria-label="${esc(naam)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(pct)}"><i style="width:${Math.max(0, Math.min(100, pct))}%"></i></div>`;
/** Eén rij in het paneel. */
export function rij(w, hier) {
  const pct = Math.round(w.pct || 0);
  let onder = '';
  if (w.stand === 'bouwt')
    onder =
      streep(w.pct, w.naam) +
      `<p>${esc(w.stap)}</p><p class="bMut">${esc(tijd(w.duur))}</p>` +
      (w.hapert
        ? '<p class="bFout">Al meer dan 2 minuten geen teken van leven. Staat Garagefiets nog aan op de pc die bouwt? Dan pakt hij het vanzelf weer op.</p>'
        : '');
  else if (w.stand === 'route') onder = `<p>Route maken: ${esc(w.stap)}</p>`;
  else if (w.stand === 'wacht')
    onder = `<p class="bMut">${hier ? 'Wacht op zijn beurt' : 'Wacht op de pc die werelden bouwt'}</p>`;
  else if (w.stand === 'fout')
    onder = `<p class="bFout">Mislukt: ${esc(w.fout || 'onbekende fout')}</p><button type="button" data-log>Logboek opslaan</button><button type="button" data-weg="${esc(w.slug)}">Verbergen</button>`;
  else onder = '<p class="bMut">Klaar om te fietsen</p>';
  return `<li class="${w.stand}"><h3>${esc(w.naam)}${w.stand === 'bouwt' ? `<b>${pct}%</b>` : ''}</h3>${onder}</li>`;
}
/** Werkt de knop en het paneel met de bouwvoortgang bij. */
function teken({ werk, bouwt_hier }) {
  const zien = werk.filter(w => !weg.has(w.slug + w.stand)),
    bezig = zien.filter(w => w.stand === 'bouwt'),
    nu = bezig[0] || zien.find(w => w.stand === 'route'),
    wachten = zien.filter(w => w.stand === 'wacht').length,
    fout = zien.some(w => w.stand === 'fout'),
    knop = $('#bouwKnop');
  knop.hidden = !zien.length;
  document.body.classList.toggle('bouwt', !!zien.length);
  if (!zien.length) return open(false);
  knop.classList.toggle('fout', !nu && fout);
  knop.querySelector('span').textContent = nu
    ? nu.stand === 'route'
      ? 'Route maken'
      : bezig.length > 1
        ? `Bouwt ${bezig.length} werelden`
        : `Bouwt ${Math.round(nu.pct)}%`
    : wachten
      ? `${wachten} ${wachten > 1 ? 'werelden wachten' : 'wereld wacht'}`
      : fout
        ? 'Bouwen mislukt'
        : 'Wereld klaar';
  knop.querySelector('i').style.width =
    `${bezig.length > 1 ? bezig.reduce((a, w) => a + w.pct, 0) / bezig.length : nu ? nu.pct : wachten ? 0 : 100}%`;
  const html = `<ul>${zien.map(w => rij(w, bouwt_hier)).join('')}</ul>`,
    p = $('#bouwPaneel');
  if (p.dataset.vorig !== html) {
    p.dataset.vorig = html;
    p.innerHTML = html;
  }
}
function open(aan) {
  $('#bouwPaneel').hidden = !aan;
  $('#bouwKnop').setAttribute('aria-expanded', aan);
}
/** Stand ophalen; tijdens een bouw elke 2 seconden, anders elke 15. Onderweg niet. */
export async function kijk() {
  clearTimeout(klok);
  let druk = false;
  if (!document.body.classList.contains('riding') && !document.hidden)
    try {
      const r = await api('/api3d/bouw');
      druk = r.werk.some(w => ['bouwt', 'route', 'wacht'].includes(w.stand));
      teken(r);
      const af = r.werk.some(
        w => ['klaar', 'fout'].includes(w.stand) && ['bouwt', 'route'].includes(vorige.get(w.slug))
      );
      vorige = new Map(r.werk.map(w => [w.slug, w.stand]));
      if (af) naKlaar();
    } catch {} // server even weg: straks weer
  clearTimeout(klok);
  klok = setTimeout(kijk, druk ? 2000 : 15000);
}
/** Koppelt de knoppen en begint met vragen hoe ver het bouwen is. */
export function begin(functies) {
  api = functies.api;
  naKlaar = functies.klaar;
  $('#bouwKnop').onclick = () => open($('#bouwPaneel').hidden);
  $('#bouwPaneel').onclick = e => {
    if (e.target.closest('[data-log]')) opslaan();
    const w = e.target.closest('[data-weg]');
    if (w) {
      weg.add(w.dataset.weg + 'fout');
      kijk();
    }
  };
  document.addEventListener('visibilitychange', () => document.hidden || kijk());
  kijk();
}
