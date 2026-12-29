// Logboek aan de schermkant (15.8.2). Stuurt fouten en, tijdens het fietsen, elke 15 seconden hoe soepel het loopt naar
// de server (app/logboek.py). Geen vermogen of hartslag. Dit bestand wordt als eerste geladen, zodat het ook fouten bij
// het opstarten ziet.
const wacht = [],
  gezien = new Map();
let stand = null, // () => { rit, stand, d, stats }
  bezig = false;

const tekst = x => {
  if (x instanceof Error) return x.stack || String(x);
  if (typeof x === 'string') return x;
  try {
    return JSON.stringify(x) ?? String(x);
  } catch {
    return String(x);
  }
};
/** Zet een regel in het logboek van de server. Dezelfde melding komt er hooguit eens per halve minuut in. */
export function noteer(soort, ...wat) {
  const t = `${soort}: ${wat.map(tekst).join(' ')}`.slice(0, 1500),
    nu = Date.now(),
    g = gezien.get(t);
  // dezelfde melding hooguit eens per halve minuut, met hoe vaak hij langskwam
  if (g && nu - g.toen < 30000) return void g.keer++;
  const vaker = g?.keer ? ` [nog ${g.keer} keer]` : '';
  if (gezien.size > 300) gezien.clear();
  gezien.set(t, { toen: nu, keer: 0 });
  wacht.push(new Date(nu).toTimeString().slice(0, 8) + ' ' + t + vaker);
  if (wacht.length > 400) wacht.splice(0, 100);
}
/** Stuurt de wachtende regels naar de server. */
export async function stuur() {
  if (bezig || !wacht.length) return;
  bezig = true;
  const regels = wacht.splice(0, 200);
  try {
    const r = await fetch('/api3d/logboek/regels', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ regels }),
    });
    if (!r.ok) throw 0;
  } catch {
    wacht.unshift(...regels); // server even weg: later nog eens
  }
  bezig = false;
}

window.addEventListener(
  'error',
  e =>
    noteer(
      'FOUT',
      e.error || e.message || `laden mislukt: ${e.target?.src || e.target?.href || '?'}`,
      e.filename ? `(${e.filename}:${e.lineno})` : ''
    ),
  true
);
window.addEventListener('unhandledrejection', e => noteer('FOUT', e.reason));
for (const [k, naam] of [
  ['error', 'FOUT'],
  ['warn', 'let op'],
]) {
  const echt = console[k].bind(console);
  console[k] = (...a) => {
    echt(...a);
    try {
      noteer(naam, ...a);
    } catch {}
  };
}

// ------------------------------------------------------------------ hoe soepel loopt het?
let beelden = 0,
  traagste = 0,
  haperingen = 0,
  vorig = 0,
  getekend = 0, // stand van de teller in world3d.js; op 30 beelden slaat hij de helft van de schermbeelden over
  sinds = performance.now();
function beeld(nu) {
  requestAnimationFrame(beeld);
  if (!document.body.classList.contains('riding') || document.hidden) return void (vorig = 0);
  if (vorig) {
    const dt = nu - vorig;
    beelden++;
    traagste = Math.max(traagste, dt);
    if (dt > 100) haperingen++;
  }
  vorig = nu;
}
/** Meetwaarden van de laatste tijd tijdens het rijden: beelden per seconde, traagste beeld en haperingen. */
function rit() {
  const nu = performance.now(),
    duur = (nu - sinds) / 1000,
    n = beelden,
    t = Math.round(traagste),
    h = haperingen;
  sinds = nu;
  beelden = traagste = haperingen = 0;
  if (!document.body.classList.contains('riding') || document.hidden || !stand) return;
  try {
    const { stats: s, ...q } = stand(),
      geheugen = performance.memory ? `, geheugen ${Math.round(performance.memory.usedJSHeapSize / 1e6)} MB` : '';
    const echt = Math.max(0, (s.getekend ?? 0) - getekend);
    getekend = s.getekend ?? 0;
    noteer(
      'rit',
      `${q.rit} op ${Math.round(q.d)} m (${q.stand}): ${(echt / duur).toFixed(0)} beelden/s (scherm ${(n / duur).toFixed(0)}), traagste ${t} ms, ${h} haperingen, ` +
        `processor ${s.cpu?.toFixed(1) ?? '?'} ms, ${s.tiles} tegels, ${s.calls} opdrachten, ${Math.round((s.tris || 0) / 1000)}k driehoeken, ` +
        `schaal ${s.schaal?.toFixed(2)}, zicht ${s.drawDist}, schaduw ${s.shadows}, trager gezet: ${tekst(s.stappen ?? [])}${geheugen}`
    );
  } catch (e) {
    noteer('FOUT', 'meting', e);
  }
}
export function begin(f) {
  stand = f;
  const s = f().stats || {};
  noteer(
    'scherm',
    `${s.backend || 'nog geen beeld'}, ${s.beeld || ''}, ${innerWidth}x${innerHeight} op ${devicePixelRatio}, ${navigator.userAgent}`
  );
}
/** Het logboek als zipbestand bij de downloads zetten. */
export async function opslaan() {
  if (stand) noteer('scherm', 'logboek opgeslagen');
  await stuur();
  const a = document.createElement('a');
  a.href = '/api3d/logboek/zip';
  a.download = '';
  document.body.append(a);
  a.click();
  a.remove();
}
requestAnimationFrame(beeld);
setInterval(rit, 15000);
setInterval(stuur, 4000);
document.addEventListener('visibilitychange', () => {
  if (document.body.classList.contains('riding'))
    noteer('scherm', document.hidden ? 'venster verborgen' : 'venster weer in beeld');
});
window.addEventListener('pagehide', () => {
  if (!wacht.length) return;
  const b = new Blob([JSON.stringify({ regels: wacht.splice(0) })], { type: 'application/json' });
  navigator.sendBeacon('/api3d/logboek/regels', b);
});
