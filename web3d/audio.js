// Geluid, volledig gesynthetiseerd met Web Audio (geen geluidsbestanden nodig):
// windgeruis op je luchtsnelheid, banden op het wegdek (asfalt sist, grind knispert,
// kasseien dreunen), freewheel-tikken als je niet trapt, en vogels in het bos.
window.Sound = (() => {
  let ctx = null,
    master,
    wind,
    windF,
    tyre,
    tyreF,
    crunch,
    rumble,
    rumbleF,
    fw,
    fwG,
    enabled = true,
    volume = 0.6;
  let forest = 0,
    lastBird = 0,
    crunchTimer = 0;

  function noiseBuffer() {
    const b = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate),
      d = b.getChannelData(0);
    let last = 0;
    for (let i = 0; i < d.length; i++) {
      const w = Math.random() * 2 - 1;
      last = (last + 0.02 * w) / 1.02;
      d[i] = w * 0.5 + last * 3;
    }
    return b;
  }
  function noiseChain(filterType, freq, q) {
    const src = ctx.createBufferSource();
    src.buffer = NB;
    src.loop = true;
    src.loopStart = Math.random();
    src.start(0, Math.random() * 1.5);
    const f = ctx.createBiquadFilter();
    f.type = filterType;
    f.frequency.value = freq;
    f.Q.value = q;
    const g = ctx.createGain();
    g.gain.value = 0;
    src.connect(f).connect(g).connect(master);
    return [g, f];
  }
  let NB;
  function init() {
    if (ctx) {
      ctx.resume();
      return;
    }
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    master = ctx.createGain();
    master.gain.value = enabled ? volume : 0;
    master.connect(ctx.destination);
    NB = noiseBuffer();
    [wind, windF] = noiseChain('bandpass', 500, 0.6);
    [tyre, tyreF] = noiseChain('bandpass', 2500, 0.8);
    [crunch] = noiseChain('highpass', 1800, 0.7);
    [rumble, rumbleF] = noiseChain('lowpass', 110, 1.2);
    fw = ctx.createOscillator();
    fw.type = 'square';
    fw.frequency.value = 60;
    const hp = ctx.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.value = 2500;
    fwG = ctx.createGain();
    fwG.gain.value = 0;
    fw.connect(hp).connect(fwG).connect(master);
    fw.start();
  }
  const set = (p, v, tc = 0.15) => p.setTargetAtTime(v, ctx.currentTime, tc);

  function bird() {
    // kort fluitje: 2–4 tonen met frequentiezwaai
    const t0 = ctx.currentTime,
      base = 2200 + Math.random() * 2500,
      n = 2 + Math.floor(Math.random() * 3);
    const pan = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
    for (let k = 0; k < n; k++) {
      const o = ctx.createOscillator(),
        g = ctx.createGain(),
        t = t0 + k * (0.09 + Math.random() * 0.06);
      o.type = 'sine';
      o.frequency.setValueAtTime(base * (1 + 0.2 * Math.random()), t);
      o.frequency.exponentialRampToValueAtTime(base * (0.7 + Math.random() * 0.8), t + 0.07);
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(0.025, t + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.08);
      o.connect(g);
      if (pan) {
        pan.pan.value = Math.random() * 2 - 1;
        g.connect(pan).connect(master);
      } else g.connect(master);
      o.start(t);
      o.stop(t + 0.1);
    }
  }

  function update(s) {
    if (!ctx) return;
    const moving = s.running ? s.v : 0;
    const air = Math.max(0, moving + (s.wind?.on ? s.wind.head : 0));
    const cross = s.wind?.on ? s.wind.cross : 0;
    const va = Math.hypot(air, cross);
    // wind: luider en hoger bij meer luchtsnelheid, met wat 'vlagen' via de stoten
    set(wind.gain, Math.min(0.5, 0.0009 * va * va));
    set(windF.frequency, 250 + va * 55);
    // banden
    const r = s.surface?.rough || 0;
    set(tyre.gain, Math.min(0.12, moving * 0.007 * (1 - r * 0.5)));
    set(tyreF.frequency, 1800 + moving * 120);
    set(rumble.gain, Math.min(0.6, r * r * moving * 0.05));
    set(rumbleF.frequency, 70 + moving * 8);
    // grind: knisperen door de 'crunch' snel aan/uit te zetten
    const crunchAmt = r > 0.3 && r < 0.75 ? r * Math.min(1, moving / 6) : 0;
    clearInterval(crunchTimer);
    if (crunchAmt > 0)
      crunchTimer = setInterval(
        () => set(crunch.gain, Math.random() < 0.5 ? crunchAmt * 0.12 * Math.random() : 0, 0.01),
        35
      );
    else set(crunch.gain, 0);
    // freewheel: zoemend tikken bij niet trappen (24 pallen, 2,1 m omtrek)
    const coasting = moving > 1 && (s.power || 0) < 15 && (s.cadence || 0) < 20;
    set(fwG.gain, coasting ? 0.03 : 0, 0.05);
    fw.frequency.value = Math.max(10, (moving / 2.1) * 24);
    // vogels in bos en groen (beschuttingsdata), niet bij harde wind
    forest = s.env?.rough || 0;
    const now = performance.now();
    if (s.running && forest > 0.45 && va < 12 && now - lastBird > 900 && Math.random() < forest * 0.35) {
      lastBird = now;
      bird();
    }
  }
  function setEnabled(on) {
    enabled = on;
    if (ctx) set(master.gain, on ? volume : 0, 0.1);
  }
  function setVolume(v) {
    volume = v;
    if (ctx && enabled) set(master.gain, v, 0.1);
    return v;
  }
  function pause() {
    if (ctx) {
      clearInterval(crunchTimer);
      set(master.gain, 0, 0.2);
    }
  }
  function resume() {
    init();
    if (enabled) set(master.gain, volume, 0.3);
  }
  /** Tik bij het aftellen naar een blok; de laatste is hoger. */
  function tik(hoog) {
    if (!ctx || !enabled) return;
    const o = ctx.createOscillator(),
      g = ctx.createGain(),
      t = ctx.currentTime;
    o.frequency.value = hoog ? 1320 : 880;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.35, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, t + (hoog ? 0.45 : 0.16));
    o.connect(g).connect(master);
    o.start(t);
    o.stop(t + 0.5);
  }
  return { init, update, setEnabled, setVolume, pause, resume, tik };
})();
