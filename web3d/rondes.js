// Rondes over bekende klimmen op het scherm Vrij fietsen (15.5). De lijst komt van app3d/rondes.py. Een ronde die nog niet gemaakt
// is, staat er als gewone route tussen, met een schets van het hoogteprofiel; maken gaat met de knop onder de naam.
export const STREKEN = ['Zuid-Limburg', 'Vlaanderen', 'Ardennen'];

/** Rondes bij de routes voegen. Wat al gemaakt is, krijgt alleen zijn streek en omschrijving mee. */
export function erbij(routes, rondes) {
  const uit = [...routes];
  for (const q of rondes) {
    const zin = `${q.tekst} Klimmen: ${q.klimmen
      .filter(k => !q.ontbreekt.includes(k.naam))
      .map(k => k.naam)
      .join(', ')}. Je start in ${q.start}.${
      q.ontbreekt.length ? ` Niet gevonden op de kaart: ${q.ontbreekt.join(', ')}.` : ''
    }`;
    const er = uit.find(r => r.slug === q.slug);
    if (er) Object.assign(er, { ronde: q, description: zin });
    else
      uit.push({
        slug: q.slug,
        name: q.naam,
        length: q.km * 1000,
        climb: q.hm,
        ready: false,
        ronde: q,
        nieuw: true,
        description: zin,
        world: {},
      });
  }
  // De losse wereld van een ronde die nu door een trainingsgebied loopt, blijft als eigen route staan tot je hem weghaalt.
  for (const r of uit)
    if (r.ronde === true) {
      r.ronde = null;
      r.name += ' (losse wereld)';
    }
  return uit;
}
export function stand(q) {
  if (q.stand === 'bezig') return q.gebied ? `Gebied bouwt: ${q.bezig}` : `Route maken: ${q.bezig || 'bezig'}`;
  if (q.stand === 'fout') return `Route maken is mislukt: ${q.bezig}`;
  return '';
}
/** Schets van het profiel uit lengte en hoogte van de klimmen: { dist, ele } zoals een echt profiel. */
export function schets(q) {
  const L = q.km * 1000,
    klim = q.klimmen.reduce((s, k) => s + 2.4 * k.L, 0),
    vlak = Math.max(600, (L - klim) / (q.klimmen.length + 1)),
    dist = [0],
    ele = [100],
    naar = (d, h) => {
      const d0 = dist.at(-1),
        h0 = ele.at(-1);
      for (let i = 1; i <= 24; i++) {
        const t = i / 24;
        dist.push(d0 + d * t);
        ele.push(h0 + (h - h0) * t * t * (3 - 2 * t) + 1.5 * Math.sin((d0 + d * t) / 190));
      }
    };
  for (const k of q.klimmen) {
    naar(vlak, 100);
    naar(k.L, 100 + k.m);
    naar(1.4 * k.L, 100);
  }
  naar(vlak, 100);
  return { dist, ele };
}
