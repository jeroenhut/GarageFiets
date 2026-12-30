// Controleronde: rijdt in de demo automatisch langs relevante plekken van de route, maakt daar screenshots
// (vooruit en soms naar links en rechts), meet laadtijd en beeldsnelheid en houdt een logboek bij.
// Alles komt via app3d/controle.py in <bibliotheek>/controle/<route>-<datum-tijd>/ en als zip ernaast,
// zodat de gebruiker één bestand kan doorsturen ter beoordeling.
//
// Sinds 15.5 ook: op vijf plekken een stukje echt rijden (haperingen en verkeer zie je niet als je stilstaat), de rekentijd
// van de processor en de echte scherpte, een vergelijking met de vorige ronde over dezelfde route, en vanzelf een lijst met
// verdachte plekken. Aan het eind komen de beelden op een blad (opmerking.js): tik aan wat niet goed is.
//
// Plekken: wat de bouwer als bijzonder heeft aangemerkt (world.json, let_op: bruggen, kruisingen, begraafplaatsen, bijzondere
// gebouwen, masten), start en einde, een vaste afstand (route/30, tussen 250 en 1000 m), de scherpste bochten,
// de steilste stukken, het hoogste punt, bij Domaso de 20 fotopunten, en eigen km-posities van de gebruiker.

import { toon } from './opmerking.js';

const SIDE = 1.2; // rad (≈ 70°) voor links/rechts kijken
const SHOT_W = 1600; // breedte van de bewaarde screenshots (px)
// deze instellingen gaan over jou en niet over het beeld: je vaste vermogen, je training en je ritten
const PRIVE = ['vast', 'training', 'laatsteRit', 'route', 'volume'];
const THUMB = [320, 180]; // miniaturen op het overzichtsblad

const wait = ms => new Promise(r => setTimeout(r, ms));
const frame = () => new Promise(r => requestAnimationFrame(r));

/**
 * Kiest de plekken voor een controleronde: start, einde, vaste afstanden en alles waar vaak iets misgaat, zoals
 * bochten, bruggen en kruisingen. meest: hooguit zo veel plekken.
 */
export function pickPoints(ctx, extraKm, meest = 60) {
  const W = ctx.R.W,
    L = W.length,
    pts = [];
  const add = (d, why, extra = {}) =>
    pts.push({ d: Math.max(5, Math.min(L - 5, d)), why: [why], views: ['vooruit'], ...extra });
  add(30, 'start');
  add(L - 40, 'einde');
  const step = Math.max(250, Math.min(1000, Math.round(L / 30 / 50) * 50));
  for (let d = step; d < L - 100; d += step) add(d, `elke ${step} m`, { filler: true });
  // scherpste bochten: plaatselijke minima van de toegestane bochtsnelheid; camera 35 m vóór de top
  const caps = [];
  for (let d = 20; d < L - 20; d += 10) caps.push([d, ctx.cornerCap(d)]);
  const bends = caps.filter(
    ([, v], i) => i > 0 && i < caps.length - 1 && v < 9 && v <= caps[i - 1][1] && v <= caps[i + 1][1]
  );
  bends.sort((a, b) => a[1] - b[1]);
  const keep = (list, n, gap) => {
    const out = [];
    for (const it of list) if (out.length < n && out.every(o => Math.abs(o[0] - it[0]) > gap)) out.push(it);
    return out;
  };
  for (const [d, v] of keep(bends, 6, 300))
    add(d - 35, `scherpe bocht op ${(d / 1000).toFixed(3)} km (max ${Math.round(v * 3.6)} km/u)`);
  // steilste stukken (gemeten per 50 m)
  const gr = [];
  for (let d = 50; d < L - 50; d += 50) gr.push([d, ctx.gradeAt(d)]);
  gr.sort((a, b) => b[1] - a[1]);
  for (const [d, g] of keep(gr, 3, 500)) if (g > 0.03) add(d, `steil: ${(g * 100).toFixed(1)}%`);
  // hoogste punt: daar is meestal het verste uitzicht
  const Y = W.route.y;
  let hi = 0;
  for (let i = 1; i < Y.length; i++) if (Y[i] > Y[hi]) hi = i;
  add(hi * W.route.step, 'hoogste punt (uitzicht)', { views: ['vooruit', 'links', 'rechts'] });
  if (W.lario)
    ctx.stops.forEach((s, i) => add(s.d, `fotopunt ${i + 1}: ${s.title}`, { light: s.light, cam: s.cam, fixed: true }));
  for (const q of W.let_op || [])
    add(q.d - 22, q.wat, { views: ['vooruit', ...(q.kant < 0 ? ['links'] : q.kant > 0 ? ['rechts'] : [])] });
  for (const b of W.rit?.blokken || []) if (b.soort === 'interval') add(b.van - 20, `voet van ${b.naam}`);
  for (const km of extraKm) add(km * 1000, `eigen punt ${km} km`, { views: ['vooruit', 'links', 'rechts'], own: true });
  // samenvoegen wat dicht bij elkaar ligt (fotopunten met eigen licht blijven apart)
  pts.sort((a, b) => a.d - b.d);
  const out = [];
  for (const p of pts) {
    const q = out[out.length - 1];
    if (q && !p.fixed && !q.fixed && p.d - q.d < 60) {
      q.why.push(...p.why);
      q.views = [...new Set([...q.views, ...p.views])];
      q.filler = q.filler && p.filler;
      if (p.own) q.d = p.d; // een eigen punt ligt precies waar de gebruiker het wil
    } else out.push(p);
  }
  // te veel plekken: dan vallen eerst vaste-afstandpunten af
  while (out.length > meest && out.some(p => p.filler)) {
    const i = out.findIndex((p, k) => p.filler && k % 2);
    out.splice(i < 0 ? out.findIndex(p => p.filler) : i, 1);
  }
  // een korte ronde: gelijk verdeeld over de route, met begin en einde erbij
  if (meest < 60 && out.length > meest)
    return Array.from({ length: meest }, (_, i) => out[Math.round((i * (out.length - 1)) / (meest - 1))]);
  return out;
}

/** Verkleint een schermafbeelding, zodat de zip te versturen blijft. */
function scaleJpeg(dataUrl, w, h, q = 0.85) {
  return new Promise(res => {
    const img = new Image();
    img.onload = () => {
      const s = Math.min(1, w / img.width),
        c = document.createElement('canvas');
      c.width = Math.round(img.width * s);
      c.height = h ? h : Math.round(img.height * s);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      res({ url: c.toDataURL('image/jpeg', q), img: c });
    };
    img.src = dataUrl;
  });
}

async function post(url, body) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${url}: ${r.status} ${await r.text()}`);
  return r.json();
}

// wachten tot de tegels rond de fietser geladen zijn (max 15 s), daarna nog even laten bijsturen
async function settle(World) {
  const t0 = performance.now();
  let calmSince = 0;
  while (performance.now() - t0 < 15000) {
    await frame();
    const s = World.stats(),
      now = performance.now();
    if (s.pending === 0 && s.ready + s.mislukt === s.tiles) calmSince ||= now;
    else calmSince = 0;
    if (calmSince && now - calmSince > 600 && now - t0 > 1200) break; // 0,6 s niets meer te laden
  }
  const loadMs = Math.round(performance.now() - t0);
  await wait(500);
  return { loadMs, timeout: loadMs >= 15000 };
}

// beeldsnelheid over 2 s meten
async function measure() {
  const dts = [];
  let last = performance.now();
  const end = last + 2000;
  while (performance.now() < end) {
    await frame();
    const now = performance.now();
    dts.push(now - last);
    last = now;
  }
  dts.sort((a, b) => a - b);
  const avg = dts.reduce((a, b) => a + b, 0) / dts.length;
  return {
    fps: +(1000 / avg).toFixed(1),
    ms_p50: +dts[Math.floor(dts.length * 0.5)].toFixed(1),
    ms_p95: +dts[Math.floor(dts.length * 0.95)].toFixed(1),
    ms_max: +dts[dts.length - 1].toFixed(1),
  };
}

/**
 * Een stukje echt rijden, 32 km/u, precies zoals tijdens een rit: met de gekozen grens (30 of 60 beelden) en de
 * automatische kwaliteit. Hier telt elk beeld dat echt getekend is, niet elk schermbeeld: bij 30 op een scherm van 60 slaat
 * de lus er steeds een over. Laden van nieuwe stukken en verkeer tellen mee.
 */
async function rijden(World, D, d, eind, sec = 8) {
  const dts = [];
  World.voluit(false);
  await wait(300);
  const t0 = performance.now();
  let last = 0,
    teller = World.getekend(),
    nu = t0,
    cpu = 0,
    n = 0,
    botsing = 0;
  D.tempo = 8.9; // m/s
  while (nu - t0 < sec * 1000) {
    await frame();
    nu = performance.now();
    World.state.d = D.d = Math.min(eind, d + ((nu - t0) / 1000) * D.tempo);
    const g = World.getekend();
    if (g === teller) continue;
    teller = g;
    if (last) dts.push(nu - last);
    last = nu;
    if (dts.length % 15 === 0) {
      const s = World.stats();
      cpu += s.cpu || 0;
      botsing += s.botsingen ? 1 : 0;
      n++;
    }
  }
  D.tempo = 0;
  const s = World.stats();
  World.voluit(true);
  return {
    ...ritme(dts, s.doel),
    scherpte: +(+s.schaal).toFixed(2),
    processor_ms: +(cpu / Math.max(1, n)).toFixed(1),
    verkeer_door_elkaar: +(botsing / Math.max(1, n)).toFixed(2), // deel van de tijd
  };
}
/** Hoe gelijkmatig kwamen de beelden? dts = tijd tussen twee getekende beelden (ms), doel = beelden per seconde. */
export function ritme(dts, doel) {
  if (!dts.length) return { doel: Math.round(doel), fps: 0, ms_p95: 0, ms_max: 0, op_tijd: 0, haperingen: 0 };
  const rij = [...dts].sort((a, b) => a - b),
    som = l => l.reduce((a, b) => a + b, 0),
    stap = 1000 / doel;
  return {
    doel: Math.round(doel), // waar de app zelf naar streeft
    fps: +((1000 * dts.length) / som(dts)).toFixed(1),
    ms_p95: +rij[Math.floor(rij.length * 0.95)].toFixed(1),
    ms_max: +rij.at(-1).toFixed(1),
    // deel van de tijd zonder vertraging. Niet het deel van de beelden: één beeld van een seconde telt dan bijna niet mee
    op_tijd: +(som(dts.filter(t => t < stap * 1.3)) / som(dts)).toFixed(2),
    haperingen: dts.filter(t => t > Math.max(50, stap * 1.8)).length, // beelden die duidelijk te lang stonden
  };
}
/** Helderheid en scherpte van een beeld, om zwarte, lege of wazige beelden vanzelf te vinden. */
function beeldmaat(c) {
  const k = document.createElement('canvas');
  k.width = 320;
  k.height = 180;
  const x = k.getContext('2d', { willReadFrequently: true });
  x.drawImage(c, 0, 0, 320, 180);
  const p = x.getImageData(0, 0, 320, 180).data;
  let som = 0,
    rand = 0,
    n = 0;
  for (let j = 60; j < 179; j++)
    for (let i = 0; i < 319; i++) {
      const o = (j * 320 + i) * 4,
        a = p[o + 1],
        b = p[o + 5],
        d = p[o + 1281];
      som += a;
      rand += Math.abs(a - b) + Math.abs(a - d);
      n++;
    }
  return { licht: Math.round(som / n), detail: +(rand / n).toFixed(1) };
}
/** Wat valt er aan dit punt vanzelf op? Dezelfde lijst komt bovenaan in LEESMIJ.md. */
export function verdacht(p) {
  const uit = [],
    weg = blocked(p.peiling);
  // gemeten zonder grens; op een laptop die voor 30 gaat, is 40 ruim genoeg
  const doel = p.doel || 60;
  if (p.beeld.fps < doel * 0.84) uit.push(`${p.beeld.fps} beelden per seconde, doel ${Math.round(doel)}`);
  if (p.beeld.ms_p95 > 1920 / doel) uit.push(`trage beelden (${p.beeld.ms_p95} ms)`);
  if (p.rijden?.op_tijd < 0.9)
    uit.push(
      `tijdens het rijden ${p.rijden.fps} van de ${p.rijden.doel} beelden per seconde, ${Math.round(p.rijden.op_tijd * 100)}% van de tijd op tempo`
    );
  if (p.rijden?.haperingen > 3) uit.push(`${p.rijden.haperingen} haperingen in 8 seconden rijden`);
  if (p.rijden?.verkeer_door_elkaar > 0) uit.push('verkeer rijdt door elkaar');
  if (p.schaal < 0.8) uit.push(`beeld op ${Math.round(p.schaal * 100)}% scherpte`);
  if (p.laden_te_lang) uit.push('laden duurt meer dan 15 seconden');
  if (weg) uit.push(`iets op de weg (${weg})`);
  if (p.fouten.length) uit.push(`${p.fouten.length} foutmelding${p.fouten.length > 1 ? 'en' : ''}`);
  if (p.maat && (p.maat.licht < 18 || p.maat.licht > 238)) uit.push('beeld bijna zwart of wit');
  if (p.maat && p.maat.detail < 2.2) uit.push('beeld zonder details');
  const v = p.vorige;
  if (v && p.beeld.fps < v.fps * 0.85) uit.push(`was ${v.fps} beelden per seconde in versie ${v.versie}`);
  return uit;
}

function latLon(W, p) {
  const o = W.origin || { lat: 0, lon: 0 };
  return [
    +(o.lat - ((p.z / 6371000) * 180) / Math.PI).toFixed(5),
    +(o.lon + ((p.x / (6371000 * Math.cos((o.lat * Math.PI) / 180))) * 180) / Math.PI).toFixed(5),
  ];
}

/** Toont of vervangt het venster midden in beeld tijdens een controleronde. */
function overlay(html) {
  let el = document.getElementById('tourBox');
  if (!el) {
    el = document.createElement('div');
    el.id = 'tourBox';
    el.style.cssText =
      'position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);z-index:99;max-width:560px;padding:18px 22px;' +
      'background:#111c;color:#fff;border-radius:12px;font:15px/1.45 system-ui;backdrop-filter:blur(6px)';
    document.body.append(el);
  }
  el.innerHTML = html;
  return el;
}

let running = false;

/**
 * Start de controleronde. ctx: { World, R, D, gradeAt, cornerCap, stops, version, setDemoText, toast }.
 * auto: { meest, ronde, slug, poging } als er niemand bij zit (testronde.js). Dan komt er geen beoordeling aan het eind, een fout gaat naar wie
 * het vroeg, en de uitkomst is { run, stop }.
 */
export async function runTour(ctx, extraKm = [], auto = null) {
  if (running) return;
  running = true;
  const { World, R, D } = ctx,
    W = R.W;
  let stop = false;
  const onKey = e => {
    if (e.key !== 'Escape') return;
    stop = true;
    e.stopImmediatePropagation(); // geen pauzemenu tijdens de ronde
  };
  window.addEventListener('keydown', onKey, true);
  // fouten en waarschuwingen tijdens de ronde opvangen
  const errs = [];
  const cErr = console.error,
    cWarn = console.warn;
  console.error = (...a) => (errs.push('fout: ' + a.map(String).join(' ').slice(0, 300)), cErr(...a));
  console.warn = (...a) => (errs.push('waarschuwing: ' + a.map(String).join(' ').slice(0, 300)), cWarn(...a));
  const onErr = e => errs.push('fout: ' + (e.message || e.reason || e).toString().slice(0, 300));
  window.addEventListener('error', onErr);
  window.addEventListener('unhandledrejection', onErr);

  const base = World.info();
  const points = pickPoints(ctx, extraKm, auto?.meest);
  const log = {
    soort: 'Garagefiets controleronde',
    versie: ctx.version(),
    datum: new Date().toLocaleString('sv-SE'), // plaatselijke tijd
    route: { slug: R.slug, naam: R.naam || R.slug, lengte_m: Math.round(W.length) },
    wereld: base,
    systeem: {
      renderer: World.stats().backend,
      beeld: World.stats().beeld,
      gpu: World.stats().gpu,
      profiel: World.stats().profiel,
      browser: navigator.userAgent,
      scherm: [screen.width, screen.height, devicePixelRatio],
    },
    instellingen: Object.fromEntries(
      Object.keys(localStorage)
        .filter(k => k.startsWith('gf3d.') && !PRIVE.includes(k.slice(5)))
        .map(k => [k, localStorage.getItem(k)])
    ),
    punten: [],
    fouten_zonder_punt: [],
    oordeel: [],
  };
  const klein = [];
  let run, vorige, sheet, sctx;
  try {
    ({ run, vorige } = await post('/api3d/controle/start', {
      slug: R.slug || 'route',
      systeem: log.systeem,
      testronde: auto && { ronde: auto.ronde, slug: auto.slug, poging: auto.poging },
    }));
    const cols = 6,
      rows = Math.ceil(points.length / cols);
    sheet = document.createElement('canvas');
    sheet.width = cols * THUMB[0];
    sheet.height = rows * (THUMB[1] + 22);
    sctx = sheet.getContext('2d');
    sctx.fillStyle = '#222';
    sctx.fillRect(0, 0, sheet.width, sheet.height);
    sctx.font = '14px system-ui';
    log.vorige_versie = vorige?.versie || null;
    // vijf plekken, verdeeld over de route, waar we een stukje rijden
    const rij = new Set(
      [0.08, 0.28, 0.5, 0.72, 0.92].map(f => Math.min(points.length - 1, Math.round(f * points.length)))
    );
    let keer = 0;
    D.hold = true;
    World.voluit(true); // een grens van 30 beelden zegt niets over wat de computer kan
    errs.length = 0;
    for (let i = 0; i < points.length && !stop; i++) {
      const p = points[i],
        nr = String(i + 1).padStart(2, '0');
      ctx.setDemoText(
        `CONTROLERONDE ${i + 1} van ${points.length}, km ${(p.d / 1000).toFixed(2).replace('.', ',')}. Stoppen met Esc`
      );
      World.setLight(p.light || base.light);
      World.setCamera(p.cam ?? base.cam);
      World.setLook(0);
      World.state.d = D.d = p.d;
      R.pw = [];
      const ld = await settle(World);
      const fr = await measure();
      const st = World.stats(),
        pos = World.posAt(p.d),
        files = [];
      let maat = null;
      for (const v of p.views) {
        World.setLook(v === 'links' ? -SIDE : v === 'rechts' ? SIDE : 0);
        for (let k = 0; k < 4; k++) await frame();
        await wait(150);
        const { url, img } = await scaleJpeg(World.snapshot(), SHOT_W);
        const name = `${nr}-${v}.jpg`;
        await post(`/api3d/controle/${run}/shot`, { name, data: url });
        files.push(name);
        if (v === 'vooruit') {
          maat = beeldmaat(img);
          klein[i] = img.toDataURL('image/jpeg', 0.7);
          const x = (i % cols) * THUMB[0],
            y = Math.floor(i / cols) * (THUMB[1] + 22);
          sctx.drawImage(img, x, y, THUMB[0], THUMB[1]);
          sctx.fillStyle = '#fff';
          sctx.fillText(`${nr}  km ${(p.d / 1000).toFixed(3)}  ${fr.fps} fps`, x + 6, y + THUMB[1] + 16);
        }
      }
      World.setLook(0);
      let peiling = null;
      try {
        peiling = World.probe(p.d);
      } catch (e) {
        peiling = { fout: String(e).slice(0, 120) };
      }
      const naar = rij.has(i) && !stop ? await rijden(World, D, p.d, W.length - 5) : null;
      let zwaar = null;
      if (rij.has(i) && World.meting)
        try {
          zwaar = await World.meting(8, 12);
        } catch (e) {
          zwaar = { fout: String(e).slice(0, 120) };
        }
      let kosten = null;
      if (rij.has(i) && World.kosten && !stop)
        try {
          ctx.setDemoText('CONTROLERONDE, onderdelen meten. Het beeld verspringt even; dat hoort zo');
          kosten = await World.kosten(undefined, keer++ % 2 === 1); // om en om van voor naar achter
        } catch (e) {
          kosten = { fout: String(e).slice(0, 120) };
        }
      const oud = vorige?.punten?.find(q => Math.abs(q[0] - p.d / 1000) < 0.03);
      const wi = W.road.width[Math.min(W.road.width.length - 1, Math.floor(p.d / 20))];
      log.punten.push({
        nr: i + 1,
        km: +(p.d / 1000).toFixed(3),
        waarom: p.why,
        positie: latLon(W, pos),
        xyz: [+pos.x.toFixed(1), +pos.y.toFixed(1), +pos.z.toFixed(1)],
        richting_graden: Math.round(((pos.h * 180) / Math.PI + 360) % 360),
        helling_pct: +(ctx.gradeAt(p.d) * 100).toFixed(1),
        bocht_max_kmu: Math.round(Math.min(99, ctx.cornerCap(p.d) * 3.6)),
        wegbreedte_m: wi,
        bebouwd: !!W.road.urban?.[Math.floor(p.d / 20)],
        licht: p.light || base.light,
        camera_m: p.cam ?? base.cam,
        laden_ms: ld.loadMs,
        laden_te_lang: ld.timeout,
        beeld: fr, // zonder grens: wat de computer kan
        doel: st.doel, // waar de app tijdens een rit naar streeft
        trager_gezet: st.stappen, // wat de automatische kwaliteit tot nu toe heeft weggehaald
        tegels: { klaar: st.ready, totaal: st.tiles, bezig: st.pending },
        zicht_m: Math.round(st.drawDist),
        // in het nieuwe beeld is schaal een deel van het venster, in het klassieke beeld zijn ze allebei hetzelfde getal
        resolutie: +(st.pixelRatio === st.schaal ? st.schaal : st.pixelRatio * st.schaal).toFixed(2),
        schaal: +(+st.schaal).toFixed(2), // wat de regelaar van de scherpte overlaat
        processor_ms: st.cpu == null ? null : +st.cpu.toFixed(1), // rekentijd per beeld; boven 16 is de processor de rem
        rijden: naar, // 8 seconden rijden met de gewone instellingen
        zwaar, // tekenopdrachten en driehoeken per onderdeel
        kosten, // milliseconden per beeld, steeds zonder één onderdeel
        maat,
        vorige: oud ? { versie: vorige.versie, fps: oud[1], ms_p95: oud[2] } : null,
        schaduw: st.shadows,
        draw_calls: st.calls,
        driehoeken_m: +(st.tris / 1e6).toFixed(2),
        peiling, // wat ligt er onder/naast de weg (zijafstand m -> [[onderdeel, hoogte t.o.v. wegdek]])
        fouten: errs.splice(0),
        bestanden: files,
      });
    }
    World.setLight(base.light);
    World.setCamera(base.cam);
    await post(`/api3d/controle/${run}/shot`, { name: 'overzicht.jpg', data: sheet.toDataURL('image/jpeg', 0.85) });
    log.afgebroken = stop;
    log.verdacht = log.punten.map(p => [p.nr, verdacht(p)]).filter(q => q[1].length);
    const res = await post(`/api3d/controle/${run}/done`, { log, text: summary(log) });
    if (auto) return { run, stop };
    // beoordelen: de zip staat er al; met opmerkingen erbij wordt hij opnieuw gemaakt
    toon({
      kop: `Controleronde klaar${stop ? ', eerder gestopt' : ''}`,
      uitleg: `${log.punten.length} plekken. Tik op een beeld dat niet goed is en kies wat eraan mankeert. Ook handig: tik aan wat juist mooi is.`,
      knop: 'Maak zipbestand',
      items: log.punten.map((p, i) => ({
        id: p.nr,
        url: klein[i],
        kop: `${p.nr}. Km ${p.km.toFixed(2).replace('.', ',')}, ${p.waarom[0]}`,
        let_op: verdacht(p).join(', '),
        soort: [],
      })),
      klaar: async items => {
        log.oordeel = items
          .filter(q => q.soort.length || q.tekst)
          .map(q => ({ nr: q.id, soort: q.soort, tekst: q.tekst }));
        return post(`/api3d/controle/${run}/done`, { log, text: summary(log) });
      },
      map: () => post(`/api3d/controle/${run}/open`, {}).catch(e => ctx.toast(e.message)),
    });
    ctx.toast(`Alles staat al in ${res.zip}`);
  } catch (e) {
    if (auto) throw e;
    overlay(
      `<b>Controleronde mislukt</b><br>${String(e.message || e).slice(0, 300)}<br><br><button class="b" onclick="this.parentNode.remove()">Sluiten</button>`
    );
  } finally {
    D.hold = false;
    D.tempo = 0;
    World.setLook(0);
    console.error = cErr;
    console.warn = cWarn;
    window.removeEventListener('error', onErr);
    window.removeEventListener('unhandledrejection', onErr);
    window.removeEventListener('keydown', onKey, true);
    ctx.setDemoText(null);
    World.voluit(false);
    running = false;
  }
}

// ligt er iets anders dan wegdek bovenop de weg (midden en ±1 m)? -> korte omschrijving, anders ''
function blocked(pe) {
  if (!pe?.raak) return '';
  const bad = [];
  for (const off of ['-1', '0', '1']) {
    const top = pe.raak[off]?.find(([n]) => !/rider|fiets|renner|bike/i.test(n));
    if (top && !/weg-route|roads/.test(top[0]) && top[1] > -0.05) bad.push(`${off} m: ${top[0]} (${top[1]} m)`);
    else if (!pe.raak[off]?.some(([n]) => /weg-route|roads/.test(n))) bad.push(`${off} m: geen wegdek`);
  }
  return bad.join('; ');
}

/** Tabel met de stukjes rijden. */
export function rijTabel(P) {
  const rijen = P.filter(p => p.rijden).map(({ nr, rijden: r, trager_gezet: t }) => {
    const deel = Math.round(r.op_tijd * 100);
    return `| ${nr} | ${r.fps} van ${r.doel} | ${deel}% | ${r.haperingen} | ${r.ms_max} ms | ${Math.round(r.scherpte * 100)}% | ${r.processor_ms} ms | ${t?.join(', ') || 'niets'} |`;
  });
  return `| Punt | Beelden per seconde | Deel van de tijd op tempo | Haperingen | Langste | Scherpte | Processor | Trager gezet |\n|---|---|---|---|---|---|---|---|\n${rijen.join('\n')}`;
}
/** Tabel: wat scheelt het per beeld als je één onderdeel weglaat? Gemiddeld over de gemeten punten. */
export function kostenTabel(P) {
  const K = P.map(p => p.kosten).filter(k => k?.zonder);
  if (!K.length) return '';
  const gem = f => K.reduce((q, k) => q + (f(k) || 0), 0) / K.length,
    heel = gem(k => (k.alles + k.na) / 2),
    rijen = K[0].zonder
      .map(({ wat }) => [wat, gem(k => k.zonder.find(z => z.wat === wat)?.scheelt)])
      .sort((a, b) => b[1] - a[1])
      .map(([wat, ms]) => `| ${wat} | ${ms.toFixed(1)} ms | ${Math.round((100 * ms) / heel)}% |`);
  return `## Wat kost het meeste?

Een heel beeld kost hier gemiddeld ${heel.toFixed(1)} ms. Voor 30 beelden per seconde mag dat 33 ms zijn, voor 60 beelden 16 ms. De tabel laat zien hoeveel het scheelt als je één onderdeel overslaat; de getallen tellen niet op. De tijd is van processor en videokaart samen, en er wordt op elk beeld gewacht. Gebruik hem dus om grote verschillen te vinden: 4 ms hier is niet precies 4 ms tijdens een rit.

| Zonder | Scheelt | Deel |
|---|---|---|
${rijen.join('\n')}`;
}

// leesbare samenvatting (LEESMIJ.md in de map)
function summary(log) {
  const P = log.punten,
    fps = P.map(p => p.beeld.fps).sort((a, b) => a - b);
  const w = log.wereld,
    s = log.systeem;
  const rows = P.map(
    p =>
      `| ${p.nr} | ${p.km.toFixed(3)} | ${p.waarom.join('; ')} | ${p.helling_pct}% | ${p.beeld.fps} / ${p.beeld.ms_p95} ms | ${(p.laden_ms / 1000).toFixed(1)} s${p.laden_te_lang ? ' ⚠' : ''} | ${p.fouten.length || ''} | ${blocked(p.peiling) ? '⚠ ' + blocked(p.peiling) : 'vrij'} | ${p.bestanden.join(', ')} |`
  );
  const slow = [...P].sort((a, b) => a.beeld.fps - b.beeld.fps).slice(0, 3);
  const opvallend = P.map(p => [p.nr, verdacht(p)])
    .filter(q => q[1].length)
    .map(([nr, w]) => `- punt ${nr}: ${w.join(', ')}`);
  const errs = P.flatMap(p => p.fouten.map(f => `- punt ${p.nr}: ${f}`));
  return `# Controleronde ${log.route.naam}

- Garagefiets ${log.versie}, ${log.datum.slice(0, 16).replace('T', ' ')}${log.afgebroken ? ', **afgebroken**' : ''}
- Route: ${log.route.slug}, ${(log.route.lengte_m / 1000).toFixed(2)} km
- Wereld gebouwd met: ${w.built?.app || 'ouder dan 12.10'}, verre bergen: ${w.far ? 'ja' : 'nee'}, luchtbeeld op bergen: ${w.far_ortho ? 'ja' : 'nee'}
- Weergave: ${s.renderer}, ${s.gpu}, canvas ${w.canvas?.join('×')}, licht ${w.light}, weer ${w.weather}, camera ${w.cam} m
- Wat de computer kan (zonder grens): laagste ${fps[0]} fps, mediaan ${fps[Math.floor(fps.length / 2)]} fps, traagst: ${slow.map(p => `punt ${p.nr} (${p.beeld.fps})`).join(', ')}
- Fouten in de console: ${errs.length || 'geen'}

${opvallend.length ? `## Valt vanzelf op\n\n${opvallend.join('\n')}\n` : ''}
${log.oordeel.length ? `## Oordeel van de gebruiker\n\n${log.oordeel.map(o => `- **punt ${o.nr}**: ${[...o.soort, o.tekst].filter(Boolean).join('; ')}`).join('\n')}\n` : ''}
## Zoals tijdens een rit

Steeds 8 seconden rijden met 32 km/u, met de gewone grens en de automatische kwaliteit.

${rijTabel(P)}

${kostenTabel(P)}

## Alle plekken

\`overzicht.jpg\` toont alle plekken in één beeld. Per plek staat \`NN-vooruit.jpg\` in de map, op uitzichtpunten ook \`-links\` en \`-rechts\`. Alle meetwaarden staan in \`logboek.json\`.

| Nr | km | Waarom | Helling | fps / p95 | Laden | Fouten | Weg (peiling) | Bestanden |
|---|---|---|---|---|---|---|---|---|
${rows.join('\n')}
${errs.length ? '\n## Fouten\n\n' + errs.join('\n') + '\n' : ''}
`;
}
