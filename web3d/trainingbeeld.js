// De training in beeld (15.4): de balk met alle blokken boven het hoogteprofiel, de kaart met doel en resterende tijd, een
// aankondiging bij elk blok met aftellen, de rondes die vanzelf worden bijgehouden, en de knop voor ERG.
// Er zijn twee soorten training. Op een trainingsrit (W.rit) horen de blokken bij de weg en telt alles in meters. Een training
// bij een gewone route loopt op tijd.
const el = id => document.getElementById(id),
  tijd = s => {
    s = Math.max(0, Math.round(s));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  },
  meters = m => (m >= 1000 ? (m / 1000).toFixed(1).replace('.', ',') + ' km' : Math.round(m) + ' m');

let kleuren = [],
  grenzen = [],
  ftp = 200,
  balk = null, // [{ a, b, deel (van FTP), soort }], a en b van 0 tot 1
  vorig = null, // sleutel van het blok waar we in zitten
  laatst = {}, // naam en doel van dat blok, voor de rondelijst
  meldTot = 0,
  telling = null;

const zone = deel => {
    const i = grenzen.findIndex(g => deel * 100 <= g);
    return i < 0 ? grenzen.length : i;
  },
  kleurVan = deel => kleuren[Math.min(kleuren.length - 1, zone(deel))];

/** Bij het openen van een rit. Geeft de blokken terug die world3d.js als poorten op de weg zet. */
export function begin({ rit, lengte, atleet, zonekleuren }) {
  kleuren = zonekleuren;
  grenzen = atleet.power_zones;
  ftp = atleet.ftp;
  balk = null;
  vorig = null;
  laatst = {};
  telling = null;
  el('rondes').replaceChildren();
  el('blokMeld').className = '';
  return rit ? bijgewerkt({ rit, lengte }) : [];
}
/** De blokken van een trainingsrit, bij het openen en als de route onderweg verandert. */
export function bijgewerkt({ rit, lengte }) {
  balk = rit.blokken.map(b => ({ a: b.van / lengte, b: b.tot / lengte, deel: b.watt / ftp, soort: b.soort }));
  const blok = rit.blokken.filter(b => b.soort === 'interval');
  return blok.map((b, i) => ({
    van: b.van,
    tot: b.tot,
    kleur: kleurVan(b.watt / ftp),
    kop: `Blok ${i + 1} van ${blok.length}`,
    regel: `${tijd(b.duur)} op ${b.watt} W, ${b.naam}`,
    slot:
      b.klim >= 0 || b.klim === undefined
        ? i + 1 < blok.length
          ? 'Top, rust'
          : 'Laatste top'
        : i + 1 < blok.length
          ? 'Rust'
          : 'Klaar',
  }));
}

/** Tekent de balk met alle blokken van de training. `f` = hoe ver je bent (0 tot 1). */
function tekenBalk(f, kracht) {
  const c = el('woLijn');
  c.hidden = !balk;
  if (!balk) return;
  const dpr = Math.min(2, window.devicePixelRatio || 1),
    B = (c.width = Math.round(c.clientWidth * dpr)),
    H = (c.height = Math.round(c.clientHeight * dpr)),
    x = c.getContext('2d'),
    X = v => 10 + (B - 20) * v,
    top = Math.max(1.2, ...balk.map(b => b.deel * kracht));
  for (const b of balk) {
    const h = Math.max(0.12, (b.deel * kracht) / top) * (H - 6 * dpr),
      nu = f >= b.a && f < b.b;
    x.fillStyle = kleurVan(b.deel * kracht);
    x.globalAlpha = f >= b.b ? 0.35 : nu ? 1 : 0.72;
    x.beginPath();
    x.roundRect(X(b.a) + 0.5 * dpr, H - h, Math.max(1.5 * dpr, X(b.b) - X(b.a) - dpr), h, [3 * dpr, 3 * dpr, 0, 0]);
    x.fill();
    if (nu) {
      x.strokeStyle = '#fff';
      x.lineWidth = 2 * dpr;
      x.stroke();
    }
  }
  x.globalAlpha = 1;
  x.fillStyle = '#fff';
  x.fillRect(X(f) - dpr, 0, 2 * dpr, H);
}

function meld(kop, regel, kleur, ms = 4200) {
  const m = el('blokMeld');
  m.style.setProperty('--h', kleur);
  m.querySelector('b').textContent = kop;
  m.querySelector('span').textContent = regel;
  m.className = 'aan';
  meldTot = performance.now() + ms;
}
/** Laat groot het aftellen naar het volgende blok zien. */
function tel(n, kleur) {
  if (n === telling) return;
  telling = n;
  const t = el('aftel');
  t.textContent = n ?? '';
  t.style.setProperty('--h', kleur);
  t.classList.remove('aan');
  if (n) {
    void t.offsetWidth; // animatie opnieuw beginnen
    t.classList.add('aan');
    if (typeof Sound !== 'undefined') Sound.tik(n === 1);
  }
}
/** Voegt een gereden blok toe aan de lijst, met hoe dicht je bij het doel zat. */
function ronde(L) {
  const li = document.createElement('li'),
    doel = L.kind === 'workout' ? laatst.doel : null,
    raak = doel ? L.avg_power / doel : null;
  li.innerHTML = `<i></i><span></span><b></b><b></b>`;
  li.children[0].style.background = kleurVan((doel || L.avg_power) / ftp);
  li.children[1].textContent = L.naam || (L.kind === 'workout' ? laatst.naam : '') || `Ronde ${L.n}`;
  li.children[2].textContent = tijd(L.time);
  li.children[3].textContent = L.avg_power + ' W';
  if (raak) li.children[3].className = raak >= 0.97 && raak <= 1.06 ? 'raak' : raak < 0.97 ? 'onder' : 'boven';
  const ul = el('rondes');
  ul.append(li);
  while (ul.children.length > 5) ul.firstChild.remove();
}

/**
 * Bij elke status van de rit. W = s.workout, d en v uit de status, p3 = vermogen nu. Geeft voor een training op tijd terug wat
 * er zo komt ({ over, kop, regel, kleur }), voor de poort op de weg.
 */
export function bij(s, lengte, p3, nieuweRonde) {
  const W = s.workout;
  if (nieuweRonde) ronde(nieuweRonde);
  if (performance.now() > meldTot) el('blokMeld').classList.remove('aan');
  const uit = !W || !!W.error;
  el('wo').hidden = uit;
  if (uit) {
    tekenBalk(s.d / lengte, 1);
    tel(null, '');
    return null;
  }
  if (W.profile && !W.plan) {
    let t = 0;
    const T = W.profile.reduce((q, p) => q + p[0], 0);
    balk = W.profile.map(([duur, van, tot, vrij]) => {
      const a = t / T;
      t += duur;
      return { a, b: t / T, deel: vrij ? 0.5 : (van + tot) / 2, soort: 'stap' };
    });
  }
  const P = W.plan,
    kracht = W.intensity,
    erg = s.sturing !== 'helling',
    doel = W.done ? null : W.target,
    kleur = doel ? kleurVan(doel / ftp) : kleuren[1];
  tekenBalk(P ? s.d / lengte : W.elapsed / Math.max(1, W.total), kracht);
  // --- de kaart
  const klim = P?.soort === 'interval',
    naam = P
      ? klim
        ? `Blok ${P.nr} van ${P.n}`
        : { rust: 'Rust', uitrijden: 'Uitrijden', warming: 'Warm rijden', duur: 'Duurrit' }[P.soort] || 'Rustig'
      : W.done
        ? 'Training klaar'
        : W.label || `Stap ${W.i + 1} van ${W.n}`,
    secs = W.done ? null : P ? (s.v > 0.8 ? P.meter / s.v : null) : W.left;
  el('wo').style.setProperty('--h', kleur);
  el('woName').textContent = naam;
  el('woInt').textContent = kracht === 1 || erg ? '' : Math.round(kracht * 100) + '%';
  el('woT').textContent = W.done ? '–' : W.free ? 'vrij' : (doel ?? '–');
  el('woL').textContent = W.done ? 'klaar' : P ? meters(P.meter) : tijd(W.left);
  el('woLbl').textContent = W.done
    ? ''
    : P
      ? klim
        ? P.top === false
          ? 'tot de rust'
          : 'tot de top'
        : ['uitrijden', 'duur'].includes(P.soort)
          ? 'tot de finish'
          : 'tot het blok'
      : 'nog te gaan';
  el('woDeel').style.width = 100 * (P ? P.deel : W.done ? 1 : 1 - W.left / Math.max(1, W.dur)) + '%';
  el('woNext').textContent = P
    ? klim
      ? `${P.naam}, ${tijd(P.bezig)} bezig. ${P.straks || ''}`
      : P.straks || (P.soort === 'duur' ? 'Rustig doorrijden' : 'Uitrijden')
    : W.next
      ? `Daarna ${tijd(W.next.dur)} ${W.next.free ? 'vrij' : `op ${W.next.w} W`}`
      : '';
  // --- zit je op je doel? Het streepje loopt van 25% eronder tot 25% erboven
  const af = doel ? Math.max(-1, Math.min(1, (p3 / doel - 1) / 0.25)) : 0;
  el('woNaald').style.left = 50 + 50 * af + '%';
  el('woMeter').classList.toggle('raak', !!doel && Math.abs(p3 / doel - 1) <= 0.05);
  el('woMeter').hidden = !doel;
  // --- ERG
  const knop = el('ergKnop');
  knop.setAttribute('aria-pressed', erg);
  knop.querySelector('b').textContent = erg ? `aan${kracht === 1 ? '' : `, ${Math.round(kracht * 100)}%`}` : 'uit';
  el('ergMin').hidden = el('ergPlus').hidden = !erg;
  knop.title = erg
    ? 'De trainer houdt het vermogen van de training vast. Uitzetten met E: dan volgt hij de helling en stuur je zelf.'
    : 'De trainer volgt de helling, je houdt zelf het vermogen vast. Aanzetten met E.';
  // --- nieuw blok: groot in beeld
  const sleutel = W.done ? 'klaar' : P ? P.soort + P.nr : 'stap' + W.i;
  if (sleutel !== vorig && s.running) {
    if (W.done) meld('Training klaar', 'Goed gedaan. Rijd rustig uit.', kleuren[2]);
    else if (doel && (P ? klim : W.n > 1))
      meld(
        naam,
        P ? `${doel} W, ${meters(P.meter)}${P.top === false ? '' : ' tot de top'}` : `${tijd(W.dur)} op ${doel} W`,
        kleur
      );
    else if (vorig !== null) meld(naam, P?.straks || '', kleur, 2600);
    vorig = sleutel;
  }
  if (!W.done) laatst = { naam, doel };
  // --- aftellen naar het volgende blok
  const n = secs !== null && secs <= 3.4 && secs > 0.2 && s.running ? Math.ceil(secs - 0.4) || 1 : null;
  tel(n > 3 ? 3 : n, kleur);
  if (P || W.done || !W.next) return null;
  return {
    over: W.left,
    kop: W.next.label || (W.next.free ? 'Vrij rijden' : `${W.next.w} W`),
    regel: W.next.label && !W.next.free ? `${tijd(W.next.dur)} op ${W.next.w} W` : tijd(W.next.dur),
    kleur: W.next.free ? kleuren[1] : kleurVan(W.next.w / ftp),
  };
}
