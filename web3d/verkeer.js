// Verkeersregels (15.5): auto's en fietsers die afstand houden, inhalen als het kan, voorrang geven en afslaan.
// Alleen rekenwerk, zonder three.js: tests/verkeer.mjs rijdt er een half uur verkeer mee en zoekt botsingen.
//
// Een weggebruiker w rijdt op de route (w.d = plek in m, w.richting 1 = met de fietser mee, w.lat = zijafstand, rechts is
// plus) of over een baan: een lijn uit een zijstraat de route op ('op') of van de route een zijstraat in ('af').
// Voorrang volgt uit W.road.armen (app3d/zijwegen.py): 'zij' = haaientanden voor de zijstraat, 'hoofd' = de route moet
// wachten, 'gelijk' = rechts gaat voor. De fietser zelf kan niet remmen: voor hem stopt iedereen, ook wie voorrang heeft.

const REM = 2.6, // m/s2, rustig remmen
  GAS = 1.7,
  VAK = 1.8, // m tussen de neus van de auto en de rand van de kruisende weg
  UUR = 5.4; // s die inhalen duurt

/** Versnelling achter een voorganger (IDM): v eigen snelheid, wil gewenste, gat bumper tot bumper, dv naderingssnelheid. */
export function volg(v, wil, gat, dv) {
  const vrij = v > wil ? -REM * Math.min(1, (v - wil) / 2) : GAS * (1 - (v / Math.max(0.1, wil)) ** 4);
  if (gat === Infinity) return vrij;
  const s = 2 + Math.max(0, v * 1.15 + (v * dv) / (2 * Math.sqrt(GAS * REM)));
  return Math.min(vrij, GAS * (1 - (s / Math.max(0.3, gat)) ** 2));
}
/** Rijdt o nu op de verkeerde weghelft? */
const links = o => o.rol === 'auto' && !o.baan && (!!o.haalt || o.lat * o.richting < 0.2);
const lengte = p => {
  const s = [0];
  for (let i = 1; i < p.length; i++) s.push(s[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][2] - p[i - 1][2]));
  return s;
};
/** Punt en richting op `s` meter langs een baan. */
export function opBaan(b, s) {
  s = Math.max(0, Math.min(b.L, s));
  let i = 1,
    j = b.s.length - 1;
  while (i < j) {
    const m = (i + j) >> 1;
    if (b.s[m] < s) i = m + 1;
    else j = m;
  }
  const t = (s - b.s[i - 1]) / Math.max(1e-6, b.s[i] - b.s[i - 1]),
    p = b.p[i - 1],
    q = b.p[i];
  return [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t];
}

/** Zijstraten van een gebied op een trainingsrit zetten. `armen` hoort bij de bouwroute (rit.b), de rit rijdt daar kriskras door:
 *  een kruispunt kan vaker langskomen, andersom, of juist de weg zijn die je inslaat. */
export function armenOpRit(armen, rit) {
  const uit = [],
    n = rit.b.length,
    bij = new Map();
  for (let i = 0; i < n; i++) {
    const k = Math.round(rit.b[i] / 4);
    bij.has(k) ? bij.get(k).push(i) : bij.set(k, [i]);
  }
  const ver = (p, i) => Math.hypot(rit.x[i] - p[0], rit.z[i] - p[2]);
  for (const a of armen || []) {
    const k = Math.round(a.d / 4),
      keer = [k - 1, k, k + 1].flatMap(q => bij.get(q) || []).sort((p, q) => p - q);
    let vorig = -1e9;
    for (let q = 0; q < keer.length;) {
      // punten vlak achter elkaar zijn dezelfde keer
      let i = keer[q++];
      while (q < keer.length && keer[q] - keer[q - 1] < 8) {
        if (ver(a.p[0], keer[q]) < ver(a.p[0], i)) i = keer[q];
        q++;
      }
      if (i - vorig < 15) continue;
      const mee = Math.sign(rit.b[Math.min(n - 1, i + 3)] - rit.b[Math.max(0, i - 3)]) || 1,
        proef = [a.p[Math.min(a.p.length - 1, 4)], a.p[a.p.length - 1]];
      let zelf = false; // sla je hier zelf af, dan komt er geen auto uit
      for (let j = Math.max(0, i - 50); j < Math.min(n, i + 50) && !zelf; j++) zelf = proef.some(p => ver(p, j) < 4);
      vorig = i;
      if (!zelf) uit.push({ ...a, d: i * rit.step, k: a.k * mee });
    }
  }
  return uit.sort((a, b) => a.d - b.d);
}

/**
 * De verkeersregels: afstand houden, inhalen, voorrang geven en afslaan. Weet niets van three.js en is daardoor los
 * te testen.
 */
export class Verkeer {
  /** env: posAt(d) -> {x, y, z, h}, widthAt(d); lat(w, d) -> zijafstand van de eigen rijstrook of null */
  constructor(armen, L, env, lat, kans = Math.random) {
    Object.assign(this, { L, env, lat, kans });
    this.armen = (armen || [])
      .filter(a => a.p.length > 3 && a.d > 25 && a.d < L - 25)
      .map((a, id) => ({ ...a, id, half: a.w / 2 }));
  }
  /** Lijn door een zijstraat en de bocht. op: van de zijstraat de route op; richting = rijrichting op de route. */
  baan(arm, op, richting, w) {
    const { env } = this,
      n = arm.p.length,
      uit = [],
      strook = arm.w >= 4.4 ? Math.min(1.7, arm.w / 4) : 0;
    for (let i = 0; i < n; i++) {
      const a = arm.p[Math.max(0, i - 1)],
        b = arm.p[Math.min(n - 1, i + 1)],
        l = Math.hypot(b[0] - a[0], b[2] - a[2]) || 1,
        ux = (b[0] - a[0]) / l, // van de route af
        uz = (b[2] - a[2]) / l,
        k = op ? 1 : -1; // rechts houden: rechts van de rijrichting
      uit.push([arm.p[i][0] + uz * strook * k, arm.p[i][1], arm.p[i][2] - ux * strook * k]);
    }
    // het eerste stuk ligt nog in de ronding van het kruispunt: daar begint de bocht
    const r = 5 + arm.half * 0.6 + w.L * 0.28 + (arm.k === richting ? 0 : 1.5),
      eind = Math.max(3, Math.min(this.L - 3, arm.d + richting * r * (op ? 1 : -1))),
      lat = this.lat(w, eind);
    if (lat === null) return null;
    const p = env.posAt(eind),
      R = [p.x + Math.cos(p.h) * lat, p.y + 0.045, p.z + Math.sin(p.h) * lat],
      t = [Math.sin(p.h) * richting, -Math.cos(p.h) * richting],
      z = uit[0],
      z1 = uit[1],
      l = Math.hypot(z1[0] - z[0], z1[2] - z[2]) || 1,
      u = [(z[0] - z1[0]) / l, (z[2] - z1[2]) / l], // naar de route toe
      ver = Math.hypot(R[0] - z[0], R[2] - z[2]) * 0.42,
      A = [z[0], z[2]],
      B = [z[0] + u[0] * ver, z[2] + u[1] * ver],
      D = [R[0], R[2]],
      C = [R[0] - t[0] * ver * (op ? 1 : -1), R[2] - t[1] * ver * (op ? 1 : -1)],
      bocht = [];
    for (let i = 1; i <= 12; i++) {
      const q = i / 12,
        m = 1 - q,
        f = [m * m * m, 3 * m * m * q, 3 * m * q * q, q * q * q];
      bocht.push([
        f[0] * A[0] + f[1] * B[0] + f[2] * C[0] + f[3] * D[0],
        z[1] + (R[1] - z[1]) * (q * q * (3 - 2 * q)),
        f[0] * A[1] + f[1] * B[1] + f[2] * C[1] + f[3] * D[1],
      ]);
    }
    const lijn = op ? [...uit.reverse(), ...bocht] : [...bocht.reverse(), ...uit],
      s = lengte(lijn),
      inrit = s[n - 1]; // op: hier begint het kruisvlak
    return {
      arm,
      op,
      richting,
      p: lijn,
      s,
      L: s[s.length - 1],
      eind,
      // stoplijn voor het midden van de auto, en het stuk waarin hij het kruispunt bezet houdt
      stop: op ? inrit - VAK - w.L / 2 : 0,
      vrij: op ? s[s.length - 1] : s[12] + w.L / 2 + 1,
      door: false,
    };
  }
  /** Zet w in een zijstraat, op weg naar de route. Lukt dat niet, dan false. */
  uitZijstraat(w, d, wie) {
    const kan = this.armen.filter(
      a =>
        a.d > d + 45 &&
        a.d < d + 250 &&
        (w.B < 2.2 || a.w >= 6.4) &&
        !wie.some(o => o !== w && ((o.baan?.arm === a && (o.baan.op || a.w < 4.4)) || (a.w < 4.4 && o.gaat?.arm === a)))
    );
    if (!kan.length) return false;
    w.richting = this.kans() < 0.5 ? 1 : -1;
    const arm = kan[Math.floor(this.kans() * kan.length)],
      b = this.baan(arm, true, w.richting, w);
    if (!b) return false;
    w.baan = b;
    w.at = this.kans() * Math.max(0, b.stop - 25);
    w.d = b.eind - b.richting * (b.L - w.at); // denkbeeldige plek, voor wie naar w.d kijkt
    w.v = Math.min(w.v, 7);
    return true;
  }
  /** Is er op de route bij d plaats voor w? */
  ruimte(w, d, wie, me) {
    if (w.richting > 0 && Math.abs(d - me.d) < w.L / 2 + 9) return false;
    // niet middenin een inhaalmanoeuvre of vlak voor een kruispunt waar iemand rijdt
    if (
      wie.some(
        o => o !== w && o.aan && ((links(o) && Math.abs(o.d - d) < 130) || (o.baan && Math.abs(o.baan.arm.d - d) < 45))
      )
    )
      return false;
    return !wie.some(
      o =>
        o !== w &&
        o.aan &&
        o.rol !== 'loper' &&
        o.richting === w.richting &&
        Math.abs(this.op(o) - d) < (o.L + w.L) / 2 + 9
    );
  }
  /** Plek op de route die w inneemt; wie nog in de zijstraat staat of al weg is, telt niet mee (NaN). */
  op(o) {
    const b = o.baan;
    if (!b) return o.d;
    if (b.op) return b.door || o.at > b.stop + 1 ? b.eind - b.richting * (b.L - o.at) : NaN;
    return o.at < b.vrij ? b.eind + b.richting * Math.min(o.at, Math.abs(b.arm.d - b.eind)) : NaN;
  }
  /** Seconden tot o bij plek q is (negatief = er al voorbij); Infinity als hij er niet heen rijdt. */
  tot(o, q, marge) {
    const x = this.op(o);
    if (Number.isNaN(x)) return Infinity;
    const gat = (q - x) * o.richting;
    if (gat < -(o.L / 2 + marge)) return Infinity;
    return Math.max(0, gat - o.L / 2 - marge) / Math.max(1.5, o.v);
  }
  bezet(arm, w, wie) {
    return wie.some(o => {
      if (o === w || !o.aan || o.rol === 'loper') return false;
      const b = o.baan;
      if (b && Math.abs(b.arm.d - arm.d) < 14) return b.op ? b.door || o.at > b.stop + 0.8 : b.door && o.at < b.vrij;
      return false;
    });
  }
  /** Mag w vanuit de zijstraat de route op? */
  magOp(w, me, wie) {
    const b = w.baan,
      { arm } = b,
      rechtsaf = b.richting === arm.k,
      marge = arm.half + 2.5;
    if (this.tot(me, arm.d, marge + 4) < 6.5) return false; // de fietser gaat altijd voor
    if (me.d > arm.d && me.d < arm.d + 16 && b.richting > 0) return false; // en krijgt ruimte als hij net langs is
    if (this.bezet(arm, w, wie)) return false;
    const geduld = w.wacht > 9;
    for (const o of wie) {
      if (o === w || !o.aan || o.rol === 'loper') continue;
      const x = this.op(o);
      if (Number.isNaN(x)) continue;
      // plaats om in te voegen
      if (
        o.richting === b.richting &&
        (x - arm.d) * b.richting > -2 &&
        (x - b.eind) * b.richting < o.L / 2 + w.L / 2 + 5 &&
        o.rol === 'auto'
      )
        return false;
      const t = this.tot(o, arm.d, marge);
      if (t === Infinity) continue;
      const vanRechts = o.richting === -arm.k;
      if (t < 0.9) return false; // rijdt nu over het kruispunt of kan niet meer stoppen
      if (rechtsaf && o.richting !== b.richting && !links(o)) continue; // andere rijstrook
      if (arm.v === 'hoofd' || (arm.v === 'gelijk' && !vanRechts)) {
        if (t < (o.v * o.v) / (2 * REM) / Math.max(1.5, o.v) + 0.6) return false; // kan niet meer netjes stoppen
        continue;
      }
      if (t < (geduld ? 3.4 : 4.8)) return false;
    }
    return true;
  }
  /** Mag w van de route af de zijstraat in? */
  magAf(w, me, wie, zelf = w) {
    const b = w.baan,
      { arm } = b,
      rechtsaf = b.richting === arm.k;
    if (this.bezet(arm, zelf, wie)) return false;
    // de zijstraat moet vrij zijn, anders sta je stil op het kruispunt
    if (wie.some(o => o !== zelf && o.baan?.arm === arm && !o.baan.op && o.at < b.vrij + o.L / 2 + w.L / 2 + 3))
      return false;
    for (const o of [me, ...wie]) {
      if (o === zelf || !o.aan || o.rol === 'loper') continue;
      const x = this.op(o);
      if (Number.isNaN(x)) continue;
      if (rechtsaf) {
        // een fietser rechts naast of vlak achter je gaat rechtdoor
        if (o.richting !== w.richting || o.rol === 'auto') continue;
        const gat = (arm.d - x) * w.richting;
        if (gat > -4 && gat < 9 + o.v * 3) return false;
      } else {
        if (o.richting === w.richting) {
          if (o.rol !== 'auto' && Math.abs(x - arm.d) < 6) return false;
          continue;
        }
        if (this.tot(o, arm.d, arm.half + 2.5) < (o === me ? 6 : 4.6)) return false;
      }
    }
    return true;
  }
  /** Moet w op de route stoppen voor deze arm? */
  wachtVoor(w, arm, wie) {
    if (this.bezet(arm, w, wie)) return !wie.some(o => o.baan?.arm === arm && !o.baan.op && o.richting === w.richting); // wie voor je afslaat, volg je gewoon
    if (arm.v === 'zij' || (arm.v === 'gelijk' && arm.k !== w.richting) || w.wacht > 7) return false;
    return wie.some(o => {
      const b = o.baan;
      if (!o.aan || !b?.op || b.arm !== arm || b.door) return false;
      const rest = b.stop - o.at;
      return !o.geblokkeerd && rest < Math.max(2, o.v * 3);
    });
  }
  /** Is de andere rijstrook lang genoeg vrij om een fietser voorbij te gaan? */
  vrijbaan(w, me, wie, tijd = UUR + w.L / 5) {
    const x = w.d,
      nodig = 20 + w.L + Math.max(9, w.v) * tijd;
    for (const o of [me, ...wie]) {
      if (o === w || !o.aan || o.rol === 'loper') continue;
      const y = this.op(o);
      if (Number.isNaN(y)) continue;
      const gat = (y - x) * w.richting;
      if (o.richting !== w.richting && gat > -6 && gat < nodig + Math.max(o.v, 4) * tijd) return false;
    }
    // geen plaats om weer in te voegen
    if (
      wie.some(
        o =>
          o !== w &&
          o.aan &&
          o.rol === 'auto' &&
          o.richting === w.richting &&
          (this.op(o) - x) * w.richting > 0 &&
          (this.op(o) - x) * w.richting < 18 + (o.L + w.L) / 2 + w.L
      )
    )
      return false;
    // niet inhalen op een kruispunt waar iemand staat te wachten
    return !wie.some(
      o => o.aan && o.baan && (o.baan.arm.d - x) * w.richting > -4 && (o.baan.arm.d - x) * w.richting < nodig
    );
  }

  /** Eén stap van weggebruiker w. me = de fietser zelf {d, v, L, B, lat, richting: 1, rol: 'fietser', aan: true}. */
  stap(w, dt, me, wie, basis) {
    const auto = w.rol === 'auto',
      b = w.baan;
    let wil = basis,
      a = Infinity;
    const achter = (gat, v) => (a = Math.min(a, volg(w.v, wil, gat, w.v - v)));
    const stopBij = gat => gat > -1.5 && achter(Math.max(0.2, gat + 1.6), 0);
    if (b && !b.op && !b.door && w.richting > 0 && this.tot(me, b.arm.d, w.L) < 4) {
      w.baan = null; // wachten duurt te lang en de fietser komt eraan: rechtdoor
      return;
    }
    if (b) {
      // ---- over een baan: zijstraat en bocht
      wil = Math.min(wil, 7.5);
      const bocht = b.op ? [b.stop + w.L / 2, b.L] : [0, b.vrij - w.L / 2],
        rest = bocht[0] - w.at;
      if (w.at < bocht[1]) wil = Math.min(wil, Math.sqrt(4.2 * 4.2 + 2 * 1.8 * Math.max(0, rest)));
      if (!b.door) {
        const mag =
          Math.abs(b.stop - w.at) < Math.max(6, w.v * 1.6) && (b.op ? this.magOp(w, me, wie) : this.magAf(w, me, wie));
        w.geblokkeerd = !mag && w.v < 0.6;
        if (mag) b.door = true;
        else stopBij(b.stop - w.at);
      }
      for (const o of wie) {
        if (o === w || !o.aan || o.rol === 'loper') continue;
        if (o.baan?.arm === b.arm && o.baan.op === b.op && o.baan.richting === b.richting && o.at > w.at)
          achter(o.at - w.at - (o.L + w.L) / 2, o.v);
        else if (o.baan?.arm === b.arm && o.baan.op === b.op && o.at > w.at && o.at < Math.max(o.baan.stop + 2, 6))
          achter(o.at - w.at - (o.L + w.L) / 2, o.v);
        else if (!b.op && o.baan?.arm === b.arm && !o.baan.op && o.at > w.at)
          achter(o.at - w.at - (o.L + w.L) / 2, o.v);
        else if (b.op && b.door && o.richting === b.richting) {
          const gat = (this.op(o) - this.op(w)) * b.richting;
          if (gat > 0) achter(gat - (o.L + w.L) / 2, o.v);
        }
      }
      if (b.op && b.door && b.richting > 0) {
        const gat = me.d - this.op(w);
        if (gat > 0) achter(gat - (me.L + w.L) / 2, me.v);
      }
    } else {
      // ---- op de route: afstand houden en zo nodig inhalen
      let traag = null;
      const kijk = o => {
        if (o === w || !o.aan || o.rol === 'loper') return;
        const x = this.op(o);
        if (Number.isNaN(x)) return;
        const gat = (x - w.d) * w.richting,
          netto = gat - (o.L + w.L) / 2;
        if (o.richting !== w.richting) {
          // een tegenligger die nog aan jouw kant rijdt: remmen
          if (o !== me && !o.baan && gat > 0 && gat < 70 && Math.abs(o.lat - w.lat) < (o.B + w.B) / 2 + 0.1)
            achter(netto - 3, 0);
          return;
        }
        if (gat <= 0) return;
        if (o.rol === 'auto' && auto) return achter(netto, o.v);
        const naast = Math.abs((o.lat ?? 0) - w.lat) > (o.B + w.B) / 2 + 0.45;
        if (auto) {
          if (!naast) achter(netto, o.v);
          if (netto < 26 && (!traag || gat < traag.gat)) traag = { o, gat };
        } else if (!naast) achter(netto, o.v);
      };
      wie.forEach(kijk);
      kijk(me);
      if (auto) {
        if (
          !w.haalt &&
          traag &&
          traag.o.v < wil - 1 &&
          (traag.o === me || Math.abs(w.d - me.d) > (w.L + me.L) / 2 + 4) &&
          this.env.widthAt(w.d) > w.B + 2.9 &&
          this.vrijbaan(w, me, wie)
        )
          w.haalt = traag.o;
        if (w.haalt) {
          const o = w.haalt,
            voorbij = (w.d - this.op(o)) * w.richting;
          const klaar = !o.aan || Number.isNaN(voorbij) || voorbij > (w.L + o.L) / 2 + 3 + o.v * 0.4 || voorbij < -45,
            // nog niet ernaast en er komt toch iemand aan: weer erachter
            af = voorbij < -(w.L + o.L) / 2 - 1 && !this.vrijbaan(w, me, wie, 3.2);
          if (klaar || af) w.haalt = null;
          else wil = Math.max(wil, Math.min(14, o.v + 5));
        }
      }
      // ---- zelf afslaan: op tijd remmen als het nog niet kan
      if (w.gaat) {
        const rest = (w.gaat.eind - w.d) * w.richting;
        if (w.richting > 0 && this.tot(me, w.gaat.arm.d, w.L) < 4) w.gaat = null;
        else if (rest < 6 + (w.v * w.v) / (2 * REM)) {
          w.gaat.mag = this.magAf({ ...w, baan: w.gaat }, me, wie, w);
          if (!w.gaat.mag) stopBij(rest);
        }
      }
      // ---- kruispunten
      let moet = false;
      for (const arm of this.armen) {
        const ver = (arm.d - w.d) * w.richting - w.L / 2 - arm.half - 2;
        if (ver < -1 || ver > 12 + (w.v * w.v) / (2 * REM) + w.v) continue;
        if (this.wachtVoor(w, arm, wie)) {
          stopBij(ver);
          moet = moet || ver < 6;
        }
      }
      w.moet = moet;
      a = Math.min(a, volg(w.v, wil, Infinity, 0));
    }
    if (a === Infinity) a = volg(w.v, wil, Infinity, 0);
    w.v = Math.max(0, w.v + Math.max(-8, a) * dt);
    if (b && !b.door && b.stop - w.at < 0.3) w.v = 0;
    w.wacht = w.v < 0.4 ? (w.wacht || 0) + dt : w.v > 2 ? 0 : w.wacht || 0;
    // ---- vooruit
    if (!b) {
      w.d += w.v * w.richting * dt;
      if (auto && !w.haalt) this.afslaan(w, me, wie);
      if (!w.baan) this.opzij(w, dt, me, wie);
      return;
    }
    w.at += w.v * dt;
    w.d = b.op ? b.eind - b.richting * (b.L - w.at) : b.eind + b.richting * Math.min(w.at, Math.abs(b.arm.d - b.eind));
    if (w.at >= b.L - 0.05) {
      w.baan = null;
      if (b.op) {
        w.d = b.eind;
        w.lat = this.lat(w, w.d) ?? w.lat;
      } else w.klaar = true; // de zijstraat uit beeld in
    }
  }
  /** Zijafstand: eigen rijstrook, links bij het inhalen, en opzij voor de fietser als er een auto voor hem stilstaat. */
  opzij(w, dt, me, wie) {
    const eigen = this.lat(w, w.d);
    if (eigen === null) return;
    let doel = eigen;
    if (w.rol === 'auto') {
      const links_ = -w.richting * Math.max(w.B / 2 + 0.45, this.env.widthAt(w.d) / 2 - w.B / 2 - 0.35),
        naastMij = o => {
          const gat = (this.op(o) - w.d) * w.richting;
          return Math.abs(gat) < (o.L + w.L) / 2 + 2 && (o.lat - w.lat) * w.richting > 0;
        };
      const uit = links(w),
        gat = w.d - me.d,
        naast = (w.L + me.L) / 2 + 2.5,
        tegen = w.richting < 0 && gat > 0 && gat < 45; // de fietser komt eraan: terug naar de eigen kant
      if (
        (w.haalt && !tegen) ||
        (uit &&
          !tegen &&
          [me, ...wie].some(
            o =>
              o !== w &&
              o.aan &&
              o.rol !== 'loper' &&
              o.richting === w.richting &&
              !(o.baan && (o.baan.op || o.at > 6)) &&
              naastMij(o)
          ))
      )
        doel = links_;
      else if (w.richting > 0 && gat > -naast && gat < naast + 10 + 5 * Math.max(0, me.v - w.v)) {
        // opzij om de fietser erlangs te laten, en pas terug als hij voorbij is
        const ruim = me.lat + me.B / 2 + w.B / 2 + 0.25;
        if (w.v < me.v - 0.3 || (gat < naast && w.lat > ruim - 0.3)) doel = Math.max(eigen, ruim);
      }
    }
    const stap = Math.min(1.7, 0.7 + w.v * 0.3) * dt;
    w.lat += Math.max(-stap, Math.min(stap, (doel - w.lat) * Math.min(1, dt * 2.2)));
  }
  /** Af en toe slaat een auto af. Eén keer loten per arm, op tijd om te kunnen remmen. */
  afslaan(w, me, wie) {
    for (const arm of this.armen) {
      const ver = (arm.d - w.d) * w.richting;
      if (ver < 8 || ver > 45 || w.geloot === arm.id) continue;
      w.geloot = arm.id;
      if ((w.B > 2.2 && arm.w < 6.4) || this.kans() > 0.35) continue;
      // niet vlak voor de fietser: die kan niet remmen voor een auto die staat te wachten
      if (w.richting > 0 && this.tot(me, arm.d, 0) < ver / Math.max(4, w.v) + 8) continue;
      if (arm.w < 4.4 && wie.some(o => o !== w && o.baan?.arm === arm)) continue;
      w.gaat = this.baan(arm, false, w.richting, w);
    }
    const b = w.gaat;
    if (!b) return;
    const rest = (b.eind - w.d) * w.richting;
    if (rest < -3) w.gaat = null;
    else if (rest <= 0.4 && Math.abs(w.lat - (this.lat(w, w.d) ?? 99)) > 0.4) w.gaat = null;
    else if (rest <= 0.4) {
      w.baan = b;
      w.gaat = null;
      w.at = Math.max(0, -rest);
      b.door = !!b.mag;
      b.stop = w.at + 0.3;
      w.lat = this.lat(w, b.eind) ?? w.lat;
    } else if (w.v > 4.5) w.v -= Math.max(0, w.v - Math.sqrt(4.2 * 4.2 + 2 * 2 * rest)) * 0.12;
  }
}
