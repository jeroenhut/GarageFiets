// Omschreven boomvormen naast de regionale bossen uit woodland. De tak begint in de stam.
import { Z, pi } from './vorm.js';
const schors = 0x5b4637;
/** Bouwt één boomvorm (knot, lei, hangend of gewoon) uit stam, takken en blad. */
function boom(b, o) {
  const { stam, voet, breedte, lengte, takken, groen, vorm, vrucht, zaad, seizoen } = o;
  const knot = vorm === 'knot',
    lei = vorm === 'lei',
    hang = vorm === 'hang';
  const kaal = seizoen === 'winter';
  const herfst = seizoen === 'herfst';
  const blad = herfst
    ? [0x906337, 0xb67729, 0xc79339]
    : seizoen === 'lente' && o.bloei
      ? [0xc58589, 0xe8c2c1, 0xf4dadd]
      : groen;
  const g = seizoen === 'lente' ? 0.87 : 1;
  const punt = (a, r, y) => [Math.cos(a) * r, y, Math.sin(a) * r];
  const stamtop = knot ? stam : stam + lengte * (lei ? 0.96 : 0.61);
  b.deel('stam');
  b.buis(schors, [0, -0.165, 0], [0, stam * 0.39, 0], voet * 1.29, 9, voet);
  b.buis(schors, [0, stam * 0.38, 0], [0, stam, 0], voet, 9, voet * (knot ? 1.27 : 0.78));
  if (knot) b.bol(schors, 0, stam, 0, voet * 1.64, voet * 1.45, voet * 1.64, 9);
  else b.buis(schors, [0, stam - 0.04, 0], [0, stamtop, 0], voet * 0.78, 8, 0.042);
  if (!b.klein)
    for (let i = 0; i < 5; i++)
      b.buis(schors, [0, voet * 1.25, 0], punt(i * 1.26, voet * 2, -0.08), voet * 0.51, 6, voet * 0.192);
  if (lei) {
    b.deel('rek');
    for (const s of Z) b.buis(0x876142, [s * breedte * 0.88, -0.093, 0], [s * breedte * 0.88, stamtop, 0], 0.037, 6);
  }
  for (let i = 0; i < takken; i++) {
    const k = i % 2 ? 1 : -1,
      hoek = lei ? (i % 2 ? 0 : pi) : i * 2.39996 + 0.285 * zaad;
    const f = lei ? Math.floor(i / 2) / (takken / 2 - 1) : i / takken;
    const golf = Math.sin((i + zaad) * 13.617);
    const r = breedte * (lei ? 1 : (0.98 - 0.51 * f) * (0.9 + 0.12 * golf));
    const y = stam + lengte * (lei ? 0.88 * f : knot ? 0 : 0.45 * f);
    const top = lei ? y + 0.073 : stam + lengte * (0.458 + 0.455 * f + 0.094 * golf);
    const van = punt(hoek, knot ? voet * 0.84 : 0, y),
      knik = punt(hoek + 0.061, r * 0.57, lei ? y : y + (top - y) * 0.34);
    const tip = punt(hoek, r, top);
    b.deel('tak_' + i);
    b.buis(schors, van, knik, voet * (knot ? 0.26 : 0.48), 7, voet * 0.205);
    b.buis(schors, knik, tip, voet * 0.21, 6, 0.019);
    const zij = punt(hoek + k * 0.31, r * 0.81, top + (lei ? 0.223 : 0.16 * lengte));
    if (!b.klein) b.buis(schors, knik, zij, voet * 0.108, 5, 0.013);
    if (kaal) continue;
    b.deel('blad_' + i);
    if (lei) {
      b.bol(blad[i % 3], k * r * 0.49, top, 0, r * 0.58 * g, 0.389 * g, 0.314 * g, 8);
      if (!b.klein) b.bol(blad[(i + 2) % 3], k * r * 0.79, top + 0.166, 0, r * 0.276 * g, 0.29 * g, 0.218 * g, 6);
      continue;
    }
    const d = breedte * (knot ? 0.46 : 0.609) * g;
    b.bol(blad[i % 3], ...tip, d, 0.324 * lengte * g, d * 0.862, 8, [0, hoek, 0]);
    if (!b.klein) b.bol(blad[(i + 1) % 3], ...zij, d * 0.724, 0.213 * lengte * g, d * 0.723, 7);
    if (hang)
      for (const e of b.klein ? [0] : [-0.175, 0.153]) {
        const a = hoek + e;
        b.bol(blad[(i + 1) % 3], ...punt(a, r + d * 0.65, (top + 1.25) / 2), d * 0.32, (top - 1.11) / 2, d * 0.24, 7, [
          0,
          a,
          0.068,
        ]);
      }
    if (vrucht && !b.klein && seizoen === 'zomer') {
      b.deel('vruchten');
      for (let j = 0; j < 4; j++)
        b.bol(
          vrucht,
          ...punt(hoek + 0.28 * (j - 1), r + d * 0.7, top - 0.172 * lengte - 0.11 * Math.cos(i * j)),
          0.062,
          0.081,
          0.062,
          5
        );
    }
  }
}
/** Meldt alle boomvormen aan bij de catalogus. */
export function bomen(reg) {
  const geelgroen = [0x658130, 0x809844, 0x99a354],
    zilver = [0x607341, 0x7d9058, 0x95ac72],
    donker = [0x395333, 0x527038, 0x718c42];
  for (const [naam, vorm, stam, voet, breedte, lengte, takken, groen, vrucht] of [
    ['knotwilg', 'knot', 1.91, 0.307, 1.42, 2.973, 11, zilver],
    ['knotpopulier', 'knot', 2.45, 0.318, 1.294, 4.157, 9, donker],
    ['leilinde', 'lei', 1.773, 0.106, 1.582, 2.09, 8, geelgroen],
    ['treurwilg', 'hang', 2.82, 0.313, 3.257, 4.294, 13, zilver],
    ['els', 'opgaand', 2.767, 0.234, 2.166, 5.126, 12, donker],
    ['kastanje', 'rond', 3.159, 0.405, 3.498, 5.538, 17, donker],
    ['walnoot', 'rond', 2.125, 0.332, 2.632, 3.536, 14, geelgroen],
    ['sierkers', 'rond', 1.477, 0.135, 1.947, 1.874, 12, zilver],
    ['peer', 'opgaand', 1.167, 0.126, 1.224, 2.266, 8, geelgroen, 0xd4b644],
    ['pruim', 'rond', 1.225, 0.133, 1.218, 1.775, 7, donker, 0x663760],
  ])
    reg(
      'boom',
      naam,
      {
        vorm,
        stam,
        voet,
        breedte,
        lengte,
        takken,
        groen,
        vrucht: vrucht || null,
        bloei: ['sierkers', 'peer', 'pruim'].includes(naam),
        zaad: 1,
        seizoen: 'zomer',
      },
      boom
    );
}
