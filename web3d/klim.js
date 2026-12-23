// Klimmen onderweg (15.0): waar begint en eindigt een klim, hoe heet hij, en het bord midden boven in beeld met de naam, de
// resterende meters en de helling in blokjes. Op een trainingsrit komen de klimmen uit de rit zelf (W.rit), anders uit het
// hoogteprofiel. De naam is de straatnaam uit OpenStreetMap (road.names, werelden vanaf 15.0) of anders een volgnummer.

const KLEUR = [
  [0.1, '#c4302b'],
  [0.07, '#dd5a2e'],
  [0.045, '#e88a2c'],
  [0.02, '#e3b02f'],
  [-0.02, '#9dab45'],
  [-9, '#6f9a8f'],
];
/** Kleur van een helling (deel, dus 0,07 = 7%): in het menu, het profiel onderin en het klimbord. */
export const hellingKleur = g => KLEUR.find(([v]) => g >= v)[1];

const MIN_HOOGTE = 12, // m
  MIN_HELLING = 0.028,
  AANLOOP = 150; // zoveel meter voor de voet verschijnt het bord al

/** prof: { dist, ele }. Geeft [{ van, tot, hoogte, naam, nr, n }]. */
export function vindKlimmen(prof, W) {
  const rit = (W?.rit?.blokken || []).filter(b => b.soort === 'interval');
  const hoogteBij = d => {
    const { dist, ele } = prof;
    let i = Math.min(dist.length - 1, Math.max(1, Math.ceil((d / (dist.at(-1) || 1)) * (dist.length - 1))));
    while (i > 1 && dist[i - 1] > d) i--;
    while (i < dist.length - 1 && dist[i] < d) i++;
    const f = Math.max(0, Math.min(1, (d - dist[i - 1]) / Math.max(0.01, dist[i] - dist[i - 1])));
    return ele[i - 1] + (ele[i] - ele[i - 1]) * f;
  };
  let uit = rit.map(b => ({ van: b.van, tot: b.tot, naam: b.naam }));
  if (!uit.length) {
    // c = hoogte min 2% van de afstand: loopt op zolang het steiler is dan 2%. Een klim loopt van een dal in c naar de top
    // erna, en is voorbij als c 6 m zakt (300 m vlak, of een stuk naar beneden); bij een lange klim iets meer.
    const { dist, ele } = prof,
      c = ele.map((y, i) => y - 0.02 * dist[i]);
    let voet = 0,
      top = 0;
    const klaar = () => {
      const op = ele[top] - ele[voet];
      if (op >= MIN_HOOGTE && op / (dist[top] - dist[voet]) >= MIN_HELLING)
        uit.push({ van: dist[voet], tot: dist[top] });
    };
    for (let i = 1; i < c.length; i++) {
      if (c[i] > c[top]) top = i;
      if (c[top] - c[i] > Math.max(6, 0.12 * (ele[top] - ele[voet]))) {
        klaar();
        voet = top = i;
      } else if (c[i] < c[voet]) voet = top = i;
    }
    klaar();
  }
  const namen = W?.road?.names || [];
  uit = uit.map((k, i) => {
    const n = Math.max(8, Math.min(30, Math.round((k.tot - k.van) / 40))),
      stap = (k.tot - k.van) / n,
      h = Array.from({ length: n + 1 }, (_, j) => hoogteBij(k.van + j * stap)),
      deel = h.slice(1).map((y, j) => (y - h[j]) / stap);
    return { ...k, naam: k.naam || straat(namen, k), nr: i + 1, n: uit.length, hoogte: h[n] - h[0], h, deel };
  });
  return uit;
}
// de straat waar het grootste deel van de klim op ligt
function straat(namen, k) {
  const m = {};
  namen.forEach(([d, naam], i) => {
    const lang = Math.min(k.tot, namen[i + 1]?.[0] ?? 1e9) - Math.max(k.van, d);
    if (naam && lang > 0) m[naam] = (m[naam] || 0) + lang;
  });
  const beste = Object.entries(m).sort((a, b) => b[1] - a[1])[0];
  return beste && beste[1] > 0.3 * (k.tot - k.van) ? beste[0] : null;
}

const el = id => document.getElementById(id),
  meters = m => (m >= 1000 ? (m / 1000).toFixed(1).replace('.', ',') + ' km' : Math.max(0, Math.round(m)) + ' m');
let nu = null;
/** Bij elke status van de rit: het bord bijwerken. */
export function toonKlim(klimmen, d, helling) {
  const bord = el('klim'),
    k = klimmen?.find(q => d > q.van - AANLOOP && d < q.tot);
  bord.hidden = !k;
  if (!k) return void (nu = null);
  if (nu !== k) {
    nu = k;
    el('klimNaam').textContent = k.naam || (k.n > 1 ? `Klim ${k.nr} van ${k.n}` : 'Klim');
    const laag = Math.min(...k.h),
      span = Math.max(8, Math.max(...k.h) - laag);
    el('klimBlok').innerHTML = k.deel
      .map((g, i) => {
        const y = 14 + (86 * (k.h[i + 1] - laag)) / span;
        return `<i style="height:${y.toFixed(1)}%;--h:${hellingKleur(g)}"></i>`;
      })
      .join('');
  }
  el('nuPct').textContent = (helling * 100).toFixed(1).replace('.', ',').replace('-', '−') + '%';
  el('nuPct').style.setProperty('--h', hellingKleur(helling));
  const voor = k.van - d;
  el('klimRest').textContent = voor > 0 ? `over ${meters(voor)}` : meters(k.tot - d);
  const rest = Math.max(0.001, k.tot - Math.max(d, k.van)),
    top = k.h.at(-1),
    f = Math.max(0, Math.min(1, (d - k.van) / (k.tot - k.van))) * k.deel.length,
    i = Math.min(k.deel.length - 1, Math.floor(f)),
    hier = k.h[i] + (k.h[i + 1] - k.h[i]) * Math.min(1, f - i);
  el('klimInfo').textContent = `nog ${Math.max(0, Math.round(top - hier))} hoogtemeters, gemiddeld ${(
    (100 * (top - hier)) /
    rest
  )
    .toFixed(1)
    .replace('.', ',')}%`;
  [...el('klimBlok').children].forEach((b, j) => {
    b.classList.toggle('weg', j < i);
    b.classList.toggle('hier', j === i && voor <= 0);
  });
}
