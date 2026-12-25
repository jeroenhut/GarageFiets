// Een half uur verkeer op een rechte weg met zijstraten: niemand mag door een ander heen rijden, en niemand blijft eeuwig staan.
import assert from 'node:assert';
import { Verkeer, armenOpRit, opBaan, volg } from '../web3d/verkeer.js';

let zaad = 7;
const rnd = () => (zaad = (zaad * 16807) % 2147483647) / 2147483647;
const posAt = d => ({ x: 0, y: 0, z: -d, h: 0 });
const breed = 6;
const arm = (d, k, v, w = 5.5) => ({
  d,
  k,
  v,
  w,
  p: Array.from({ length: 18 }, (_, i) => [k * (breed / 2 + i * 5), 0, -d]),
});
const lat = w =>
  w.rol === 'fietser'
    ? w.richting * (breed / 2 - 0.5)
    : w.richting * Math.max(w.B / 2 + 0.12, breed / 2 - w.B / 2 - 0.5);

function hoekpunten(x, z, kx, kz, L, B) {
  const q = [];
  for (const [a, b] of [
    [1, 1],
    [1, -1],
    [-1, -1],
    [-1, 1],
  ])
    q.push([x + (kx * a * L) / 2 - (kz * b * B) / 2, z + (kz * a * L) / 2 + (kx * b * B) / 2]);
  return q;
}
function raakt(A, B) {
  for (const P of [A, B])
    for (let i = 0; i < 2; i++) {
      const e = [P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1]],
        n = [-e[1], e[0]],
        s = q => q.map(p => p[0] * n[0] + p[1] * n[1]),
        a = s(A),
        b = s(B);
      if (Math.max(...a) <= Math.min(...b) || Math.max(...b) <= Math.min(...a)) return false;
    }
  return true;
}
export function rijd(regel, minuten = +process.argv[3] || 30) {
  const L = 40000,
    armen = [];
  for (let d = 120, i = 0; d < L - 100; d += 110 + (i % 3) * 35, i++)
    armen.push(
      arm(d, i % 2 ? 1 : -1, regel === 'mix' ? ['zij', 'gelijk', 'hoofd'][i % 3] : regel, i % 5 === 4 ? 3.6 : 5.5)
    );
  const V = new Verkeer(armen, L, { posAt, widthAt: () => breed }, lat, rnd);
  const me = { d: 60, v: 9, L: 1.8, B: 0.6, lat: 1.2, richting: 1, rol: 'fietser', aan: true };
  const wie = [];
  for (let i = 0; i < 12; i++)
    wie.push({ rol: 'auto', L: i % 6 === 5 ? 12 : 4.4, B: i % 6 === 5 ? 2.55 : 1.8, v0: 11 + rnd() * 3 });
  for (let i = 0; i < 6; i++) wie.push({ rol: 'fietser', L: 1.8, B: 0.6, v0: 4.5 + rnd() });
  const nieuw = w => {
    Object.assign(w, {
      aan: false,
      baan: null,
      gaat: null,
      haalt: null,
      klaar: false,
      wacht: 0,
      v: w.v0,
      geloot: null,
    });
    if (w.rol === 'auto' && rnd() < 0.5 && V.uitZijstraat(w, me.d, wie)) return (w.aan = true);
    w.richting = rnd() < 0.7 ? -1 : 1;
    const d = w.richting > 0 && w.rol === 'auto' ? me.d - 43 : me.d + 200 + rnd() * 70;
    if (!V.ruimte(w, d, wie, me)) return;
    w.d = d;
    w.lat = lat(w);
    w.aan = true;
  };
  const uit = { botsingen: 0, metMij: 0, langst: 0, op: 0, af: 0, gehaald: 0, wie: new Map() },
    dt = 1 / 30;
  for (let t = 0; t < minuten * 60; t += dt) {
    me.v = 8 + 2 * Math.sin(t / 40);
    me.d += me.v * dt;
    if (me.d > L - 400) break;
    for (const w of wie) {
      if (!w.aan) {
        if (rnd() < dt * 0.3) nieuw(w);
        continue;
      }
      const vorige = w.baan,
        haalde = w.haalt;
      V.stap(w, dt, me, wie, w.v0);
      if (vorige && !w.baan) uit[vorige.op ? 'op' : 'af']++;
      if (haalde && !w.haalt) uit.gehaald++;
      if (w.klaar || w.d < me.d - 48 || w.d > me.d + 330) w.aan = false;
      uit.langst = Math.max(uit.langst, w.wacht || 0);
    }
    const vak = w => {
      if (w.vakT === t) return w.vak;
      let q;
      if (w.baan) {
        const a = opBaan(w.baan, w.at - 1),
          b = opBaan(w.baan, w.at + 1),
          m = opBaan(w.baan, w.at),
          l = Math.hypot(b[0] - a[0], b[2] - a[2]) || 1;
        q = hoekpunten(m[0], m[2], (b[0] - a[0]) / l, (b[2] - a[2]) / l, w.L, w.B);
      } else q = hoekpunten(w.lat, -w.d, 0, -1, w.L, w.B);
      w.vakT = t;
      return (w.vak = q);
    };
    const rij = wie.filter(w => w.aan);
    for (let i = 0; i < rij.length; i++) {
      const A = rij[i];
      if (Math.abs(A.d - me.d) < 30 && raakt(vak(A), vak(me))) {
        uit.metMij += dt;
        uit.wie.set(
          `ik/${A.rol}/${A.baan ? (A.baan.op ? 'op' : 'af') : 'route' + A.richting}/${A.haalt ? 'haalt' : ''}`,
          Math.round(t)
        );
      }
      for (let j = i + 1; j < rij.length; j++) {
        const B = rij[j],
          s = w => w.rol + (w.baan ? (w.baan.op ? '-op' : '-af') : w.richting > 0 ? '+' : '-') + (w.haalt ? '*' : '');
        if (raakt(vak(A), vak(B))) {
          uit.botsingen += dt;
          const k = [s(A), s(B)].sort().join(' / ');
          uit.wie.set(k, (uit.wie.get(k) || 0) + dt);
        }
      }
    }
  }
  return uit;
}
if (process.argv[2]) {
  for (const r of ['zij', 'gelijk', 'hoofd', 'mix']) console.log(r, rijd(r));
} else {
  assert(volg(10, 10, 5, 0) < -2, 'te dichtbij: remmen');
  assert(volg(5, 10, Infinity, 0) > 1, 'vrije weg: gas');
  for (const r of ['zij', 'gelijk', 'hoofd', 'mix']) {
    const u = rijd(r, 20);
    assert(u.metMij < 1, `${r}: door de fietser heen (${JSON.stringify([...u.wie])})`);
    assert(u.botsingen < 3, `${r}: ${u.botsingen.toFixed(1)} s door elkaar heen (${JSON.stringify([...u.wie])})`);
    assert(u.langst < 60, `${r}: iemand staat ${u.langst.toFixed(0)} s stil`);
    assert(u.op > 15 && u.af > 5 && u.gehaald > 5, `${r}: te weinig verkeer ${JSON.stringify(u)}`);
  }
  console.log('verkeer: tachtig minuten verkeer zonder ongelukken');
}

// Trainingsrit door een gebied: de zijstraten horen bij de bouwroute. Een rit die er twee keer langskomt (heen en terug), ziet de
// straat twee keer, en op de terugweg aan de andere kant. De straat die je zelf inslaat, telt niet mee.
{
  const n = 401,
    rit = { step: 2, x: [], y: [], z: [], b: [] };
  for (let i = 0; i < n; i++) {
    const s = i < 200 ? i * 2 : 800 - i * 2; // 400 m heen, 400 m terug
    rit.x.push(0);
    rit.y.push(0);
    rit.z.push(-s);
    rit.b.push(1000 + s);
  }
  const zij = { d: 1150, k: 1, w: 5, v: 'gelijk', p: Array.from({ length: 8 }, (_, i) => [3 + i * 5, 0, -150]) },
    zelf = { d: 1250, k: 1, w: 5, v: 'gelijk', p: Array.from({ length: 8 }, (_, i) => [0, 0, -250 - i * 5]) },
    uit = armenOpRit([zij, zelf, { ...zij, d: 5000 }], rit);
  assert.deepEqual(
    uit.map(a => [Math.round(a.d / 10) * 10, a.k]),
    [
      [150, 1],
      [650, -1],
    ]
  );
}
console.log('zijstraten op een trainingsrit kloppen');
