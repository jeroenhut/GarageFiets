// Wat een gebied eigen maakt (15.14): planten per hoogte, boomgrens, sneeuw per jaargetijde, wegdek, kleur van rots en grond,
// en dieren. De gegevens staan in karakter.json; app3d/karakter.py haalt daar de huizen uit. Geldt voor elke route die door zo'n
// gebied loopt, ook in werelden die al gebouwd zijn. Daarbuiten volgen boomgrens en sneeuw uit de breedtegraad.
export const SEIZOENEN = ['lente', 'zomer', 'herfst', 'winter'];
let gegevens = null;
export async function laadKarakter() {
  gegevens ||= await (await fetch(new URL('./karakter.json', import.meta.url))).json();
  return gegevens;
}
const km = (a, b) => Math.hypot((a.lat - b.lat) * 111.3, (a.lon - b.lon) * 111.3 * Math.cos((a.lat * Math.PI) / 180));
/** Het gebied waar een plek in ligt, of null. Dezelfde keuze als karakter.bij in app3d/karakter.py. */
export function gebiedBij(data, plek) {
  let beste = null,
    d0 = 1;
  for (const g of data.gebieden)
    for (const [lat, lon, straal] of [[g.lat, g.lon, g.km], ...(g.ook || [])]) {
      const d = km(plek, { lat, lon }) / straal; // ook: elders met hetzelfde karakter
      if (d < d0) ((d0 = d), (beste = g));
    }
  return beste;
}
/** Boomgrens en sneeuw voor plekken zonder eigen gegevens: hoe noordelijker, hoe lager. */
export function algemeen(lat) {
  const boomgrens = Math.max(350, lat < 46.5 ? 2150 - Math.max(0, 42 - lat) * 15 : 2100 - (lat - 46.5) * 88),
    winter = Math.max(150, 3000 - lat * 45);
  return {
    boomgrens,
    kaal: boomgrens + 420,
    // in het laagland van Noordwest-Europa ligt er zelden sneeuw die blijft liggen
    sneeuw: [
      winter + 850,
      Math.max(900, 5700 - lat * 58),
      Math.max(700, 4900 - lat * 53),
      lat < 54 ? Math.max(420, winter) : winter,
    ],
  };
}
/** Breedte- en lengtegraad halverwege de route. */
export function midden(w) {
  const R = w.route || {},
    o = w.origin || {},
    m = R.x ? R.x.length >> 1 : 0,
    k = 111320,
    lat = (o.lat ?? 48) - (R.z?.[m] || 0) / k;
  return { lat, lon: (o.lon ?? 8) + (R.x?.[m] || 0) / (k * Math.cos((lat * Math.PI) / 180)) };
}
/** Alles wat de speler over deze wereld moet weten. hoogte = hoogte boven zee van het begin van de route. */
export function karakterVan(data, w) {
  const { lat, lon } = midden(w),
    g = gebiedBij(data, { lat, lon }),
    ruw = algemeen(lat);
  return {
    id: g?.id || null,
    flora: g ? g.flora.map(([tot, naam]) => [tot, data.flora[naam], naam]) : null,
    boomgrens: g?.boomgrens ?? ruw.boomgrens,
    kaal: g?.kaal ?? (g?.boomgrens ?? ruw.boomgrens) + 420,
    sneeuw: g ? g.sneeuw : ruw.sneeuw,
    weg: { tint: 'EAE7E1', oud: 0.4, beton: 0, ...g?.weg },
    rots: g?.rots || 'C9BFB1',
    aarde: g?.aarde || '8A7355',
    wei: g?.wei || ['schaap', 'koe_bont'],
    vogel: g?.vogel || 'kraai',
    hoog: g?.hoog || (ruw.boomgrens > 1500 ? ['marmot'] : null),
  };
}
/** Hoogte (m boven zee) waar in dit seizoen de helft onder de sneeuw ligt; Infinity als het er dan niet sneeuwt. */
export const sneeuwgrens = (K, seizoen) => K?.sneeuw?.[SEIZOENEN.indexOf(seizoen)] ?? Infinity;
/** Planten die op deze hoogte groeien. */
export const floraOp = (K, hoogte) => K?.flora?.find(([tot]) => hoogte < tot)?.[1] || null;
/** Hoe hoog wordt een boom hier? 1 = gewoon, 0 = boven de boomgrens. Vlak eronder staan ze krom en laag. */
export function groeikracht(K, hoogte, toeval = 0.5) {
  if (!K) return 1;
  const onder = K.boomgrens + (toeval - 0.5) * 120 - hoogte;
  return onder <= 0 ? 0 : Math.min(1, 0.32 + onder / 420);
}
