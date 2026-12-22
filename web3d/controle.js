// Controleronde: rijdt in de demo automatisch langs relevante plekken van de route, maakt daar screenshots
// (vooruit en soms naar links en rechts), meet laadtijd en beeldsnelheid en houdt een logboek bij.
// Alles komt via app3d/controle.py in <bibliotheek>/controle/<route>-<datum-tijd>/ en als zip ernaast,
// zodat de gebruiker één bestand kan doorsturen ter beoordeling.
//
// Plekken: start en einde, een vaste afstand (route/30, tussen 250 en 1000 m), de scherpste bochten,
// de steilste stukken, het hoogste punt, bij Domaso de 20 fotopunten, en eigen km-posities van de gebruiker.

const SIDE = 1.2; // rad (≈ 70°) voor links/rechts kijken
const SHOT_W = 1600; // breedte van de bewaarde screenshots (px)
const THUMB = [320, 180]; // miniaturen op het overzichtsblad

const wait = ms => new Promise(r => setTimeout(r, ms));
const frame = () => new Promise(r => requestAnimationFrame(r));

function pickPoints(ctx, extraKm) {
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
  // hooguit 60 plekken: dan vallen eerst vaste-afstandpunten af
  while (out.length > 60) {
    const i = out.findIndex((p, k) => p.filler && k % 2);
    out.splice(i < 0 ? out.findIndex(p => p.filler) : i, 1);
    if (!out.some(p => p.filler)) break;
  }
  return out;
}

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
    if (s.pending === 0 && s.ready === s.tiles) calmSince ||= now;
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

function latLon(W, p) {
  const o = W.origin || { lat: 0, lon: 0 };
  return [
    +(o.lat - ((p.z / 6371000) * 180) / Math.PI).toFixed(5),
    +(o.lon + ((p.x / (6371000 * Math.cos((o.lat * Math.PI) / 180))) * 180) / Math.PI).toFixed(5),
  ];
}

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

/** Start de controleronde. ctx: { World, R, D, gradeAt, cornerCap, stops, version, setDemoText, toast }. */
export async function runTour(ctx, extraKm = []) {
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
  const points = pickPoints(ctx, extraKm);
  const log = {
    soort: 'Garagefiets controleronde',
    versie: ctx.version(),
    datum: new Date().toISOString(),
    route: { slug: R.slug, naam: R.meta?.name || R.slug, lengte_m: Math.round(W.length) },
    wereld: base,
    systeem: {
      renderer: World.stats().backend,
      beeld: World.stats().beeld,
      gpu: World.stats().gpu,
      browser: navigator.userAgent,
      scherm: [screen.width, screen.height, devicePixelRatio],
    },
    instellingen: Object.fromEntries(
      Object.keys(localStorage)
        .filter(k => k.startsWith('gf3d.'))
        .map(k => [k, localStorage.getItem(k)])
    ),
    punten: [],
    fouten_zonder_punt: [],
  };
  let run, sheet, sctx;
  try {
    ({ run } = await post('/api3d/controle/start', { slug: R.slug || 'route' }));
    const cols = 6,
      rows = Math.ceil(points.length / cols);
    sheet = document.createElement('canvas');
    sheet.width = cols * THUMB[0];
    sheet.height = rows * (THUMB[1] + 22);
    sctx = sheet.getContext('2d');
    sctx.fillStyle = '#222';
    sctx.fillRect(0, 0, sheet.width, sheet.height);
    sctx.font = '14px system-ui';
    D.hold = true;
    errs.length = 0;
    for (let i = 0; i < points.length && !stop; i++) {
      const p = points[i],
        nr = String(i + 1).padStart(2, '0');
      ctx.setDemoText(`CONTROLERONDE ${i + 1}/${points.length} · ${(p.d / 1000).toFixed(3)} km · Esc = stoppen`);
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
      for (const v of p.views) {
        World.setLook(v === 'links' ? -SIDE : v === 'rechts' ? SIDE : 0);
        for (let k = 0; k < 4; k++) await frame();
        await wait(150);
        const { url, img } = await scaleJpeg(World.snapshot(), SHOT_W);
        const name = `${nr}-${v}.jpg`;
        await post(`/api3d/controle/${run}/shot`, { name, data: url });
        files.push(name);
        if (v === 'vooruit') {
          const x = (i % cols) * THUMB[0],
            y = Math.floor(i / cols) * (THUMB[1] + 22);
          sctx.drawImage(img, x, y, THUMB[0], THUMB[1]);
          sctx.fillStyle = '#fff';
          sctx.fillText(`${nr} · ${(p.d / 1000).toFixed(3)} km · ${fr.fps} fps`, x + 6, y + THUMB[1] + 16);
        }
      }
      World.setLook(0);
      let peiling = null;
      try {
        peiling = World.probe(p.d);
      } catch (e) {
        peiling = { fout: String(e).slice(0, 120) };
      }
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
        beeld: fr,
        tegels: { klaar: st.ready, totaal: st.tiles, bezig: st.pending },
        zicht_m: Math.round(st.drawDist),
        resolutie: st.pixelRatio,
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
    const res = await post(`/api3d/controle/${run}/done`, { log, text: summary(log) });
    const box = overlay(
      `<b>Controleronde klaar${stop ? ' (afgebroken)' : ''}</b><br>${log.punten.length} plekken, ${res.mb} MB.<br>` +
        `<span style="opacity:.8;word-break:break-all">${res.zip}</span><br><br>` +
        `Stuur dit zip-bestand met je opmerkingen (noem de nummers) om het te laten verbeteren.<br><br>` +
        `<button class="b p" id="tourOpen">Map openen</button> <button class="b" id="tourClose">Sluiten</button>`
    );
    box.querySelector('#tourOpen').onclick = () =>
      post(`/api3d/controle/${run}/open`, {}).catch(e => ctx.toast(e.message));
    box.querySelector('#tourClose').onclick = () => box.remove();
  } catch (e) {
    overlay(
      `<b>Controleronde mislukt</b><br>${String(e.message || e).slice(0, 300)}<br><br><button class="b" onclick="this.parentNode.remove()">Sluiten</button>`
    );
  } finally {
    D.hold = false;
    World.setLook(0);
    console.error = cErr;
    console.warn = cWarn;
    window.removeEventListener('error', onErr);
    window.removeEventListener('unhandledrejection', onErr);
    window.removeEventListener('keydown', onKey, true);
    ctx.setDemoText(null);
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
  const errs = P.flatMap(p => p.fouten.map(f => `- punt ${p.nr}: ${f}`));
  return `# Controleronde ${log.route.naam}

- Garagefiets ${log.versie} · ${log.datum.slice(0, 16).replace('T', ' ')}${log.afgebroken ? ' · **afgebroken**' : ''}
- Route: ${log.route.slug}, ${(log.route.lengte_m / 1000).toFixed(2)} km
- Wereld gebouwd met: ${w.built?.app || 'ouder dan 12.10'} · verre bergen: ${w.far ? 'ja' : 'nee'} · luchtbeeld op bergen: ${w.far_ortho ? 'ja' : 'nee'}
- Weergave: ${s.renderer} · ${s.gpu} · canvas ${w.canvas?.join('×')} · licht ${w.light} · weer ${w.weather} · camera ${w.cam} m
- Beeldsnelheid: laagste ${fps[0]} fps, mediaan ${fps[Math.floor(fps.length / 2)]} fps · traagst: ${slow.map(p => `punt ${p.nr} (${p.beeld.fps})`).join(', ')}
- Fouten in de console: ${errs.length || 'geen'}

\`overzicht.jpg\` toont alle plekken in één beeld. Per plek staat \`NN-vooruit.jpg\` in de map, op uitzichtpunten ook \`-links\` en \`-rechts\`. Alle meetwaarden staan in \`logboek.json\`.

| Nr | km | Waarom | Helling | fps / p95 | Laden | Fouten | Weg (peiling) | Bestanden |
|---|---|---|---|---|---|---|---|---|
${rows.join('\n')}
${errs.length ? '\n## Fouten\n\n' + errs.join('\n') + '\n' : ''}
## Opmerkingen van de gebruiker

(Schrijf hier per nummer wat je opvalt, of zet het in je bericht.)
`;
}
